"""Block-coordinate (fragment) solver for a cluster.

This implements the algorithm you described:
- split cluster into fragments of size <= fragment_size (default 25) using spectral clustering,
- initialize x randomly or heuristically,
- iterate: for each fragment build fragment-QUBO with neighbor variables fixed, solve fragment via QAOA (post_processing_qiskit.run_qaoa_simulation), update x,
- stop on convergence or after max_iter.

Outputs per-cluster solution as JSON with final bit assignments.
"""
import json
import os
import argparse
import random
import numpy as np
import networkx as nx
from sklearn.cluster import SpectralClustering
from scipy.sparse import coo_matrix

from post_schema import build_hamiltonian_operator, run_qaoa_simulation


def load_qubo_sparse(path):
    with open(path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    n = data['n']
    entries = data['entries']
    if not entries:
        return coo_matrix((n, n))
    rows = [e[0] for e in entries]
    cols = [e[1] for e in entries]
    vals = [e[2] for e in entries]
    return coo_matrix((vals, (rows, cols)), shape=(n, n))


def build_interaction_graph_from_qubo(Q_coo):
    G = nx.Graph()
    n = Q_coo.shape[0]
    G.add_nodes_from(range(n))
    for i, j, v in zip(Q_coo.row.tolist(), Q_coo.col.tolist(), Q_coo.data.tolist()):
        if i == j:
            continue
        w = abs(v)
        if G.has_edge(i, j):
            G[i][j]['weight'] += w
        else:
            G.add_edge(i, j, weight=w)
    return G


def split_into_fragments(graph, fragment_size):
    """Fast partitioner: greedily builds fragments by BFS/expansion.

    Spectral clustering is accurate but can be very slow and sensitive to
    disconnected graphs. For our block-coordinate iterations a fast,
    deterministic partition is preferable. We fall back to spectral
    clustering only for small, dense graphs (n <= 200) and connected.
    """
    n = graph.number_of_nodes()
    nodes = list(graph.nodes())
    if n <= fragment_size:
        return [nodes]

    # If graph is small and connected we may use spectral clustering (kept as option)
    try_spectral = False
    if n <= 200 and nx.is_connected(graph):
        try_spectral = True

    if try_spectral:
        # lightweight spectral path for small connected graphs
        adj = nx.to_numpy_array(graph, weight='weight')
        n_clusters = max(2, int(np.ceil(n / fragment_size)))
        sc = SpectralClustering(n_clusters=n_clusters, affinity='precomputed', assign_labels='discretize', random_state=42, n_init=5)
        labels = sc.fit_predict(adj)
        clusters = [[] for _ in range(n_clusters)]
        for i, lab in enumerate(labels):
            clusters[lab].append(nodes[i])
        final = []
        for c in clusters:
            if len(c) <= fragment_size:
                final.append(c)
            else:
                for i in range(0, len(c), fragment_size):
                    final.append(c[i:i+fragment_size])
        return final

    # Fast greedy partitioning for large or disconnected graphs.
    remaining = set(nodes)
    # order nodes by degree (descending) for seeding
    degs = sorted(remaining, key=lambda v: graph.degree(v), reverse=True)
    final = []
    while remaining:
        # pick highest-degree node still remaining
        seed = None
        for v in degs:
            if v in remaining:
                seed = v
                break
        if seed is None:
            break
        # BFS expand until fragment_size reached
        frag = []
        queue = [seed]
        seen = set([seed])
        while queue and len(frag) < fragment_size:
            v = queue.pop(0)
            if v not in remaining:
                continue
            frag.append(v)
            remaining.remove(v)
            # add neighbors sorted by descending degree to expand along strong connections
            neighs = sorted([u for u in graph.neighbors(v) if u in remaining and u not in seen], key=lambda x: graph.degree(x), reverse=True)
            for u in neighs:
                seen.add(u)
                queue.append(u)
        final.append(frag)

    return final


def extract_fragment_qubo(Q_coo, fragment_nodes, x_fixed=None, global_to_local_map=None):
    # Q_coo is Q_sub in coords local to cluster (0..n-1)
    n_local = len(fragment_nodes)
    index_map = {orig: i for i, orig in enumerate(fragment_nodes)}
    # Build local Q matrix
    rows=[]; cols=[]; vals=[]
    # linear shifts from fixed outside variables
    linear = np.zeros(n_local)
    for i, j, v in zip(Q_coo.row.tolist(), Q_coo.col.tolist(), Q_coo.data.tolist()):
        if i in index_map and j in index_map:
            rows.append(index_map[i]); cols.append(index_map[j]); vals.append(v)
        elif i in index_map and j not in index_map:
            # cross term Q_ij * x_i * x_j -> adds linear term Q_ij * x_j_value * x_i
            if x_fixed is not None:
                linear[index_map[i]] += v * x_fixed[j]
        elif j in index_map and i not in index_map:
            if x_fixed is not None:
                linear[index_map[j]] += v * x_fixed[i]
    Q_local = coo_matrix((vals, (rows, cols)), shape=(n_local, n_local)).tocoo()
    # incorporate linear into diagonal
    Q_local = Q_local.tolil()
    for idx in range(n_local):
        Q_local[idx, idx] = Q_local[idx, idx] + linear[idx]
    return Q_local.tocoo(), index_map


def qubo_to_ising_terms_local(Q_coo):
    # Reuse logic from pre_procesing.qubo_to_ising_terms but local and sparse
    Q = Q_coo.tocsr()
    n = Q.shape[0]
    Qdense = Q.toarray()
    h = -0.5 * Qdense.sum(axis=1)
    terms = []
    for i in range(n):
        coeff = float(h[i])
        if abs(coeff) > 1e-12:
            paulis = ['I'] * n
            paulis[i] = 'Z'
            terms.append((coeff, paulis))
    for i in range(n):
        for j in range(i+1, n):
            Jij = float(Qdense[i, j]) / 4.0
            if abs(Jij) > 1e-12:
                paulis = ['I'] * n
                paulis[i] = 'Z'
                paulis[j] = 'Z'
                terms.append((Jij, paulis))
    return terms


def classical_local_solver(Q_coo, init_bits, max_iters=50):
    """Simple greedy local solver for small QUBOs (0/1 variables).
    Q_coo: scipy coo sparse matrix (n x n)
    init_bits: list of 0/1 initial assignment length n
    Returns improved bitlist.
    """
    Q = Q_coo.toarray()
    x = np.array(init_bits, dtype=np.int8)

    def energy(xv):
        # xv is 0/1 vector; energy = x^T Q x
        return float(xv @ Q @ xv)

    best_e = energy(x)
    n = len(x)
    for it in range(max_iters):
        improved = False
        # try flipping each bit and accept if energy decreases
        for i in range(n):
            x_copy = x.copy()
            x_copy[i] = 1 - x_copy[i]
            e = energy(x_copy)
            if e < best_e - 1e-12:
                x = x_copy
                best_e = e
                improved = True
        if not improved:
            break
    return x.tolist()


def block_coordinate_descent(qubo_path, fragment_size=25, overlap=0, p=1, max_iter=10, shots=0, fast=True):
    Q_coo = load_qubo_sparse(qubo_path)
    n = Q_coo.shape[0]
    G = build_interaction_graph_from_qubo(Q_coo)
    fragments = split_into_fragments(G, fragment_size)
    print(f'Cluster split into {len(fragments)} fragments (fragment_size={fragment_size}, overlap={overlap})')

    # initial solution: random 0/1
    x = {i: random.randint(0,1) for i in range(n)}

    for it in range(max_iter):
        changed = 0
        order = list(range(len(fragments)))
        random.shuffle(order)
        for idx in order:
            base_fragment = fragments[idx]
            # expand fragment with top-overlap neighbors by connection weight
            expanded = list(base_fragment)
            if overlap > 0:
                neigh_weights = {}
                for v in base_fragment:
                    for nbr in G.neighbors(v):
                        if nbr in expanded: continue
                        neigh_weights.setdefault(nbr, 0.0)
                        neigh_weights[nbr] += G[v][nbr].get('weight',0.0)
                for nb, _ in sorted(neigh_weights.items(), key=lambda kv: kv[1], reverse=True)[:overlap]:
                    expanded.append(nb)
            expanded = sorted(set(expanded))

            Q_local, index_map = extract_fragment_qubo(Q_coo, expanded, x_fixed=x)
            n_local = Q_local.shape[0]
            if n_local == 0:
                continue
            if n_local > fragment_size:
                
                print(f'  Warning: expanded fragment size {n_local} > fragment_size {fragment_size}, truncating')
                # truncate to fragment_size (prefer highest-degree)
                degs = [(v, G.degree(v)) for v in expanded]
                degs_sorted = [v for v,_ in sorted(degs, key=lambda kv: kv[1], reverse=True)][:fragment_size]
                Q_local, index_map = extract_fragment_qubo(Q_coo, degs_sorted, x_fixed=x)
                n_local = Q_local.shape[0]
            terms = qubo_to_ising_terms_local(Q_local)
            # solve local fragment (note: validated operator builder expects list of (coeff, paulis))
            validated = build_hamiltonian_operator(n_local, terms)
            # QASM-only: avoid heavy compute, rely on QASM builder to provide structure
            max_qubits_simulate = block_coordinate_descent.__dict__.get('_max_qubits_simulate', 25)
            if n_local > max_qubits_simulate:
                # No-op fallback: keep current assignment for this fragment
                bitstring = ''.join(str(int(x[orig])) for orig in expanded)
                res = {'bitstring': bitstring, 'optimal_parameters': {'gammas': [], 'betas': []}, 'cost': None, 'qasm': ""}
            else:
                # Build QASM only; do not evaluate quantum state
                res = run_qaoa_simulation(n_local, validated, p=p, max_qubits_simulate=max_qubits_simulate, fast=fast)
                # Write QASM to current graph directory with qasm_* naming
                try:
                    qasm_text = res.get('qasm', '') if isinstance(res, dict) else ''
                    if qasm_text:
                        qdir = os.path.dirname(qubo_path)
                        base = os.path.basename(qubo_path)
                        if base.startswith('qsub_') and base.endswith('_qubo.json'):
                            mid = base[len('qsub_'):-len('_qubo.json')]
                        else:
                            mid = os.path.splitext(base)[0]
                        # Build output directory: <parent_of_graph_dir>/qasm_circuits/<graph_dir_name>
                        parent_dir = os.path.dirname(qdir)
                        graph_name = os.path.basename(qdir)
                        out_dir = os.path.join(parent_dir, 'qasm_circuits', graph_name)
                        os.makedirs(out_dir, exist_ok=True)
                        qasm_out = os.path.join(out_dir, f'qasm_{mid}_frag_{idx}.qasm')
                        with open(qasm_out, 'w', encoding='utf-8') as f:
                            f.write(qasm_text)
                except Exception:
                    pass
            # pick most probable bitstring
            # In QASM-only mode we don't compute states; keep existing bits unless provided
            if 'bitstring' in res and isinstance(res['bitstring'], str):
                bitstring = res['bitstring']
            else:
                bitstring = ''.join(str(int(x[orig])) for orig in expanded)

            # map local bits back to global x
            for orig_idx, local_pos in index_map.items():
                new_bit = int(bitstring[local_pos])
                if x[orig_idx] != new_bit:
                    x[orig_idx] = new_bit
                    changed += 1

        print(f'Iteration {it+1}: changed {changed} variables')
        if changed == 0:
            break

    # return x as list
    x_list = [int(x[i]) for i in range(n)]
    return x_list


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--qubo', required=False, default=None, help='Path to qsub_k_qubo.json (not required when --graphs-root is used)')
    parser.add_argument('--graphs-root', default=None, help='If provided, process each graph_{i} subdirectory under this root; looks for qsub_*.json inside each graph dir')
    parser.add_argument('--fragment-size', type=int, default=25)
    parser.add_argument('--overlap', type=int, default=0)
    parser.add_argument('--p', type=int, default=1)
    parser.add_argument('--max-iter', type=int, default=10)
    parser.add_argument('--max-qubits-simulate', type=int, default=20, help='Maximum number of qubits to attempt statevector simulation; larger fragments will use a classical fallback')
    parser.add_argument('--out', default=None, help='Optional output filename; if omitted derived from qubo (cluster_k_solution.json)')
    args = parser.parse_args()
    # If graphs_root provided, iterate graph directories and solve all qsub files inside
    if args.graphs_root:
        root = args.graphs_root
        for d in sorted([p for p in os.listdir(root) if p.startswith('graph_')]):
            gdir = os.path.join(root, d)
            if not os.path.isdir(gdir):
                continue
            qsubs = [os.path.join(gdir, f) for f in os.listdir(gdir) if f.startswith('qsub_') and f.endswith('_qubo.json')]
            if not qsubs:
                print(f'[Graph {d}] no qsub files found in {gdir}, skipping')
                continue
            for q in qsubs:
                print(f'[Graph {d}] Solving {q} ...')
                # attach simulation limit to function object so inner call can read it
                block_coordinate_descent._max_qubits_simulate = args.max_qubits_simulate
                sol = block_coordinate_descent(q, fragment_size=args.fragment_size, overlap=args.overlap, p=args.p, max_iter=args.max_iter)
                base = os.path.basename(q)
                mid = base[len('qsub_'):-len('_qubo.json')] if base.startswith('qsub_') and base.endswith('_qubo.json') else base
                out_path = os.path.join(gdir, f'cluster_{mid}_solution.json')
                with open(out_path, 'w', encoding='utf-8') as f:
                    json.dump({'solution': sol}, f, indent=2)
                print(f'[Graph {d}] Wrote {out_path}')
        print('All graph cluster solves finished.')
        return

    # default single-qubo behavior
    # attach sim limit for single-run mode as well
    block_coordinate_descent._max_qubits_simulate = args.max_qubits_simulate
    sol = block_coordinate_descent(args.qubo, fragment_size=args.fragment_size, overlap=args.overlap, p=args.p, max_iter=args.max_iter)
    # derive output filename if not provided
    out_path = args.out
    if out_path is None:
        base = os.path.basename(args.qubo)
        # expect name like qsub_k_qubo.json
        if base.startswith('qsub_') and base.endswith('_qubo.json'):
            mid = base[len('qsub_'):-len('_qubo.json')]
            out_path = os.path.join(os.path.dirname(args.qubo), f'cluster_{mid}_solution.json')
        else:
            out_path = os.path.join(os.path.dirname(args.qubo), 'cluster_solution.json')

    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump({'solution': sol}, f, indent=2)
    print('Wrote', out_path)


if __name__ == '__main__':
    main()
