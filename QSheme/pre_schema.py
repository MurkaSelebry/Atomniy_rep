import numpy as np
import networkx as nx
from sklearn.cluster import SpectralClustering
from scipy.sparse import lil_matrix, find
import matplotlib.pyplot as plt # Для визуализации (опционально)
import warnings
import ast
import csv
import os
import json
import argparse

# --- Параметры ---
# Максимальный размер кластера (спинов/переменных), 
# соответствующий ограничению ~300 спинов
MAX_SUBPROBLEM_SIZE = 300

def generate_dummy_qubo(num_variables, interaction_density=0.05, max_interaction=5.0):
    """
    Генерирует СЛУЧАЙНУЮ разреженную симметричную матрицу QUBO Q для ДЕМОНСТРАЦИИ.
    В РЕАЛЬНОЙ ЗАДАЧЕ эта матрица Q должна быть ВЫЧИСЛЕНА на основе
    дорожной сети, маршрутов, H_Cost, H_Constraint, H_Congestion.
    Возвращает матрицу Q в формате LIL (для удобства заполнения) и списки
    координат и значений недиагональных элементов для построения графа.
    """
    print(f"Генерация фиктивной QUBO для {num_variables} переменных...")
    # Используем LIL формат для удобного добавления элементов
    Q_lil = lil_matrix((num_variables, num_variables))
    num_interactions = int(num_variables * (num_variables - 1) / 2 * interaction_density)

    coeffs_i = []
    coeffs_j = []
    coeffs_Qij = [] # Веса для графа - это коэффициенты взаимодействия Qij

    # Генерация взаимодействий (недиагональные элементы Qij, отвечают за H_Congestion)
    added_edges = set() # Чтобы не добавлять ребра дважды
    count = 0
    while count < num_interactions:
        i = np.random.randint(0, num_variables)
        j = np.random.randint(0, num_variables)
        if i != j:
            # Убедимся, что ребро еще не добавлено (обрабатываем пары (i,j) и (j,i) как одну)
            edge = tuple(sorted((i, j)))
            if edge not in added_edges:
                # Коэффициент взаимодействия Qij - вес ребра в графе
                interaction_strength = np.random.uniform(0.1, max_interaction) # Сила взаимодействия
                Q_lil[i, j] = interaction_strength
                Q_lil[j, i] = interaction_strength # QUBO матрица симметрична для H_Congestion
                coeffs_i.append(i)
                coeffs_j.append(j)
                coeffs_Qij.append(interaction_strength) # Используем сам Qij как вес
                added_edges.add(edge)
                count += 1

    # Можно добавить и диагональные элементы (линейные члены h_i из H_Cost, H_Constraint),
    # но они не используются для построения графа взаимодействий H_Congestion.
    # for i in range(num_variables):
    #     Q_lil[i, i] = np.random.uniform(-1.0, 1.0)

    print(f"Сгенерировано {len(coeffs_Qij)} взаимодействий (ребер графа).")
    # Возвращаем в LIL и списки ребер
    return Q_lil, coeffs_i, coeffs_j, coeffs_Qij


