"""Check one decoded-core binary branch. Standard library, Python 3.9+."""
import argparse
from copy import deepcopy
from fractions import Fraction
import json
from pathlib import Path
from zipfile import ZipFile

OUTCOMES = ("0", "1")
# Each primitive is a Z rotation (up to a global phase on this classical arm).
PI_OVER_FOUR = {"I": 0, "T": 1, "Tdg": -1, "S": 2, "Z": 4}
BUNDLE = "세종_분기_패리티_예비실험_재현자료.zip"


def natural(value, name):
    if type(value) is not int or value < 0:
        raise ValueError(f"{name} must be a nonnegative integer")
    return value


def rational(value):
    if type(value) not in (int, str):
        raise ValueError("use an integer or a rational string such as '1/200'")
    return Fraction(value)


def fields(record, names):
    if not isinstance(record, dict) or set(record) != set(names.split()):
        raise ValueError(f"expected exactly these fields: {names}")


def validate_inputs(program, witness, contract):
    fields(program, "qubits measurement_qubit rotation_qubit outcomes")
    fields(witness, "width_bound branch_error_bound join_cycle arms")
    fields(contract, "measurement_ready entry_layout service primitives")
    fields(contract["service"], "cycle quantity capacity")
    qubits = program["qubits"]
    if (not isinstance(qubits, list) or not all(isinstance(q, str) and q for q in qubits)
            or len(qubits) != len(set(qubits))):
        raise ValueError("qubits must be distinct nonempty wire names")
    used = {program["measurement_qubit"], program["rotation_qubit"]}
    if len(used) != 2 or not used.issubset(qubits):
        raise ValueError("measurement and rotation need two distinct allocated wires")
    layout = contract["entry_layout"]
    if (set(layout) != set(qubits) or not all(isinstance(v, str) and v for v in layout.values())
            or len(set(layout.values())) != len(qubits)):
        raise ValueError("entry layout must place every live wire at a distinct named site")
    if set(program["outcomes"]) != set(OUTCOMES) or set(witness["arms"]) != set(OUTCOMES):
        raise ValueError("supply exactly one source and witness arm per bit value")
    for goal in program["outcomes"].values():
        fields(goal, "pi_over_four_units offset_radians")
        if type(goal["pi_over_four_units"]) is not int:
            raise ValueError("pi_over_four_units must be an integer")
        rational(goal["offset_radians"])
    ready = natural(contract["measurement_ready"], "measurement_ready")
    service = contract["service"]
    if natural(service["cycle"], "service cycle") < ready:
        raise ValueError("the service barrier must follow measurement readiness")
    natural(service["quantity"], "service quantity")
    natural(service["capacity"], "buffer capacity")
    for gate, cost in contract["primitives"].items():
        fields(cost, "duration tokens")
        if gate not in PI_OVER_FOUR or not natural(cost["duration"], "duration"):
            raise ValueError(f"unsupported or zero-duration primitive: {gate}")
        natural(cost["tokens"], "token demand")
    natural(witness["width_bound"], "width_bound")
    natural(witness["join_cycle"], "join_cycle")
    if rational(witness["branch_error_bound"]) < 0:
        raise ValueError("branch_error_bound must be nonnegative")
    for arm in witness["arms"].values():
        fields(arm, "gate target start padding layout")
        natural(arm["start"], "start")
        natural(arm["padding"], "padding")


def check(program, witness, contract):
    """Verify a static certificate under the supplied device assumptions."""
    validate_inputs(program, witness, contract)
    if len(program["qubits"]) > witness["width_bound"]:
        return "ALLOCATION_BOUND"
    service = contract["service"]
    for m in OUTCOMES:
        goal = program["outcomes"][m]
        arm = witness["arms"][m]
        gate = arm["gate"]
        if gate not in contract["primitives"]:
            return "UNSUPPORTED_PRIMITIVE"
        if (arm["target"] != program["rotation_qubit"]
                or (PI_OVER_FOUR[gate] - goal["pi_over_four_units"]) % 8):
            return "FEEDFORWARD_MISMATCH"
        # Matching pi/4 anchors leave only the explicit rational angle residual.
        if abs(rational(goal["offset_radians"])) / 2 > rational(witness["branch_error_bound"]):
            return "ACCURACY_BOUND"
        if arm["start"] < contract["measurement_ready"]:
            return "MEASUREMENT_UNAVAILABLE"
        cost = contract["primitives"][gate]
        # One accepted batch, empty entry stock, discard on full, commit before use.
        available = min(service["capacity"], service["quantity"]) if arm["start"] >= service["cycle"] else 0
        if cost["tokens"] > available:
            return "FACTORY_BUFFER_UNDERFLOW"
        finish = arm["start"] + cost["duration"]
        if finish + arm["padding"] != witness["join_cycle"] or arm["layout"] != contract["entry_layout"]:
            return "JOIN_INVARIANT_VIOLATION"
    return "ACCEPT"


