import csv, json, contextlib, io
import decoder_agent as da
from decoder_step2 import test, check_netlist, cost

USE_MOCK = True   # set False when the real API is connected in decoder_agent.py
RUNS = 3          # project rule: every request at least 3 times

TASKS = [
    "a 2-to-4 decoder with active-high outputs",
    "a 2-to-4 decoder with active-low outputs",
    "a 2-to-4 decoder with active-high outputs and an enable input",
    "a 2-to-4 decoder with active-low outputs and an enable input",
    "a 3-to-8 decoder with active-high outputs",
    "a 3-to-8 decoder with active-low outputs",
    "a 3-to-8 decoder with active-high outputs and an enable input",
    "a 3-to-8 decoder with active-low outputs and an enable input",
    "a 4-to-16 decoder with active-high outputs and an enable input",
    "a 4-to-16 decoder with active-low outputs",
]

# ---------- Mock AI (only used while USE_MOCK = True) ----------
def good_design(n, en, low):
    net = [(f"nA{b}", "NOT", [f"A{b}"]) for b in range(n)]
    for i in range(2 ** n):
        ins = ["EN"] if en else []
        for b in range(n):
            ins.append(f"A{b}" if (i >> b) & 1 else f"nA{b}")
        net.append((f"Y{i}", "NAND" if low else "AND", ins))
    return net

def add_bug(net, en, low, kind):
    net = [list(g) for g in net]
    ys = [g for g in net if g[0].startswith("Y")]
    if kind == "order":
        ys[0][0], ys[1][0] = ys[1][0], ys[0][0]
    elif kind == "enable" and en:
        ys[1][2] = [x for x in ys[1][2] if x != "EN"]
    else:
        ys[0][1] = "AND" if low else "NAND"
    return net

def smart_mock(prompt):
    request = prompt.split("\n")[0].split(": ", 1)[1]
    n, en, low = da.parse_request(request)
    net = good_design(n, en, low)
    if "previous design failed" not in prompt:
        kind = [None, "polarity", "enable", "order"][sum(map(ord, request)) % 4]
        if kind:
            net = add_bug(net, en, low, kind)
    return json.dumps(net)

if USE_MOCK:
    da.ask_ai = smart_mock

# ---------- AI alone: one attempt, no repair ----------
def ai_alone(request):
    n, en, low = da.parse_request(request)
    reply = da.ask_ai(da.make_prompt(request, n, en, low))
    try:
        net = da.parse_netlist(reply)
    except Exception:
        return False
    if check_netlist(net, n, en):
        return False
    ok, _, _, _ = test(net, n, en, low)
    return ok

# ---------- Run the experiment ----------
rows = []
for req in TASKS:
    n, en, low = da.parse_request(req)
    hand_gates = n + 2 ** n      # hand design: n NOT gates + 2^n output gates
    for run in range(1, RUNS + 1):
        alone_ok = ai_alone(req)
        with contextlib.redirect_stdout(io.StringIO()):   # hide per-attempt prints
            ok, attempts, net = da.run_agent(req)
        gates = cost(net)[0] if ok else ""
        rows.append([req, run, int(alone_ok), int(ok), attempts, gates, hand_gates])

with open("results.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["request", "run", "ai_alone_pass", "agent_pass",
                "attempts_used", "agent_gates", "hand_gates"])
    w.writerows(rows)

# ---------- Summary ----------
total = len(rows)
alone = sum(r[2] for r in rows)
first = sum(1 for r in rows if r[3] and r[4] == 1)
repaired = sum(1 for r in rows if r[3] and r[4] > 1)
failed = total - first - repaired
passed = [r for r in rows if r[3]]
agent_g = sum(r[5] for r in passed)
hand_g = sum(r[6] for r in passed)

print(f"Total runs                    : {total}")
print(f"AI alone passes (1 attempt)   : {alone}/{total}")
print(f"Agent: pass on first attempt  : {first}/{total}")
print(f"Agent: pass after repairs     : {repaired}/{total}")
print(f"Agent: still failing          : {failed}/{total}")
if passed:
    print(f"Avg gates, agent vs hand      : {agent_g/len(passed):.1f} vs {hand_g/len(passed):.1f}")
print("Details saved in results.csv")