#!/usr/bin/env python3
"""
Graph Visualization Script with Route Highlighting (Clean version)

This script visualizes a graph from CSV data and highlights a specific driver's route.

Usage:
    python visualize_route.py <graph_id> <driver_id> <graphs_csv> <drivers_csv> <output_image>
    python visualize_route.py --list <graphs_csv> <drivers_csv>

Examples:
    python visualize_route.py 2 0 graphs.csv results.csv output.png
"""

import sys
import ast
import csv
import json
import re
import numpy as np
import networkx as nx
import matplotlib.pyplot as plt
from scipy.optimize import minimize


def parse_graph_matrix(matrix_str):
    """Parse matrix string from CSV into numpy array."""
    try:
        matrix_str_clean = re.sub(r'\bnp\.inf\b', 'null', matrix_str)
        matrix_str_clean = re.sub(r'\binf\b', 'null', matrix_str_clean)
        
        matrix = json.loads(matrix_str_clean)
        
        matrix_list = []
        for row in matrix:
            new_row = []
            for val in row:
                if val is None:
                    new_row.append(np.inf)
                else:
                    new_row.append(float(val))
            matrix_list.append(new_row)
        
        return np.array(matrix_list, dtype=float)
    except Exception as e:
        raise ValueError(f"Failed to parse matrix: {e}")


def parse_routes(routes_str):
    """Parse routes string from CSV into list of tuples."""
    try:
        routes = ast.literal_eval(routes_str)
        return routes
    except Exception as e:
        raise ValueError(f"Failed to parse routes: {e}")


def parse_route(route_str):
    """Parse route string from CSV into list of nodes."""
    try:
        route = ast.literal_eval(route_str)
        return route
    except Exception as e:
        raise ValueError(f"Failed to parse route: {e}")


