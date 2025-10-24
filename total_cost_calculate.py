import csv
import ast
import argparse


INF_PLACEHOLDER = 1e10


def read_data(filename):
    with open(filename, 'r', encoding='utf-8') as data:
        routes = dict()
        data.readline()
        reader = csv.reader(data)

        for row in reader:
            graph_index = int(row[0])
            driver_index = int(row[1])
            route_str = row[2]

            route_list = ast.literal_eval(route_str)

            if graph_index in routes.keys():
                routes[graph_index].append({driver_index: route_list})
            else:
                routes[graph_index] = [{driver_index: route_list}]

        return routes


def safe_literal_eval_with_inf(s):
    return ast.literal_eval(s.replace('inf', str(INF_PLACEHOLDER)))


def replace_inf(matrix):
    return [[1e9 if x == INF_PLACEHOLDER else x for x in row] for row in matrix] # 1e9


def calculate_cost(input_file, routes, output_file):

    with open(input_file, 'r', encoding='utf-8') as data:
        reader = csv.reader(data)
        header = next(reader)
        rows = list(reader)

    graph_costs = []

    for idx, row in enumerate(rows):
        graph_index = int(row[0])
        graph_matrix = safe_literal_eval_with_inf(row[1])

        adj_matrix = replace_inf(graph_matrix)

        edge_load = find_edge_load(routes[graph_index])

        graph_cost, costs = find_total_cost(routes[graph_index], edge_load, adj_matrix)

        graph_costs.append(graph_cost)

    # with open(output_file, 'w', encoding='utf-8') as out:
    #     for graph_idx, records in routes.items():
    #         for record in records:
    #             for driver, (route, cost) in record.items():
    #                 out.write(f'{graph_idx}, {driver}, {route}, {cost}\n')
    #     out.write(f'{sum(graph_costs)}')

    with open(output_file, 'w', encoding='utf-8') as file_out:
        file_out.write('Total cost\n')
        file_out.write(f'{sum(graph_costs)}')


def find_edge_load(routes):
    edge_load = dict()

    for row in routes:
        for driver, route in row.items():
            for i in range(len(route) - 1):
                key = (route[i], route[i + 1])
                edge_load[key] = edge_load.get(key, 0) + 1

    return edge_load


def find_total_cost(routes, edge_load, adj_matrix):
    costs = list()

    for row in routes:
        for driver, route in row.items():
            cur_cost = 0
            for i in range(len(route) - 1):
                key = (route[i], route[i + 1])
                weight = edge_load[key]
                if weight >= 1e9:
                    continue
                cur_cost += weight * adj_matrix[key[0]][key[1]]
            row[driver] = (row[driver], cur_cost)
            costs.append(cur_cost)

    total_cost = sum(costs)

    return total_cost, costs


def main():
    parser = argparse.ArgumentParser(
        description='Расчет стоимости маршрутов в ответе'
    )

    # Добавление позиционных аргументов
    parser.add_argument(
        'routes_file',
        type=str,
        help='Имя CSV файла с составленными маршрутами водителей'
    )
    parser.add_argument(
        'input_file',
        type=str,
        help='Имя CSV файла с входными данными'
    )
    parser.add_argument(
        'output_file',
        type=str,
        help='Имя выходного файла для результатов вычисления стоимости маршрутов'
    )

    # Парсинг аргументов
    args = parser.parse_args()

    # Выполнение программы
    routes = read_data(args.routes_file)
    calculate_cost(args.input_file, routes, args.output_file)


if __name__ == "__main__":
    main()
