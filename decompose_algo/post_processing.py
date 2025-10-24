"""
БЫСТРАЯ версия post_processing.py с пониженной точностью
Оптимизирована для максимальной скорости на ~300 спинах
"""

import numpy as np
import json
import os
import argparse
from typing import List, Dict, Tuple
import logging
import csv
import time

# Импорт библиотеки dimod для QUBO
import dimod
from dimod import BinaryQuadraticModel, SimulatedAnnealingSampler

# Опциональный импорт для ускорения
try:
    import neal
    _HAS_NEAL = True
except ImportError:
    _HAS_NEAL = False

# Опциональный greedy solver
try:
    from greedy import SteepestDescentSampler
    _HAS_GREEDY = True
except ImportError:
    _HAS_GREEDY = False

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class FastQUBOSolver:
    """
    БЫСТРЫЙ решатель QUBO с пониженной точностью
    Оптимизирован для скорости над качеством
    """

    def __init__(self, speed_mode='fast'):
        """
        Args:
            speed_mode: 'ultrafast', 'fast', 'balanced'
        """
        self.speed_mode = speed_mode
        self.params = self._get_speed_params()
        self.sampler = self._initialize_sampler()

    def _get_speed_params(self) -> Dict:
        """Параметры для разных режимов скорости"""
        params = {
            'ultrafast': {
                'num_reads': 5,      # минимум запусков
                'num_sweeps': 50,    # минимум итераций
                'beta_range': [0.5, 5.0],  # узкий диапазон температур
                'optimize_2opt': False,     # без доп. оптимизации
                'sample_fraction': 0.5      # обрабатываем только 50% подзадач
            },
            'fast': {
                'num_reads': 10,
                'num_sweeps': 100,
                'beta_range': [0.3, 7.0],
                'optimize_2opt': False,
                'sample_fraction': 0.8
            },
            'balanced': {
                'num_reads': 30,
                'num_sweeps': 300,
                'beta_range': [0.1, 10.0],
                'optimize_2opt': True,
                'sample_fraction': 1.0
            }
        }
        return params.get(self.speed_mode, params['fast'])

    def _initialize_sampler(self):
        """Выбор самого быстрого доступного решателя"""
        if _HAS_GREEDY and self.speed_mode == 'ultrafast':
            logger.info("Режим: ULTRAFAST - SteepestDescentSampler")
            return SteepestDescentSampler()
        elif _HAS_NEAL:
            logger.info(f"Режим: {self.speed_mode.upper()} - neal.SimulatedAnnealingSampler")
            return neal.SimulatedAnnealingSampler()
        else:
            logger.info(f"Режим: {self.speed_mode.upper()} - dimod.SimulatedAnnealingSampler")
            return SimulatedAnnealingSampler()

    def load_graph_data(self, graph_folder: str) -> Tuple[Dict, List, Dict]:
        """Быстрая загрузка без валидации"""
        full_qubo = json.load(open(os.path.join(graph_folder, 'full_qubo.json')))
        clusters = json.load(open(os.path.join(graph_folder, 'clusters.json')))
        routes_detail = json.load(open(os.path.join(graph_folder, 'routes_detail.json')))
        return full_qubo, clusters, routes_detail

    def qubo_entries_to_dict(self, entries: List) -> Dict:
        """Быстрое преобразование без проверок"""
        Q = {}
        for i, j, val in entries:
            if i == j:
                Q[(i, i)] = val
            else:
                key = (min(i, j), max(i, j))
                Q[key] = Q.get(key, 0.0) + val
        return Q

    def solve_qubo_fast(self, Q: Dict) -> Tuple[Dict, float]:
        """
        Быстрое решение QUBO с минимальными параметрами
        """
        if not Q:
            return {}, 0.0

        bqm = BinaryQuadraticModel.from_qubo(Q)

        # Используем минимальные параметры
        num_reads = self.params['num_reads']
        num_sweeps = self.params['num_sweeps']

        try:
            if _HAS_GREEDY and isinstance(self.sampler, SteepestDescentSampler):
                # Greedy решатель - самый быстрый
                sampleset = self.sampler.sample(bqm, num_reads=max(1, num_reads // 5))
            elif _HAS_NEAL and isinstance(self.sampler, neal.SimulatedAnnealingSampler):
                # Neal с оптимизированными параметрами
                sampleset = self.sampler.sample(
                    bqm,
                    num_reads=num_reads,
                    num_sweeps=num_sweeps,
                    beta_range=self.params['beta_range']
                )
            else:
                # Стандартный dimod SA
                sampleset = self.sampler.sample(bqm, num_reads=num_reads, num_sweeps=num_sweeps)
        except Exception as e:
            logger.warning(f"Ошибка решателя: {e}")
            return {}, float('inf')

        return dict(sampleset.first.sample), sampleset.first.energy

    def solve_all_subproblems_fast(self, graph_folder: str, clusters: List) -> List[Dict]:
        """
        Быстрое решение с возможной выборкой подзадач
        """
        num_clusters = len(clusters)
        sample_fraction = self.params['sample_fraction']

        # Выбираем случайную выборку кластеров для ускорения
        if sample_fraction < 1.0:
            num_to_solve = max(1, int(num_clusters * sample_fraction))
            cluster_indices = np.random.choice(num_clusters, num_to_solve, replace=False)
            logger.info(f"Решаем {num_to_solve}/{num_clusters} кластеров (выборка {sample_fraction*100:.0f}%)")
        else:
            cluster_indices = range(num_clusters)
            logger.info(f"Решаем все {num_clusters} кластеров")

        all_solutions = []

        for k in cluster_indices:
            cluster = clusters[k]

            # Пропускаем слишком большие кластеры для ускорения
            if len(cluster) > 350:
                logger.warning(f"Кластер {k}: {len(cluster)} переменных - ПРОПУСК (слишком большой)")
                continue

            # Загрузка подзадачи
            qsub_path = os.path.join(graph_folder, f'qsub_{k}_qubo.json')
            if not os.path.exists(qsub_path):
                continue

            qsub_data = json.load(open(qsub_path))
            Q = self.qubo_entries_to_dict(qsub_data['entries'])

            # Быстрое решение
            solution, energy = self.solve_qubo_fast(Q)

            all_solutions.append({
                'cluster_idx': k,
                'global_indices': qsub_data.get('global_indices', cluster),
                'local_solution': solution,
                'energy': energy
            })

        return all_solutions

    def reconstruct_routes_fast(self, cluster_solutions: List[Dict], routes_detail: Dict) -> List[Dict]:
        """Быстрая реконструкция без дополнительной оптимизации"""
        global_solution = {}

        for sol in cluster_solutions:
            global_indices = sol['global_indices']
            local_sol = sol['local_solution']

            for local_idx, value in local_sol.items():
                if local_idx < len(global_indices):
                    global_solution[global_indices[local_idx]] = value

        # Берем все маршруты (быстрый путь)
        routes = []
        for route_info in routes_detail.get('routes', []):
            routes.append({
                'driver_index': route_info['driver_index'],
                'route_nodes': route_info['route_nodes']
            })

        # Если нужна фильтрация по активности (опционально)
        if len(routes) > 50:  # фильтруем только если много маршрутов
            active_routes = []
            for route_info in routes_detail.get('routes', []):
                if global_solution.get(route_info['driver_index'], 0) == 1:
                    active_routes.append({
                        'driver_index': route_info['driver_index'],
                        'route_nodes': route_info['route_nodes']
                    })
            if active_routes:
                routes = active_routes

        return routes

    def save_results(self, routes: List[Dict], output_file: str, graph_index: int = 0):
        """Быстрое сохранение"""
        os.makedirs(os.path.dirname(output_file) if os.path.dirname(output_file) else '.', exist_ok=True)

        with open(output_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['graph_index', 'driver_index', 'route_nodes'])
            for route in routes:
                writer.writerow([graph_index, route['driver_index'], str(route['route_nodes'])])


def main():
    parser = argparse.ArgumentParser(description='БЫСТРЫЙ Post-processing с пониженной точностью')
    parser.add_argument('--graph-folder', type=str, default='graph_0')
    parser.add_argument('--output', type=str, default='result.csv')
    parser.add_argument(
        '--speed',
        type=str,
        default='fast',
        choices=['ultrafast', 'fast', 'balanced'],
        help='Режим скорости: ultrafast (секунды), fast (минуты), balanced (качество)'
    )

    args = parser.parse_args()

    logger.info("=" * 80)
    logger.info(f"БЫСТРЫЙ QUBO Solver - Режим: {args.speed.upper()}")
    logger.info("=" * 80)

    # Инициализация
    solver = FastQUBOSolver(speed_mode=args.speed)

    # Параметры режима
    logger.info(f"Параметры:")
    for key, val in solver.params.items():
        logger.info(f"  {key}: {val}")

    start_total = time.time()

    # Загрузка данных
    try:
        full_qubo, clusters, routes_detail = solver.load_graph_data(args.graph_folder)
        graph_index = routes_detail.get('graph_index', 0)
    except Exception as e:
        logger.error(f"Ошибка загрузки: {e}")
        return

    # Решение подзадач
    logger.info("\n" + "=" * 80)
    logger.info("Решение QUBO")
    logger.info("=" * 80)

    cluster_solutions = solver.solve_all_subproblems_fast(args.graph_folder, clusters)

    # Реконструкция
    logger.info("\n" + "=" * 80)
    logger.info("Реконструкция маршрутов")
    logger.info("=" * 80)

    routes = solver.reconstruct_routes_fast(cluster_solutions, routes_detail)
    logger.info(f"Найдено маршрутов: {len(routes)}")

    # Сохранение
    solver.save_results(routes, args.output, graph_index)

    total_time = time.time() - start_total

    logger.info("\n" + "=" * 80)
    logger.info(f"ГОТОВО! Общее время: {total_time:.2f} сек")
    logger.info("=" * 80)


if __name__ == '__main__':
    main()