def get_graphs_from_csv(graphs_csv):
    """Get all graph IDs from graphs CSV."""
    graph_ids = set()
    try:
        with open(graphs_csv, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                graph_ids.add(int(row['graph_index']))
    except Exception as e:
        print(f"Error reading graphs CSV: {e}")
    return graph_ids


def get_drivers_from_csv(drivers_csv):
    """Get all (graph_id, driver_id) pairs from drivers CSV."""
    driver_pairs = set()
    try:
        with open(drivers_csv, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                driver_pairs.add((int(row['graph_index']), int(row['driver_index'])))
    except Exception as e:
        print(f"Error reading drivers CSV: {e}")
    return driver_pairs


def list_available_data(graphs_csv, drivers_csv):
    """List only VALID graphs that exist in both files."""
    graphs = get_graphs_from_csv(graphs_csv)
    drivers = get_drivers_from_csv(drivers_csv)
    
    graphs_in_drivers = set(gid for gid, _ in drivers)
    valid_graphs = graphs & graphs_in_drivers
    
    print("\n" + "="*60)
    print("VALID GRAPHS (exist in both files)")
    print("="*60)
    
    try:
        with open(graphs_csv, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                graph_id = int(row['graph_index'])
                if graph_id in valid_graphs:
                    matrix = parse_graph_matrix(row['graph_matrix'])
                    print(f"Graph {graph_id}: {matrix.shape[0]} nodes")
    except Exception as e:
        print(f"Error reading graphs: {e}")
        return
    
    print("\n" + "="*60)
    print("AVAILABLE DRIVERS FOR VALID GRAPHS")
    print("="*60)
    
    drivers_by_graph = {}
    try:
        with open(drivers_csv, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                graph_id = int(row['graph_index'])
                if graph_id in valid_graphs:
                    driver_id = int(row['driver_index'])
                    route = parse_route(row['route'])
                    
                    if graph_id not in drivers_by_graph:
                        drivers_by_graph[graph_id] = []
                    drivers_by_graph[graph_id].append((driver_id, len(route)))
        
        for graph_id in sorted(drivers_by_graph.keys()):
            print(f"\nGraph {graph_id}:")
            for driver_id, route_len in sorted(drivers_by_graph[graph_id]):
                print(f"  Driver {driver_id}: route with {route_len} nodes")
    except Exception as e:
        print(f"Error reading drivers: {e}")
        return
    
    print()


def load_graph_data(graphs_csv, graph_id):
    """Load graph data from CSV file by graph_id."""
    with open(graphs_csv, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            if int(row['graph_index']) == graph_id:
                matrix = parse_graph_matrix(row['graph_matrix'])
                routes_start_end = parse_routes(row['routes_start_end'])
                return matrix, routes_start_end
    raise ValueError(f"Graph with ID {graph_id} not found in {graphs_csv}")


def load_driver_route(drivers_csv, graph_id, driver_id):
    """Load driver route from CSV file."""
    with open(drivers_csv, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            if int(row['graph_index']) == graph_id and int(row['driver_index']) == driver_id:
                route = parse_route(row['route'])
                return route
    raise ValueError(f"Driver {driver_id} for graph {graph_id} not found in {drivers_csv}")


def create_graph_from_matrix(matrix):
    """Create NetworkX graph from adjacency matrix."""
    G = nx.Graph()  # Use undirected graph for better layout
    n_nodes = matrix.shape[0]
    
    for i in range(n_nodes):
        G.add_node(i)

    for i in range(n_nodes):
        for j in range(n_nodes):
            weight = matrix[i][j]
            if weight > 0 and np.isfinite(weight):
                G.add_edge(i, j, weight=weight)
    
    return G


def get_route_edges(route):
    return [(route[i], route[i+1]) for i in range(len(route) - 1)]




def visualize_graph_with_route(G, route, output_file, graph_id, driver_id):
    """
    Visualize graph with highlighted route - clean version.
    """
    # Use multiple layout methods and pick the best one
    layouts = []
    
    # Try spring layout (force-directed)
    pos1 = nx.spring_layout(G, k=2, iterations=100, seed=42, scale=100)
    layouts.append(("spring", pos1))
    
    # Try kamada-kawai for better symmetry
    try:
        pos2 = nx.kamada_kawai_layout(G, scale=100)
        layouts.append(("kamada_kawai", pos2))
    except:
        pass
    
    # Try circular layout
    pos3 = nx.circular_layout(G, scale=100)
    layouts.append(("circular", pos3))
    
    # Use the first available layout (kamada_kawai is usually best for symmetry)
    pos = layouts[1][1] if len(layouts) > 1 else layouts[0][1]
    
    # Create figure without extra margins
    fig, ax = plt.subplots(figsize=(14, 14), dpi=150)
    
    # Get route edges
    route_edges = get_route_edges(route)
    
    # Draw all edges in light gray
    # Все рёбра графа — без стрелок (как было):
    nx.draw_networkx_edges(
        G, pos,
        edge_color='#d0d0d0',
        width=1.5,
        alpha=0.6,
        ax=ax
    )

    # Рёбра маршрута — СТРОГО по маршруту, с направлением и стрелкой:
    if route_edges:
        nx.draw_networkx_edges(
            G, pos,
            edgelist=route_edges,
            edge_color='#ff3333',
            width=4,
            alpha=0.99,
            arrows=True,
            arrowsize=24,
            arrowstyle='-|>',
            ax=ax,
            connectionstyle='arc3,rad=0.0'
        )

    # Draw all nodes
    nx.draw_networkx_nodes(G, pos, 
                           node_color='#4da6ff', 
                           node_size=400,
                           ax=ax)
    
    # Highlight route nodes
    route_nodes = set(route)
    nx.draw_networkx_nodes(G, pos,
                           nodelist=list(route_nodes),
                           node_color='#ff9900',
                           node_size=500,
                           ax=ax)
    
    # Draw labels (node indices only)
    nx.draw_networkx_labels(G, pos, 
                           font_size=9,
                           font_weight='bold',
                           font_color='black',
                           ax=ax)
    
    # Remove axes
    ax.axis('off')
    
    # Remove all padding
    plt.tight_layout(pad=0)
    
    # Save without whitespace
    plt.savefig(output_file, dpi=150, bbox_inches='tight', pad_inches=0.1, facecolor='white')
    print(f"✓ Graph visualization saved to {output_file}")
    plt.close()


def main():
    """Main function to run the visualization script."""
    if len(sys.argv) >= 2 and sys.argv[1] == '--list':
        if len(sys.argv) != 4:
            print("Usage: python visualize_route.py --list <graphs_csv> <drivers_csv>")
            sys.exit(1)
        list_available_data(sys.argv[2], sys.argv[3])
        sys.exit(0)
    
    if len(sys.argv) != 6:
        print(__doc__)
        sys.exit(1)
    
    try:
        graph_id = int(sys.argv[1])
        driver_id = int(sys.argv[2])
        graphs_csv = sys.argv[3]
        drivers_csv = sys.argv[4]
        output_file = sys.argv[5]
    except ValueError:
        print("Error: graph_id and driver_id must be integers")
        sys.exit(1)
    
    try:
        print(f"Loading graph {graph_id}...")
        matrix, routes_start_end = load_graph_data(graphs_csv, graph_id)
        print(f"✓ Graph loaded: {matrix.shape[0]} nodes")
        
        print(f"Loading route for driver {driver_id}...")
        route = load_driver_route(drivers_csv, graph_id, driver_id)
        print(f"✓ Route loaded: {len(route)} nodes")
        
        print("Creating graph...")
        G = create_graph_from_matrix(matrix)
        print(f"✓ Graph created: {G.number_of_nodes()} nodes, {G.number_of_edges()} edges")
        
        print("Visualizing graph...")
        visualize_graph_with_route(G, route, output_file, graph_id, driver_id)
        print("✓ Done!")
        
    except ValueError as e:
        print(f"✗ Error: {e}")
        print(f"\nTo see valid graphs, run:")
        print(f"  python {sys.argv[0]} --list {graphs_csv} {drivers_csv}")
        sys.exit(1)
    except Exception as e:
        print(f"✗ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()
