import os
import argparse


def count_fragments(base_dir: str):
    if not os.path.isdir(base_dir):
        print(f'Base directory not found: {base_dir}')
        return 0

    graph_dirs = [d for d in os.listdir(base_dir) if d.startswith('graph_') and os.path.isdir(os.path.join(base_dir, d))]
    graph_dirs.sort()

    total_dirs = len(graph_dirs)
    total_graphs = 0

    for g in graph_dirs:
        gpath = os.path.join(base_dir, g)
        try:
            files = os.listdir(gpath)
        except Exception:
            files = []
        frag_count = sum(1 for f in files if f.endswith('.qasm') and f.startswith('qasm_'))
        total_graphs += frag_count
        print(f'{g}: {frag_count}')

    print(f'Total graphs: {total_graphs}')
    return total_graphs


def main():
    parser = argparse.ArgumentParser(description='Count fragments per graph and total graphs.')
    default_base = os.path.join(os.path.dirname(__file__), 'qasm_circuits')
    parser.add_argument('--base', default=default_base, help='Base directory containing qasm_circuits/graph_*')
    args = parser.parse_args()

    count_fragments(args.base)


if __name__ == '__main__':
    main()


