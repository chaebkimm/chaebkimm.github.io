"""Exact, ideal two-data-qubit parity-measurement design comparison.

Run with Python 3. No external packages or random samples are used.
The specification returns a parity bit and both data qubits. All readouts
in these models are ideal projective Z measurements. Basis order is |d0 d1>.
"""

from fractions import Fraction
from itertools import product


DATA = range(4)


def cnot(basis, control_mask, target_mask):
    """Permute a computational basis state by a controlled bit flip."""
    return (basis ^ target_mask) if basis & control_mask else basis


def reference(row, col):
    """Apply the ideal even and odd projectors to the operator |row><col|."""
    for bit, sector in enumerate(((0, 3), (1, 2))):
        if row in sector and col in sector:
            return {(bit, row, col): 1}
    return {}


def via_ancilla(row, col):
    """Append ancilla |0>, CNOT d0->a, CNOT d1->a, measure and release a."""
    def gates(data):
        state = data << 1
        state = cnot(state, 4, 1)
        return cnot(state, 2, 1)

    left, right = gates(row), gates(col)
    bit = left & 1
    if bit != (right & 1):
        return {}
    return {(bit, left >> 1, right >> 1): 1}


def in_place(row, col):
    """CNOT d0->d1, nondestructively measure d1, then undo the CNOT."""
    left, right = cnot(row, 2, 1), cnot(col, 2, 1)
    bit = left & 1
    if bit != (right & 1):
        return {}
    return {(bit, cnot(left, 2, 1), cnot(right, 2, 1)): 1}


def separate_readouts(row, col):
    """Project both data qubits, announce their XOR, hide the individual bits."""
    if row != col:
        return {}
    bit = (row >> 1) ^ (row & 1)
    return {(bit, row, col): 1}


def probabilities(result):
    """Trace out both data qubits, keeping only the classical branch."""
    return tuple(sum(result.get((bit, d, d), 0) for d in DATA)
                 for bit in (0, 1))


def phi_plus_result(design):
    """Input density matrix for (|00> + |11>)/sqrt(2)."""
    result = {}
    for row, col in product((0, 3), repeat=2):
        for entry, value in design(row, col).items():
            result[entry] = result.get(entry, 0) + Fraction(value, 2)
    return result


def joint_readout(result):
    """Joint P(parity=bit, X0 X1=sign). No normalization of empty branches."""
    joint = {}
    for bit, mass in enumerate(probabilities(result)):
        xx = sum(result.get((bit, data, data ^ 3), 0) for data in DATA)
        for sign in (+1, -1):
            joint[bit, sign] = Fraction(mass + sign * xx, 2)
    return joint


def compare(name, design, expected_full_mismatches, expected_xx_plus):
    # Equality on all 16 matrix units establishes equality on arbitrary states
    # by linearity, including when either data qubit has an external reference.
    mismatch = 0
    bit_mismatch = 0
    for row, col in product(DATA, repeat=2):
        observed, expected = design(row, col), reference(row, col)
        mismatch += observed != expected
        bit_mismatch += probabilities(observed) != probabilities(expected)
    assert mismatch == expected_full_mismatches
    assert bit_mismatch == 0

    output = phi_plus_result(design)
    assert probabilities(output) == (1, 0)
    expected_joint = {(0, +1): expected_xx_plus, (0, -1): 1 - expected_xx_plus,
                      (1, +1): 0, (1, -1): 0}
    assert joint_readout(output) == expected_joint
    print(f"{name}: full instrument matches {16 - mismatch}/16 matrix units;"
          f" parity output matches {16 - bit_mismatch}/16")
    print(f"  Bell input: P(even)=1; P(odd)=0;"
          f" P(even, XX=+1)={expected_xx_plus};"
          f" P(even, XX=-1)={1 - expected_xx_plus}")


if __name__ == "__main__":
    compare("Ancilla parity", via_ancilla, 0, Fraction(1))
    compare("In-place parity", in_place, 0, Fraction(1))
    compare("Separate measurements and XOR", separate_readouts, 4, Fraction(1, 2))
