def simulate(netlist, inputs):
    values = dict(inputs)
    for out, gate, ins in netlist:
        v = [values[i] for i in ins]
        if gate == "AND":   r = int(all(v))
        elif gate == "OR":  r = int(any(v))
        elif gate == "NOT": r = 1 - v[0]
        elif gate == "NAND": r = 1 - int(all(v))
        elif gate == "NOR":  r = 1 - int(any(v))
        values[out] = r
    return values
def reference(code, n, enable=1, active_low=False):
    out = [1 if (i == code and enable) else 0 for i in range(2**n)]
    if active_low:
        out = [1 - x for x in out]
    return out

def test(netlist, n, has_enable=False, active_low=False):
    for en in ([0, 1] if has_enable else [1]):
        for code in range(2**n):
            inp = {f"A{b}": (code >> b) & 1 for b in range(n)}
            if has_enable:
                inp["EN"] = en
            vals = simulate(netlist, inp)
            actual = [vals[f"Y{i}"] for i in range(2**n)]
            expected = reference(code, n, en, active_low)
            if actual != expected:
                return False, {"code": code, "EN": en}, expected, actual
    return True, None, None, None

def check_netlist(netlist, n, has_enable=False):
    errors = []
    known = {"AND", "OR", "NOT", "NAND", "NOR"}
    defined = {f"A{b}" for b in range(n)}
    if has_enable:
        defined.add("EN")
    for out, gate, ins in netlist:
        if gate not in known:
            errors.append(f"{out}: unknown gate {gate}")
        if gate == "NOT" and len(ins) != 1:
            errors.append(f"{out}: NOT needs exactly 1 input")
        if gate != "NOT" and len(ins) < 2:
            errors.append(f"{out}: {gate} needs 2+ inputs")
        for i in ins:
            if i not in defined:
                errors.append(f"{out}: input {i} is not connected")
        if out in defined:
            errors.append(f"{out}: name used twice")
        defined.add(out)
    for i in range(2**n):
        if f"Y{i}" not in defined:
            errors.append(f"output Y{i} is missing")
    return errors

def cost(netlist):
    return len(netlist), max(len(ins) for _, _, ins in netlist)
dec = [
    ("nA1", "NOT", ["A1"]),
    ("nA0", "NOT", ["A0"]),
    ("Y0", "NAND", ["EN", "nA1", "nA0"]),
    ("Y1", "NAND", ["EN", "nA1", "A0"]),
    ("Y2", "NAND", ["EN", "A1", "nA0"]),
    ("Y3", "NAND", ["EN", "A1", "A0"]),
]
print(check_netlist(dec, 2, True))
print(test(dec, 2, True, True))
print(cost(dec))