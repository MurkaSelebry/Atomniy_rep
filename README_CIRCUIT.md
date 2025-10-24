# Проект: Atomic_dagestanskie_uchenie_269 — гибридный pipeline QUBO → QAOA

Кратко: это репозиторий с реализацией гибридного пайплайна для решения задач маршрутизации/распределения
при помощи QUBO‑формулировки и локальных QAOA‑эмуляций (Qiskit). Проект разбивает большую задачу на кластеры и
фрагменты, решает локальные QUBO и собирает глобальное решение.

## Что нужно установить
# Atomic_dagestanskie_uchenie_269 — README

Документ кратко описывает минимально необходимую структуру репозитория, назначение файлов, порядок запуска и
полный протокол решения задачи (включая подробное объяснение декомпозиции). README ориентирован на разработчика,
которому нужно воспроизвести pipeline от `data.csv` до читабельного плана маршрутов.

---

## 1. Необходимые файлы (только то, что нужно хранить в репозитории)
Папка с рабочими файлами: `QSheme/`

- `pre_procesing.py` — подготовка: чтение `data.csv`, построение графа, вычисление кратчайших путей,
  формирование QUBO и построение графа взаимодействий; сохраняет `clusters.json` и per-cluster QUBO (`qsub_{k}_qubo.json`).
- `block_coordinate_solver.py` — блочный координатный решатель: внутри каждого кластера разбивает переменные
  на перекрывающиеся фрагменты и решает локальные QUBO (локальный QAOA через `post_processing_qiskit.py`) в итеративном цикле.
- `post_processing_qiskit.py` — QAOA runner для локальных QUBO: строит circuit, эмулирует statevector, считает expectation.
- `compute_qubo_cost.py` — утилита: вычисляет x^T Q x для решения и пишет summary (энергия, число единиц и т.п.).
- `assemble_global_solution.py` — собирает `global_solution.json` из `clusters.json` и per-cluster файлов `cluster_{k}_solution.json`.
- `humanize_solution.py` — преобразует `global_solution.json` в читабельный план: CSV (`..._human_plan.csv`) и JSON
  (`..._assigned_routes.json`); поддерживает пересчёт `route_nodes` из `graph_matrix`.
- `check_routes.py` — небольшая утилита для проверки соответствия записанных `route_nodes` и реальных кратчайших путей.
- `requirements.txt` — список зависимостей (numpy, scipy, networkx, scikit-learn, qiskit, ...).



---

## 2. Краткое назначение каждого скрипта 
- `pre_procesing.py` — data → QUBO + clusters.
- `block_coordinate_solver.py` — per-cluster block‑coordinate solver (фрагментация + локальные QAOA).
- `post_processing_qiskit.py` — симуляция QAOA (statevector) и оценка ожиданий.
- `compute_qubo_cost.py` — считает энергию QUBO для заданного решения.
- `assemble_global_solution.py` — собирает финальный глобальный бинарный вектор.
- `humanize_solution.py` — преобразует бинарный вектор в понятные инструкции/CSV.
- `check_routes.py` — тест коррекции путей.

---

## 3. Порядок запуска (рекомендуемый) и пример команд (PowerShell)

1) Установка зависимостей (один раз):

```powershell
python -m pip install -r QSheme/requirements.txt
# или вручную:
python -m pip install numpy scipy networkx scikit-learn qiskit qiskit-aer
```

2) Предобработка — построение QUBO и кластеров:

```powershell
python QSheme/pre_procesing.py --data QSheme/data.csv --max-cluster-size 300
```

Что появится:
- `QSheme/clusters.json` — список кластеров (каждый элемент — массив глобальных индексов переменных).
# Atomic_dagestanskie_uchenie_269 — гибридный pipeline QUBO → QAOA

Актуальная документация проекта (октябрь 2025). README обновлён в соответствии с последними изменениями кода: поддержкой пакетной обработки директорий `graph_*`, быстрым greedy-партиционированием, конфигурируемым лимитом симуляции `--max-qubits-simulate` и упрощённым форматом итоговых CSV (только `graph_index, driver_index, route_nodes`).

Коротко: проект реализует pipeline от `data.csv` к читаемому плану маршрутов через формирование QUBO, рекурсивную кластеризацию, блочный координатный решатель с локальными QAOA/эвристическими шагами и последующей агрегацией.

Содержимое README:
- Краткий обзор и цели
- Нужные зависимости и установка
- Описание файлов
- Подробное руководство по запуску (PowerShell)
- Параметры и рекомендации по ускорению
- Отладка и частые ошибки

