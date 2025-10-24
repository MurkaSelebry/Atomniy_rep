"""
QAOA circuit builder to export OpenQASM for Ising Hamiltonians produced by pre_procesing.py.

Reads `*_hamiltonian.json` (list of {"coefficient": float, "paulis": ["Z","I",...]}) and builds a QAOA
quantum circuit with p layers, then exports it as OpenQASM (QASM3 if available, otherwise QASM2).

Usage examples:
  - Single file:
      python post_processing_qiskit.py --hamiltonian qsub_0_hamiltonian.json --p 1 --out qaoa.qasm
  - Batch over graphs directory:
      python post_processing_qiskit.py --graphs-root ./QSheme --p 1
"""
import json
import argparse
import math
from typing import List, Tuple, Dict, Optional

import numpy as np
import os

try:
    # We only need core qiskit to build circuits and export QASM
    from qiskit import QuantumCircuit
except Exception as e:
    raise ImportError("Qiskit is required for post_processing_qiskit.py. Install with 'pip install qiskit'\nOriginal error: {}".format(e))


def load_ising_json(path: str) -> Tuple[int, List[Tuple[float, List[str]]]]:
    """Load Ising JSON created by pre_procesing.py

    Returns (n_qubits, terms) where terms is list of (coefficient, pauli_list)
    """
    with open(path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    if not isinstance(data, list):
        raise ValueError('Hamiltonian JSON should be a list of terms')

    if len(data) == 0:
        return 0, []

    n_qubits = len(data[0]['paulis'])
    terms = []
    for t in data:
        coeff = float(t['coefficient'])
        paulis = t['paulis']
        if len(paulis) != n_qubits:
            raise ValueError('Inconsistent pauli string lengths')
        terms.append((coeff, paulis))

    return n_qubits, terms


def pauli_list_to_label(paulis: List[str]) -> str:
    """Convert a list like ['Z','I','Z'] to the pauli label string 'ZIZ'."""
    for p in paulis:
        if p not in ('I', 'Z'):
            raise ValueError(f'Unsupported Pauli {p}, only I and Z supported')
    return ''.join(paulis)


def build_hamiltonian_operator(n_qubits: int, terms: List[Tuple[float, List[str]]]):
    """Validate and return the terms list for use by the custom QAOA runner."""
    validated = []
    for coeff, paulis in terms:
        if len(paulis) != n_qubits:
            raise ValueError('Inconsistent pauli string lengths')
        validated.append((float(coeff), paulis))
    return validated


def classical_postprocess(counts: Dict[str, int]) -> Tuple[str, float]:
    """Return best bitstring and its frequency-normalized score (raw counts)"""
    best = max(counts.items(), key=lambda kv: kv[1])
    return best[0], best[1]


def build_qaoa_circuit(n_qubits: int, terms: List[Tuple[float, List[str]]], gammas: List[float], betas: List[float]) -> QuantumCircuit:
    qc = QuantumCircuit(n_qubits)
    # initial layer: uniform superposition
    for q in range(n_qubits):
        qc.h(q)

    p = len(gammas)
    for layer in range(p):
        gamma = gammas[layer]
        beta = betas[layer]
        # cost unitaries
        for coeff, paulis in terms:
            # find indices where pauli is Z
            idxs = [i for i, pstr in enumerate(paulis) if pstr == 'Z']
            if len(idxs) == 0:
                continue
            # apply CNOT ladder to target the last index
            if len(idxs) == 1:
                qc.rz(2.0 * gamma * coeff, idxs[0])
            else:
                target = idxs[-1]
                controls = idxs[:-1]
                for c in controls:
                    qc.cx(c, target)
                qc.rz(2.0 * gamma * coeff, target)
                for c in reversed(controls):
                    qc.cx(c, target)

        # mixer
        for q in range(n_qubits):
            qc.rx(2.0 * beta, q)

    return qc


def build_qaoa_qasm(n_qubits: int, terms: List[Tuple[float, List[str]]], gammas: List[float], betas: List[float], qasm_version: str = 'auto') -> str:
    """Build the QAOA circuit and return its OpenQASM representation.

    qasm_version:
        - '3'   -> force QASM3 using qiskit.qasm3.dumps
        - '2'   -> force legacy QASM2 using QuantumCircuit.qasm()
        - 'auto' (default) -> try QASM3, fallback to QASM2
    """
    qc = build_qaoa_circuit(n_qubits, terms, gammas, betas)

    # Try QASM3 first if requested/available
    if qasm_version in ('3', 'auto'):
        try:
            from qiskit.qasm3 import dumps as qasm3_dumps  # type: ignore
            return qasm3_dumps(qc)
        except Exception:
            if qasm_version == '3':
                # Explicit QASM3 requested but unavailable
                raise
            # else fall through to QASM2

    # Fallback to QASM2
    try:
        return qc.qasm()
    except Exception:
        # As a very last resort, return an empty string to keep output contract
        return ""


def expectation_from_counts(n_qubits: int, terms: List[Tuple[float, List[str]]], counts: Dict[str, int]) -> float:
    """Deprecated: kept for compatibility; not used in QASM-only mode."""
    return float('nan')


def evaluate_cost_via_sampling(n_qubits: int, terms: List[Tuple[float, List[str]]], gammas: List[float], betas: List[float], backend=None, shots: int = 2048) -> float:
    """Deprecated: kept for compatibility; not used in QASM-only mode."""
    return float('nan')


def expectation_from_statevector(statevector, n_qubits: int, terms: List[Tuple[float, List[str]]]) -> float:
    """Deprecated: kept for compatibility; not used in QASM-only mode."""
    return float('nan')


def run_qaoa_simulation(n_qubits: int, terms: List[Tuple[float, List[str]]], p: int = 1, max_qubits_simulate: int = 25, fast: bool = True) -> Dict:
    """QASM-focused runner: build a QAOA circuit with simple heuristic parameters and export QASM.

    - Preserves the qubit limit flag (max_qubits_simulate). If n_qubits exceeds the limit,
      returns an empty QASM string and parameters but does not attempt any simulation.
    - 'fast' is accepted for compatibility but has no effect in QASM-only mode.
    """
    if n_qubits > max_qubits_simulate:
        gammas = [0.0] * p
        betas = [0.0] * p
        return {
            'cost': None,
            'optimal_parameters': {'gammas': gammas, 'betas': betas},
            'raw': None,
            'qasm': "",
        }

    # Simple fixed parameters to avoid heavy optimization
    gammas = [math.pi / 4.0] * p
    betas = [math.pi / 4.0] * p
    qasm_text = build_qaoa_qasm(n_qubits, terms, gammas, betas, qasm_version='auto')
    return {
        'cost': None,
        'optimal_parameters': {'gammas': gammas, 'betas': betas},
        'raw': None,
        'qasm': qasm_text,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--hamiltonian', '-H', required=True, help='Path to qsub_0_hamiltonian.json')
    parser.add_argument('--graphs-root', default=None, help='If provided, process each graph_{i} directory and run on any qsub_*_hamiltonian.json files inside')
    parser.add_argument('--p', type=int, default=1)
    parser.add_argument('--shots', type=int, default=0, help='Ignored in QASM-only mode')
    parser.add_argument('--out', default='qiskit_result.json')
    args = parser.parse_args()
    # If graphs_root provided, run on all qsub_*_hamiltonian.json in each graph dir
    if args.graphs_root:
        root = args.graphs_root
        for d in sorted([p for p in os.listdir(root) if p.startswith('graph_')]):
            gdir = os.path.join(root, d)
            if not os.path.isdir(gdir):
                continue
            hfiles = [os.path.join(gdir, f) for f in os.listdir(gdir) if f.endswith('_hamiltonian.json') and f.startswith('qsub_')]
            for h in hfiles:
                print(f'[Graph {d}] Running QAOA on {h} ...')
                n_qubits, terms = load_ising_json(h)
                ham_terms = build_hamiltonian_operator(n_qubits, terms)
                res = run_qaoa_simulation(n_qubits, ham_terms, p=args.p)
                outname = os.path.join(gdir, os.path.basename(h).replace('_hamiltonian.json', '_qiskit_result.json'))
                with open(outname, 'w', encoding='utf-8') as f:
                    json.dump(res, f, ensure_ascii=False, indent=2)
                print(f'[Graph {d}] Wrote {outname}')
        print('All graph QAOA simulations finished.')
        return

    n_qubits, terms = load_ising_json(args.hamiltonian)
    print(f'Loaded Hamiltonian with {n_qubits} qubits and {len(terms)} terms')

    ham_terms = build_hamiltonian_operator(n_qubits, terms)

    print('Prepared Hamiltonian terms; building QAOA QASM ...')
    res = run_qaoa_simulation(n_qubits, ham_terms, p=args.p)

    # In QASM-only mode we do not perform sampling or statevector computations

    with open(args.out, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=2)

    print('QASM build finished. Results written to', args.out)


if __name__ == '__main__':
    main()