def replay_delivery(program, witness, contract, arrival):
    """Freeze both clocks at the service boundary; never interrupt an active gate."""
    natural(arrival, "arrival")
    result = check(program, witness, contract)
    if result != "ACCEPT":
        return {"result": result}
    expected = contract["service"]["cycle"]
    join = witness["join_cycle"]
    if arrival <= expected or expected >= join:
        return {"result": "ON_TIME", "join_cycle": join, "original_deadline_met": True}
    delayed = deepcopy(witness)
    actual_contract = deepcopy(contract)
    actual_contract["service"]["cycle"] = arrival
    delay = arrival - expected
    for arm in delayed["arms"].values():
        duration = contract["primitives"][arm["gate"]]["duration"]
        if arm["start"] >= expected:
            arm["start"] += delay
        elif arm["start"] + duration <= expected:
            arm["padding"] += delay
        else:
            return {"result": "UNSAFE_WAIT_BOUNDARY"}
    delayed["join_cycle"] += delay
    result = check(program, delayed, actual_contract)
    if result != "ACCEPT":
        return {"result": result}
    return {"result": "WAIT_AND_RESUME", "join_cycle": delayed["join_cycle"],
            "original_deadline_met": False}


def reference_inputs():
    directory = Path(__file__).resolve().parent
    names = ["program", "witness", "contract"]
    if (directory / "example").is_dir():
        return [json.loads((directory / "example" / (name + ".json")).read_text(encoding="utf-8"))
                for name in names]
    # Also permit the loose script next to the reproducibility ZIP in the workspace.
    with ZipFile(directory / BUNDLE) as bundle:
        return [json.loads(bundle.read(f"example/{name}.json")) for name in names]


def report():
    # These mutations and arrival scenarios belong to the published experiment only.
    # They do not supply expected gates, resource bounds or timings to check().
    program, witness, contract = reference_inputs()
    cases = [("reference", witness)]
    swapped = deepcopy(witness)
    swapped["arms"]["0"], swapped["arms"]["1"] = swapped["arms"]["1"], swapped["arms"]["0"]
    cases.append(("swapped guards", swapped))
    early = deepcopy(witness)
    early["arms"]["1"]["start"] -= 1
    early["arms"]["1"]["padding"] += 1
    cases.append(("consume before commit", early))
    narrow = deepcopy(witness)
    narrow["width_bound"] -= 1
    cases.append(("understated logical width", narrow))
    precise = deepcopy(witness)
    precise["branch_error_bound"] = str(rational(witness["branch_error_bound"]) / 2)
    cases.append(("understated synthesis tolerance", precise))
    unpadded = deepcopy(witness)
    unpadded["arms"]["0"]["padding"] = 0
    cases.append(("omit idle padding", unpadded))
    results = [{"case": name, "result": check(program, proof, contract)} for name, proof in cases]
    due = contract["service"]["cycle"]
    for arrival in (due, due + 3):
        results.append({"case": f"supply at cycle {arrival}",
                        **replay_delivery(program, witness, contract, arrival)})
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("program", "witness", "contract"):
        parser.add_argument("--" + name, type=Path)
    parser.add_argument("--arrival", type=int, help="replay a specific delivery cycle")
    args = parser.parse_args()
    paths = (args.program, args.witness, args.contract)
    if any(paths) and not all(paths):
        parser.error("provide --program, --witness and --contract together")
    try:
        if all(paths) or args.arrival is not None:
            inputs = ([json.loads(path.read_text(encoding="utf-8")) for path in paths]
                      if all(paths) else reference_inputs())
            result = ({"result": check(*inputs)} if args.arrival is None
                      else replay_delivery(*inputs, arrival=args.arrival))
            print(json.dumps(result, indent=2))
            return 0 if result["result"] in ("ACCEPT", "ON_TIME", "WAIT_AND_RESUME") else 1
        print(json.dumps(report(), indent=2))
        return 0
    except (AttributeError, KeyError, OSError, TypeError, ValueError, ZeroDivisionError) as exc:
        parser.error(f"invalid input: {exc}")


if __name__ == "__main__":
    raise SystemExit(main())