---

## Что это решает
Задача: минимизация суммарных затрат/длины маршрутов при учёте конфликта между маршрутами. Решается путём QUBO‑формулировки (каждому возможному маршруту соответствует бинарная переменная), с штрафами за пересечения маршрутов.

Подход: разложение задачи на кластеры и фрагменты, итеративная блочная оптимизация (block‑coordinate descent). Для локальных фрагментов применяем QAOA (симуляция через Qiskit) когда это возможно; для больших фрагментов используем быстрые классические эвристики.

---

## Требования (рекомендуемый минимум)
- Python 3.10+ (проверяйте на вашей системе)
- pip пакеты (см. `QSheme/requirements.txt`) включая:
  - numpy, scipy, networkx, scikit-learn
  - qiskit, qiskit-aer (только если вы хотите запускать QAOA‑симуляции локально)

Установка зависимостей:
```powershell
python -m pip install -r QSheme/requirements.txt
# Если не используете QAOA‑симуляции, qiskit можно не ставить; но тогда алгоритм станет полностью классическим.
```

---

## Структура репозитория (важные файлы)
Ветка и рабочая папка: `QSheme/` содержит основные скрипты.

- `QSheme/pre_procesing.py` — чтение `data.csv`, построение графа, вычисление кратчайших путей, генерация `routes_detail.json`, `full_qubo.json`, `clusters.json` и per‑cluster QUBO (`qsub_*_qubo.json`).
- `QSheme/generate_graph_qubo_and_clusters.py` — helper для генерации артефактов одного графа.
- `QSheme/block_coordinate_solver.py` — блочный координатный решатель; поддерживает пакетный режим `--graphs-root` и флаг `--max-qubits-simulate`.
- `QSheme/post_processing_qiskit.py` — QAOA runner (симуляция). Если вы не хотите симулировать QAOA, можно игнорировать или заменить этот модуль.
- `QSheme/assemble_global_solution.py` — собирает `global_solution.json` из `clusters.json` и `cluster_*_solution.json`.
- `QSheme/humanize_solution.py` — переводит `global_solution.json` в CSV и JSON. В пакетном режиме создаёт `graph_{i}_routes.csv` и объединённый `all_graphs_routes.csv` (формат: `graph_index,driver_index,route_nodes`).
- `QSheme/compute_qubo_cost.py` — считает энергетику QUBO для данного решения.
- `QSheme/check_routes.py` — проверяет корректность маршрутов.
- `QSheme/run_all_graphs.ps1` — PowerShell wrapper (если есть) для пакетного запуска (может понадобиться адаптация под ваши параметры).

---

## Быстрая инструкция по запуску (PowerShell)
Репозиторий предполагает запуск из корня проекта. Команды ниже — примеры; подберите параметры под вашу машину.

1) Предобработка: сгенерировать QUBO и кластеризацию для всех графов (если у вас `data.csv` с множеством графов):
```powershell
python .\QSheme\pre_procesing.py --data .\QSheme\data.csv --max-cluster-size 300 --out-prefix .\QSheme\graph_
```
После этого в папке `QSheme` появятся поддиректории `graph_0`, `graph_1`, ... с `full_qubo.json`, `clusters.json`, `qsub_*_qubo.json`, `routes_detail.json`.

2) Блочный решатель (batch по всем graph_*):
```powershell
python .\QSheme\block_coordinate_solver.py --graphs-root .\QSheme --fragment-size 20 --overlap 2 --p 1 --max-iter 1 --max-qubits-simulate 18
```
Пояснения:
- `--graphs-root` — корень, где лежат папки `graph_*`.
- `--fragment-size` — максимальный размер фрагмента для локального решения (уменьшите до <=18 для statevector‑симуляции на обычном ПК).
- `--max-qubits-simulate` — лимит кубитов для statevector; если фрагмент превышает это число, применяется быстрый классический fallback (`classical_local_solver`).

3) Сборка глобального решения (если cluster решения записаны в каждой graph_*):
```powershell
python .\QSheme\assemble_global_solution.py --graphs-root .\QSheme
```
Это создаст/обновит `graph_i/global_solution.json` в каждой папке.

4) Humanize: собрать per‑graph CSV и одну объединённую CSV с тремя колонками:
```powershell
python .\QSheme\humanize_solution.py --graphs-root .\QSheme --data .\QSheme\data.csv --recompute-paths --combined-out .\QSheme\all_graphs_routes.csv
```
Итог: в каждой `graph_i` появится `graph_i_routes.csv` с колонками `graph_index,driver_index,route_nodes`, а также объединённый CSV `all_graphs_routes.csv`.