def parse_data_csv(csv_path):
    """
    Читает `data.csv` из папки `QSheme` и возвращает:
      - adjacency_matrix: 2D list (with inf for no-edge)
      - routes: list of [start, end] pairs
    Формат ожидается как в предоставленном файле: колонки graph_matrix и routes_start_end
    """
    if not os.path.exists(csv_path):
        raise FileNotFoundError(f"data.csv not found at {csv_path}")
    graphs = []
    with open(csv_path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        idx = 0
        for row in reader:
            graph_index = None
            # Попробуем извлечь явный индекс графа, если он есть
            if 'graph_index' in row and row['graph_index']:
                try:
                    graph_index = int(row['graph_index'])
                except Exception:
                    graph_index = row['graph_index']
            else:
                graph_index = idx

            graph_matrix_raw = row.get('graph_matrix')
            routes_raw = row.get('routes_start_end')
            if graph_matrix_raw is None or routes_raw is None:
                raise ValueError('data.csv missing expected columns graph_matrix or routes_start_end')

            # Преобразуем строковое представление в питоновские структуры
            # data.csv использует токен `inf` — ast.literal_eval не распознаёт его,
            # поэтому допускаем безопасный eval с явным определением имени inf.
            safe_globals = {"__builtins__": None, "inf": float('inf')}
            adjacency_matrix = eval(graph_matrix_raw, safe_globals, {})
            routes = ast.literal_eval(routes_raw)

            graphs.append({
                'graph_index': graph_index,
                'adjacency_matrix': adjacency_matrix,
                'routes': routes
            })
            idx += 1
    print(graphs)
    if not graphs:
        raise ValueError('data.csv appears empty or malformed')

    return graphs


def generate_qubo_from_data(adjacency_matrix, routes, lambda_congestion=1.0):
    """
    Построение QUBO из графа и списка маршрутов.
    Подход (упрощённо): каждая пара (vehicle, route) соответствует переменной x_k.
    Линейные члены h_i — длина маршрута (стоимость времени в пути).
    Квадратичные члены Q_ij — вклад перегрузки (Congestion) пропорционален числу пересечений сегментов.

    Возвращает: Q_lil, coeffs_i, coeffs_j, coeffs_Qij
    """
    num_routes = len(routes)
    # Предположим, что route = [u, v] — концевые вершины; для упрощения используем кратчайший путь длину
    # Преобразуем adjacency_matrix в NetworkX граф для поиска кратчайших путей
    G = nx.DiGraph()
    n = len(adjacency_matrix)
    for i in range(n):
        for j in range(n):
            w = adjacency_matrix[i][j]
            if w != float('inf') and i != j:
                # Если вес конечный, добавляем ребро
                try:
                    weight = float(w)
                except Exception:
                    continue
                G.add_edge(i, j, weight=weight)

    # Вычисляем маршруты как списки вершин и их суммарную длину
    route_nodes = []  # список списков вершин на маршруте
    route_lengths = []
    for (s, t) in routes:
        try:
            path = nx.shortest_path(G, source=s, target=t, weight='weight')
            length = nx.shortest_path_length(G, source=s, target=t, weight='weight')
        except Exception:
            # если путь не найден — используем прямую пару [s,t] и large cost
            path = [s, t]
            length = 1e6
        route_nodes.append(path)
        route_lengths.append(length)

    # QUBO: создаём диагональ с линейными коэффициентами = route_lengths (нормируем)
    Q_lil = lil_matrix((num_routes, num_routes))
    coeffs_i = []
    coeffs_j = []
    coeffs_Qij = []

    max_len = max(route_lengths) if route_lengths else 1.0
    # Линейные члены: положительная стоимость — минимизируем выбор маршрутов с большой длиной
    for i, length in enumerate(route_lengths):
        Q_lil[i, i] = length / max_len

    # Квадратичные члены: для каждой пары просчитываем пересечение сегментов (ребёр пути)
    # Чем больше общих ребёр — тем сильнее взаимодействие (положительный вклад к штрафу congestion)
    def path_edges(node_list):
        return set((node_list[k], node_list[k+1]) for k in range(len(node_list)-1))

    path_edge_sets = [path_edges(p) for p in route_nodes]

    for i in range(num_routes):
        for j in range(i+1, num_routes):
            inter = path_edge_sets[i].intersection(path_edge_sets[j])
            if not inter:
                continue
            # сила взаимодействия — число общих сегментов (можно масштабировать по длинам)
            strength = lambda_congestion * len(inter) / max(1, min(len(path_edge_sets[i]), len(path_edge_sets[j])))
            Q_lil[i, j] = strength
            Q_lil[j, i] = strength
            coeffs_i.append(i)
            coeffs_j.append(j)
            coeffs_Qij.append(strength)

    # Возвращаем также рассчитанные маршруты и их длины
    return Q_lil, coeffs_i, coeffs_j, coeffs_Qij, route_nodes, route_lengths


def qubo_to_ising_terms(Q_lil):
    """
    Преобразует QUBO (матрица Q в формате LIL) в список членов гамильтониана Изинга
    в виде (coefficient, pauli_array), где pauli_array - список строк 'Z' или 'I'.

    Используем преобразование xi = (1 - zi)/2, где zi \\in {-1,1}.
    Тогда для симметричной Q: Jij = Q_ij / 4, h_i = -0.5 * sum_j Q_ij.
    """
    Q = Q_lil.tocsr()
    n = Q.shape[0]
    Qdense = Q.toarray()

    # однокубитные члены h_i
    h = -0.5 * Qdense.sum(axis=1)

    terms = []
    # single-body
    for i in range(n):
        coeff = float(h[i])
        if abs(coeff) > 1e-12:
            paulis = ['I'] * n
            paulis[i] = 'Z'
            terms.append((coeff, paulis))

    # two-body
    for i in range(n):
        for j in range(i+1, n):
            Jij = float(Qdense[i, j]) / 4.0
            if abs(Jij) > 1e-12:
                paulis = ['I'] * n
                paulis[i] = 'Z'
                paulis[j] = 'Z'
                terms.append((Jij, paulis))

    return terms


def save_hamiltonian_for_qsharp(path, ising_terms):
    """
    Сохраняет список ising_terms в JSON, формат:
      [ {"coefficient": float, "paulis": ["Z","I",... ] }, ... ]
    Этот JSON можно потом прочитать и преобразовать в ProblemHamiltonian в Q#.
    """
    serial = []
    for coeff, paulis in ising_terms:
        serial.append({
            'coefficient': float(coeff),
            'paulis': paulis
        })

    with open(path, 'w', encoding='utf-8') as f:
        json.dump(serial, f, indent=2, ensure_ascii=False)

    print(f"Hamiltonian serialized to {path} (terms: {len(serial)})")


def build_interaction_graph(num_variables, qubo_indices_i, qubo_indices_j, qubo_weights_Qij):
    """
    Шаг 2: Строит вспомогательный граф взаимодействий. 
    Узлы - переменные xi,j. 
    Ребра взвешены коэффициентами взаимодействия Qij. 
    """
    print("Шаг 2: Построение графа взаимодействий...")
    G = nx.Graph()
    G.add_nodes_from(range(num_variables)) # Узлы = переменные QUBO xi,j

    # Добавляем ребра с весами = силе взаимодействия Qij
    for i, j, weight in zip(qubo_indices_i, qubo_indices_j, qubo_weights_Qij):
         if weight != 0: # Добавляем ребро только если есть взаимодействие
             # Вес ребра = коэффициент взаимодействия Qij
             # SpectralClustering использует affinity (схожесть). Большой Qij = сильная связь = высокая схожесть.
             G.add_edge(i, j, weight=abs(weight)) # Используем модуль для схожести

    num_edges = G.number_of_edges()
    print(f"Граф построен: {G.number_of_nodes()} узлов, {num_edges} ребер.")
    if num_edges == 0 and G.number_of_nodes() > 1:
        warnings.warn("Граф не содержит ребер! Возможно, density слишком мала или матрица Q диагональна.")
    return G

def decompose_graph_recursive(graph, max_cluster_size, initial_call=True):
    """
    Шаг 3: Кластеризация (Partitioning) с рекурсивным разбиением. 
    Использует Spectral Clustering для разбиения графа на подмножества Qsub
    размером не более max_cluster_size. 
    Минимизирует связи между кластерами, максимизирует внутри. [cite: 3959]
    """
    num_nodes = graph.number_of_nodes()
    if initial_call:
        print(f"Шаг 3: Запуск кластеризации для {num_nodes} узлов с ограничением {max_cluster_size}...")

    # Базовый случай рекурсии: граф уже достаточно мал
    if num_nodes <= max_cluster_size:
        if initial_call:
            print("Граф достаточно мал, декомпозиция не требуется.")
        # Возвращаем один кластер со всеми узлами этого (под)графа
        # Узлы могут иметь "глобальные" индексы, если это подграф
        return [list(graph.nodes())]

    # Оценка начального количества кластеров для этого (под)графа
    n_clusters_estimate = max(2, int(np.ceil(num_nodes / max_cluster_size))) # Минимум 2 кластера
    if initial_call:
        print(f"Начальная оценка количества кластеров: {n_clusters_estimate}")

    # Получаем матрицу смежности (affinity matrix) из графа NetworkX
    # Используем вес ребра как меру схожести (affinity)
    # NetworkX возвращает разреженную матрицу
    try:
        # Используем to_scipy_sparse_array для современных версий networkx
         adjacency_matrix = nx.to_scipy_sparse_array(graph, weight='weight', format='csr', dtype=np.float64)
         # scikit-learn требует CSR/CSC с индексами int32; приведение на месте
         try:
             if hasattr(adjacency_matrix, 'indices') and adjacency_matrix.indices.dtype != np.int32:
                 adjacency_matrix.indices = adjacency_matrix.indices.astype(np.int32)
             if hasattr(adjacency_matrix, 'indptr') and adjacency_matrix.indptr.dtype != np.int32:
                 adjacency_matrix.indptr = adjacency_matrix.indptr.astype(np.int32)
         except Exception:
             # Если не удалось привести — оставляем исходную форму и позволяем дальше обработать ошибку
             pass

         if adjacency_matrix.shape[0] != num_nodes or adjacency_matrix.shape[1] != num_nodes:
              raise ValueError("Размер матрицы смежности не совпадает с числом узлов.")
         if adjacency_matrix.nnz == 0 and num_nodes > 1:
             warnings.warn("Матрица смежности пуста (нет ребер в подграфе). Разбиение может быть произвольным.")
             # В этом случае SpectralClustering может выдать ошибку или случайный результат.
             # Можно просто разделить узлы поровну или вернуть как есть.
             # Простой вариант: разделить пополам
             nodes_list = list(graph.nodes())
             mid_point = num_nodes // 2
             return [nodes_list[:mid_point], nodes_list[mid_point:]]

    except Exception as e:
        print(f"Ошибка при создании матрицы смежности: {e}")
        # Возвращаем все узлы как один кластер в случае ошибки
        return [list(graph.nodes())]


    # Применяем Spectral Clustering
    sc = SpectralClustering(n_clusters=n_clusters_estimate,
                            affinity='precomputed', # Используем нашу взвешенную матрицу смежности
                            assign_labels='discretize', # Часто лучше для графов
                            random_state=42, # Для воспроизводимости
                            n_init=10) # Количество запусков с разными центроидами

    try:
        # Игнорируем предупреждения о возможно несвязанном графе
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            labels = sc.fit_predict(adjacency_matrix)
    except Exception as e:
        print(f"Ошибка Spectral Clustering: {e}. Возвращаем неразделенный кластер.")
        # Возвращаем все узлы как один кластер
        return [list(graph.nodes())]

    # Формируем список кластеров на основе меток
    clusters = [[] for _ in range(n_clusters_estimate)]
    node_list = list(graph.nodes()) # Получаем список узлов (с их оригинальными индексами)
    for i, label in enumerate(labels):
        node_original_index = node_list[i]
        clusters[label].append(node_original_index) # Добавляем оригинальный индекс узла

    # Рекурсивная проверка и дальнейшее разбиение слишком больших кластеров
    final_clusters = []
    large_clusters_found_in_step = False
    for i, cluster in enumerate(clusters):
        if len(cluster) > max_cluster_size:
            large_clusters_found_in_step = True
            print(f"  -> Кластер {i} слишком большой ({len(cluster)} узлов), рекурсивное разбиение...")
            # Создаем подграф ТОЛЬКО из узлов этого большого кластера
            subgraph = graph.subgraph(cluster)
            # Рекурсивно вызываем декомпозицию для подграфа
            sub_clusters = decompose_graph_recursive(subgraph, max_cluster_size, initial_call=False)
            final_clusters.extend(sub_clusters) # Добавляем полученные подкластеры
        elif len(cluster) > 0: # Добавляем только непустые кластеры
            final_clusters.append(cluster)

    if initial_call and not large_clusters_found_in_step:
        print(f"Декомпозиция завершена. Получено {len(final_clusters)} кластеров.")
        cluster_sizes = [len(c) for c in final_clusters]
        print(f"Размеры кластеров: {cluster_sizes}")
        if any(s > max_cluster_size for s in cluster_sizes):
             print("ОШИБКА: Не удалось разбить все кластеры до нужного размера!")

    return final_clusters

# --- Основной процесс ---
if __name__ == "__main__":
    # Обрабатываем все графы из CSV (ожидается ~70 строк)
    parser = argparse.ArgumentParser(description="Подготовка QUBO и кластеризация по данным дорожных графов")
    parser.add_argument(
        'csv_name',
        nargs='?',
        default='data.csv',
        help='Имя CSV-файла в папке скрипта или абсолютный путь (по умолчанию data.csv)'
    )
    args = parser.parse_args()

    # Разрешаем как абсолютный путь, так и относительное имя внутри папки скрипта
    if os.path.isabs(args.csv_name):
        data_csv_path = args.csv_name
    else:
        data_csv_path = os.path.join(os.path.dirname(__file__), args.csv_name)

    try:
        graphs = parse_data_csv(data_csv_path)
    except Exception as e:
        print(f"Не удалось прочитать CSV '{data_csv_path}': {e}")
        graphs = []

    # Подготовим общий CSV для экспорта маршрутов всех графов
    all_routes_csv = os.path.join(os.path.dirname(__file__), 'all_graphs_driver_routes.csv')
    with open(all_routes_csv, 'w', encoding='utf-8', newline='') as outf:
        writer = csv.writer(outf)
        writer.writerow(['graph_index', 'driver_index', 'route_nodes', 'route_length'])

        # Проходим по всем графам
        for g in graphs:
            gidx = g['graph_index']
            adjacency_matrix = g['adjacency_matrix']
            routes = g['routes']
            print(f"Обработка графа {gidx}: {len(routes)} маршрутов, {len(adjacency_matrix)} вершин...")

            try:
                Q_matrix, i_indices, j_indices, Qij_values, route_nodes, route_lengths = generate_qubo_from_data(adjacency_matrix, routes, lambda_congestion=1.0)
            except Exception as e:
                print(f"  Ошибка генерации QUBO для графа {gidx}: {e}. Пропускаем.")
                continue

            # Сохраняем подробности маршрутов для этого графа
            outdir = os.path.join(os.path.dirname(__file__), f'graph_{gidx}')
            os.makedirs(outdir, exist_ok=True)
            # routes_detail_path = os.path.join(outdir, 'routes_detail.json')
            # routes_detail = {
            #     'graph_index': gidx,
            #     'num_vertices': len(adjacency_matrix),
            #     'num_routes': len(routes),
            #     'routes': []
            # }
            # for i, (rnodes, rlen) in enumerate(zip(route_nodes, route_lengths)):
            #     routes_detail['routes'].append({'driver_index': i, 'route_nodes': rnodes, 'route_length': rlen})
            #     # Добавляем строку в объединённый CSV
            #     writer.writerow([gidx, i, json.dumps(rnodes, ensure_ascii=False), rlen])

            # with open(routes_detail_path, 'w', encoding='utf-8') as f:
            #     json.dump(routes_detail, f, indent=2, ensure_ascii=False)

            # --- Построение полного QUBO и разбиение на кластеры для этого графа ---
            try:
                # Q_matrix is LIL sparse from generate_qubo_from_data
                Q_coo = Q_matrix.tocoo()
                entries = [[int(i), int(j), float(v)] for i, j, v in zip(Q_coo.row.tolist(), Q_coo.col.tolist(), Q_coo.data.tolist())]
                full_qubo = {'n': Q_matrix.shape[0], 'entries': entries}
                full_qubo_path = os.path.join(outdir, 'full_qubo.json')
                with open(full_qubo_path, 'w', encoding='utf-8') as fq:
                    json.dump(full_qubo, fq, ensure_ascii=False, indent=2)

                # Строим граф взаимодействий и декомпозицию
                interaction_graph = build_interaction_graph(len(routes), i_indices, j_indices, Qij_values)
                clusters = decompose_graph_recursive(interaction_graph, MAX_SUBPROBLEM_SIZE)
                clusters_path = os.path.join(outdir, 'clusters.json')
                with open(clusters_path, 'w', encoding='utf-8') as cf:
                    json.dump(clusters, cf, ensure_ascii=False, indent=2)

                # Сохраняем локальные QUBO для каждого кластера (с локальными индексами и глобальными индексами)
                for k, cluster in enumerate(clusters):
                    idx_map = {gidx: local for local, gidx in enumerate(cluster)}
                    rows = []
                    cols = []
                    vals = []
                    for i, j, v in zip(Q_coo.row.tolist(), Q_coo.col.tolist(), Q_coo.data.tolist()):
                        if i in idx_map and j in idx_map:
                            rows.append(idx_map[i])
                            cols.append(idx_map[j])
                            vals.append(float(v))
                    entries_local = [[int(i), int(j), float(v)] for i, j, v in zip(rows, cols, vals)]
                    sub = {'n': len(cluster), 'entries': entries_local, 'global_indices': cluster}
                    qsub_path = os.path.join(outdir, f'qsub_{k}_qubo.json')
                    with open(qsub_path, 'w', encoding='utf-8') as qf:
                        json.dump(sub, qf, ensure_ascii=False, indent=2)

                print(f"[Graph {gidx}] Wrote full_qubo.json, clusters.json and {len(clusters)} qsub_*_qubo.json into {outdir}")
            except Exception as e:
                print(f"[Graph {gidx}] Error while saving QUBO/clusters: {e}")

            # После подготовки маршрутов здесь обычно идут шаги: построение interaction_graph, декомпозиция, локальные решения...
            # Этот скрипт фокусируется на корректной обработке ВСЕХ графов и экспорте маршрутов для каждого водителя.
            # Дальнейший запуск block-coordinate solver и сборка решений рекомендуется вызывать отдельно для каждого graph_{gidx}.

    print(f"Готово. Экспорт всех маршрутов в {all_routes_csv} и per-graph routes_detail.json в папках graph_*.\n")
    # --- Дальнейшие шаги (классический контроллер и QAOA) ---
    print("\n--- Следующие шаги (реализуются в гибридном цикле) ---")
    print("1. Для каждого кластера:")
    print("   а. Извлечь подматрицу QUBO Q_sub из Q_matrix, используя индексы кластера.")
    print("   б. Преобразовать Q_sub в гамильтониан Изинга H_sub (вычислить J_kl, h_k).")
    print("   в. Передать H_sub в Q# схему QAOA (TrafficQaoaCircuit.qs).")
    print("   г. Запустить гибридный цикл QAOA (классический оптимизатор + Q# схема)")
    print("      для поиска параметров gamma*, beta* и решения подзадачи x_sub.")
    print("2. Использовать x_sub для обновления/построения глобального решения x.")
    print("3. Повторять итеративно, возможно, корректируя разбиение.")