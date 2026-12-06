import json, re, csv, os
from decoder_step2 import simulate, reference, test, check_netlist, cost

USE_MOCK = True   # change to False when you get the real API access
MAX_ATTEMPTS = 3

# ---------- 1. Read the request ----------
def parse_request(text):
    t = text.lower()
    m = re.search(r"(\d+)\s*(?:-to-|:|to)\s*(\d+)", t)
    n = int(m.group(1))
    has_enable = "enable" in t
    active_low = "active-low" in t or "active low" in t
    return n, has_enable, active_low

# ---------- 2. Build the prompt ----------
def make_prompt(request, n, has_enable, active_low, feedback=None):
    p = f"""Design a gate-level decoder: {request}
Inputs are named A0..A{n-1} (A0 is the LSB){", plus EN (enable)" if has_enable else ""}.
Outputs are named Y0..Y{2**n-1}.
Allowed gates: AND, OR, NOT, NAND, NOR.
Reply with ONLY a JSON list, no other text. Each item is
[output_name, gate_type, [input_names]]. Gates must be in order,
so every input is defined before it is used.
Example: [["nA0","NOT",["A0"]],["Y0","AND",["nA0","A1"]]]"""
    if feedback:
        p += f"\n\nYour previous design failed:\n{feedback}\nFix it and reply with the full corrected JSON list."
    return p

# ---------- 3. Ask the AI ----------
mock_calls = {"count": 0}

def ask_ai(prompt):
    if USE_MOCK:
        mock_calls["count"] += 1
        good = [["nA1","NOT",["A1"]],["nA0","NOT",["A0"]],
                ["Y0","NAND",["EN","nA1","nA0"]],["Y1","NAND",["EN","nA1","A0"]],
                ["Y2","NAND",["EN","A1","nA0"]],["Y3","NAND",["EN","A1","A0"]]]
        if mock_calls["count"] == 1:      # first try has a mistake
            good[4] = ["Y2","NAND",["A1","nA0"]]   # enable ignored
        return json.dumps(good)
    # ---- real API: replace this part with what your instructor gives ----
    # Example using the Anthropic Python SDK:
    # import anthropic
    # client = anthropic.Anthropic(api_key="YOUR_KEY")
    # r = client.messages.create(model="MODEL_NAME_FROM_INSTRUCTOR",
    #       max_tokens=1000, messages=[{"role":"user","content":prompt}])
    # return r.content[0].text
    raise NotImplementedError("Add the real API call")

def parse_netlist(reply):
    reply = reply.replace("json", "").replace("", "").strip()
    data = json.loads(reply)
    return [(o, g, list(i)) for o, g, i in data]

# ---------- 4. Log file ----------
def log(row):
    new = not os.path.exists("log.csv")
    with open("log.csv", "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["request","attempt","result","gates","max_fanin"])
        w.writerow(row)

# ---------- 5. The agent (repair loop) ----------
def run_agent(request):
    n, has_enable, active_low = parse_request(request)
    feedback = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        reply = ask_ai(make_prompt(request, n, has_enable, active_low, feedback))
        try:
            net = parse_netlist(reply)
        except Exception as e:
            feedback = f"Your reply was not valid JSON: {e}"
            log([request, attempt, "bad_format", "", ""])
            continue

        errs = check_netlist(net, n, has_enable)
        if errs:
            feedback = "Wiring errors: " + "; ".join(errs)
            log([request, attempt, "netlist_error", "", ""])
            continue

        ok, case, exp, act = test(net, n, has_enable, active_low)
        if ok:
            g, f = cost(net)
            log([request, attempt, "PASS", g, f])
            print(f"PASS on attempt {attempt}: {g} gates, max fan-in {f}")
            return True, attempt, net
        feedback = f"Failing input {case}. Expected outputs {exp}, got {act}."
        log([request, attempt, "test_fail", "", ""])
        print(f"Attempt {attempt} failed: {feedback}")

    print("FAILED after", MAX_ATTEMPTS, "attempts")
    return False, MAX_ATTEMPTS, None

if __name__ == "__main__":
    run_agent("a 2-to-4 decoder with active-low outputs and an enable input")