5) Посчитать энергию (опционально):
```powershell
python .\QSheme\compute_qubo_cost.py --graphs-root .\QSheme
```
(скрипт умеет пакетно проходить по `graph_*` и записывать summary per-graph).

---

## Настройка параметров и рекомендации по производительности
- fragment_size: уменьшение до 12–18 даёт стабильную быструю симуляцию на typical laptop; 20–24 может быть уже медленно при statevector‑симуляции.
- overlap: 0–4. Небольшое перекрытие улучшает согласованность, но увеличивает нагрузку.
- p (QAOA depth): дефолт 1. Увеличение p резко повышает стоимость симуляции.
- max_qubits_simulate: определяйте по объёму RAM; по умолчанию 20. Если у вас много оперативной памяти (>=64 GB), можно повысить, но учтите экспоненциальный рост времени.

Рекомендации:
- Если нужна скорость и вы не обязаны симулировать QAOA — используйте более мощный классический fallback: заменить `classical_local_solver` на simulated annealing / tabu (можно реализовать опционально).
- Если хотите ближе к «реальным квантовым результатам» и имеете доступ к Tensor‑network симулятору, можно модифицировать `post_processing_qiskit.py` чтобы использовать AerSimulator(method='matrix_product_state').

---

## Что изменено в коде недавно (важное)
- пакетный режим обработки `--graphs-root` во многих скриптах (`block_coordinate_solver.py`, `assemble_global_solution.py`, `humanize_solution.py`, `compute_qubo_cost.py`);
- fast greedy partitioner в `block_coordinate_solver.py` для больших/развязанных графов (замена медленной spectral clustering в большинстве случаев);
- опция `--max-qubits-simulate` и fallback `classical_local_solver` (быстрый жадный локальный улучшатель) — чтобы пайплайн не падал на фрагментах, которые нельзя симулировать;
- уменьшен grid search в QAOA fast mode (grid_n 5 → 3) для ускорения симуляции;
- `humanize_solution.py` теперь в пакетном режиме формирует per‑graph CSV и объединённый CSV с форматом: `graph_index,driver_index,route_nodes`.

---

## Отладка и типичные ошибки
- Ошибка "Number of qubits too large to simulate": уменьшите `--fragment-size` или `--max-qubits-simulate`, либо позвольте использовать классический fallback.
- Предупреждение sklearn "Graph is not fully connected": было причиной медленной spectral embedding — в коде реализация переключается на greedy partitioner для больших/развязанных графов.
- Проблемы с импортом Qiskit/Aer: если вы не ставили qiskit, не используйте QAOA‑симуляции или установите пакеты.

---

## Разработка и тестирование
- для локальной разработки используйте виртуальное окружение venv/conda;
- запускайте быстрые smoke‑тесты на одном графе: `--graphs-root .\QSheme\graph_0 --max-iter 1`;
- добавьте тесты (unit/integration) если планируете масштабировать — рекомендую покрыть `pre_procesing.py` и `humanize_solution.py`.

---

## Примеры команд (сводка)
```powershell
# Предобработка (один граф или все графы из data.csv)
python .\QSheme\pre_procesing.py --data .\QSheme\data.csv --max-cluster-size 300

# Batch block solver (use fallback for large fragments)
python .\QSheme\block_coordinate_solver.py --graphs-root .\QSheme --fragment-size 20 --overlap 2 --p 1 --max-iter 1 --max-qubits-simulate 18

# Сборка глобального решения
python .\QSheme\assemble_global_solution.py --graphs-root .\QSheme

# Humanize и объединённый CSV (graph_index,driver_index,route_nodes)
python .\QSheme\humanize_solution.py --graphs-root .\QSheme --data .\QSheme\data.csv --recompute-paths --combined-out .\QSheme\all_graphs_routes.csv

# Посчитать стоимости
python .\QSheme\compute_qubo_cost.py --graphs-root .\QSheme
```

---

Если хотите, могу в следующем шаге:
- добавить опциональный simulated annealing вместо текущего жадного fallback (увеличит качество при небольшой ценe во времени);
- реализовать MPS‑режим в `post_processing_qiskit.py` и переключатель `--use-mps`;
- запустить автоматический end‑to‑end тест для `graph_0` и приложить результаты (`global_solution.json`, `graph_0_routes.csv`, время выполнения).

Отпишите, какой из этих шагов делаем дальше — я выполню и прогоню тесты.

---

### 👤 Автор
Разработано и поддерживается командой разработки в рамках проекта.
