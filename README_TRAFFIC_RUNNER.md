# VRT-PW L2 Quantum Traffic Optimizer

Python обёртка для квантового оптимизатора маршрутов VRT-PW L2 (Variational Route Traffic Optimizer) с поддержкой Q# и генерацией OpenQASM 3.0.

## Описание

Система реализует квантовый алгоритм VRT-PW L2 для оптимизации транспортных маршрутов водителей на основе графов дорожной сети. Использует вариационный квантовый алгоритм (QAOA с 2 слоями) для минимизации общей стоимости маршрутов с учётом перегрузки рёбер. Поддерживает как квантовые вычисления через Q# и Qiskit, так и классическую симуляцию с edge-based congestion penalty.

## Требования

- Python 3.6+
- Стандартные библиотеки: `csv`, `ast`, `json`, `math`, `subprocess`, `tempfile`, `time`, `datetime`, `pathlib`, `typing`
- Научные библиотеки: `numpy`, `pandas`, `networkx`, `tqdm`
- Квантовые библиотеки (опционально):
  - Q# runtime (`qsharp`)
  - Qiskit (`qiskit`)

## Установка

Базовые зависимости
pip install numpy pandas networkx tqdm

Q# runtime (опционально)
dotnet add package Microsoft.Quantum.Sdk

Qiskit (опционально)
pip install qiskit

## Использование

### 1. Базовая оптимизация маршрутов

python quantum_traffic_runner.py --input data.csv --output results.csv --metrics metrics.csv --k 3

### 2. Генерация OpenQASM 3.0 схем

python quantum_traffic_runner.py --input data.csv --output results.csv --metrics metrics.csv --k 3 --generate-qasm --qasm-dir ./qasm_output

### 3. Режим генерации только OpenQASM

python quantum_traffic_runner.py --input data.csv --qasm-only --qasm-dir ./qasm_output --k 3

### 4. Использование Qiskit вместо Q#

python quantum_traffic_runner.py --input data.csv --output results.csv --metrics metrics.csv --use-qiskit --k 3 --generate-qasm


## Аргументы командной строки

- **--input** - путь к входному CSV-файлу с графами и маршрутами (обязательный)
- **--output** - путь к выходному CSV-файлу с оптимальными маршрутами (обязательный, кроме `--qasm-only`)
- **--metrics** - путь к CSV-файлу с метриками производительности (обязательный, кроме `--qasm-only`)
- **--k** - количество кандидатных маршрутов на водителя (по умолчанию 3)
- **--directed** - флаг направленного графа
- **--use-qiskit** - использовать реализацию Qiskit вместо Q#
- **--generate-qasm** - генерировать файлы OpenQASM 3.0
- **--qasm-dir** - директория для сохранения OpenQASM файлов (по умолчанию `./qasm_circuits`)
- **--qasm-only** - только генерация OpenQASM без запуска оптимизации

## Формат входных данных

CSV-файл с колонками:
- **graph_index** - индекс графа
- **graph_matrix** - матрица смежности (`inf` для отсутствующих рёбер)
- **routes_start_end** - список пар `[[start, end], ...]`

Пример:
graph_index,graph_matrix,routes_start_end
0,"[[0, 1.5, inf], [1.5, 0, 2.0], [inf, 2.0, 0]]","[, ]...


## Выходные данные

### Файл результатов (output CSV)
Колонки:
- **graph_index** - индекс графа
- **driver_index** - индекс водителя
- **route** - выбранный маршрут (список узлов)

### Файл метрик (metrics CSV)
Колонки:
- **graph_index** - индекс графа
- **driver_index** - индекс водителя
- **time_ms** - время обработки (миллисекунды)
- **path_nodes** - количество узлов в маршруте
- **algorithm** - используемый алгоритм (`VRT-PW-L2`)

### OpenQASM файлы (при --generate-qasm)
- `graph_{i}_circuit.qasm` - схема с фиксированными параметрами
- `graph_{i}_parameterized.qasm` - параметризованная схема для оптимизации
- `circuits_metadata.json` - метаданные всех схем
- `README.md` - инструкции по использованию схем

## Описание классов и функций

### Класс OpenQASM3Generator

Генератор квантовых схем в формате OpenQASM 3.0 для алгоритма VRT-PW L2.

#### `__init__(n_drivers, k_candidates, layers=2)`
Инициализирует генератор. Вычисляет количество кубитов: \(\text{n\_qubits} = \text{n\_drivers} \times \lceil \log_2(\text{k\_candidates}) \rceil\).

#### `set_cost_function(cost_diagonal)`
Устанавливает диагональную функцию стоимости для задачи оптимизации.

#### `generate_header()`
Генерирует заголовок OpenQASM 3.0 с метаданными: количество водителей, маршрутов, кубитов и слоёв QAOA.

#### `_generate_diagonal_phase(state, gamma_var)`
Генерирует фазовый гейт для конкретного базисного состояния. Использует X-гейты для подготовки контрольного состояния и multi-controlled RZ-вращение.

#### `generate_vrt_pw_l2_circuit(gamma_values=None, beta_values=None)`
Генерирует полную VRT-PW L2 схему в OpenQASM 3.0. Реализует:
1. Инициализацию суперпозиции (H-гейты)
2. L слоёв QAOA:
   - Cost Hamiltonian (RZ-вращения)
   - Entangling layer (CZ-гейты)
   - Mixer Hamiltonian (RX-вращения)
3. Измерение всех кубитов

По умолчанию \(\gamma = [\pi/4, \pi/6]\), \(\beta = [\pi/3, \pi/5]\).

#### `generate_postprocessing()`
Генерирует комментарии для классической постобработки результатов измерений.

#### `save_to_file(filename, gamma_values=None, beta_values=None)`
Сохраняет OpenQASM 3.0 схему в файл.

### Класс QSharpTrafficOptimizer

Обёртка для квантового оптимизатора с поддержкой Q# и классической симуляции.

#### `__init__(project_dir=None)`
Инициализирует Q# проект. Загружает Q# runtime если доступен, иначе переходит в режим симуляции.

#### `prepare_qsharp_input(graph, trips, k_candidates=3)`
Подготавливает входные данные для Q# алгоритма:
- Генерирует k кандидатных маршрутов для каждого водителя методом `nx.shortest_simple_paths`
- Преобразует граф в матрицу смежности
- Возвращает словарь с ключами: `adjacency_matrix`, `trips`, `candidates`, `n_drivers`, `k_candidates`

#### `write_qsharp_project(input_data, output_dir=None)`
Записывает файлы Q# проекта с входными данными. Генерирует `.csproj` и `Program.qs` с встроенной реализацией VRT-PW L2.

#### `run_qsharp_optimizer(input_data)`
Выполняет Q# оптимизатор. Использует прямое Q# выполнение если доступно, иначе вызывает классическую симуляцию.

#### `classical_simulation(input_data)`
Классическая жадная симуляция с edge-based congestion penalty. Для каждого водителя последовательно выбирает маршрут с минимальной стоимостью: базовая длина + штраф за перегруженные рёбра. Трекает загрузку рёбер в словаре `edge_load[(start, end)]`.

#### `generate_openqasm3(input_data, gamma_values=None, beta_values=None, output_file=None)`
Генерирует OpenQASM 3.0 схему для заданных входных данных. Создаёт `OpenQASM3Generator` и экспортирует схему в файл если указан `output_file`.

### Вспомогательные функции

#### `safe_literal_eval(s)`
Безопасно вычисляет строковое представление с поддержкой `inf`. Заменяет `inf` на `1e3000` перед вызовом `ast.literal_eval`.

#### `build_graph_from_matrix(matrix, directed=False, default_capacity=1000.0)`
Строит NetworkX граф из матрицы смежности. Добавляет атрибуты `t0` (время прохождения) и `capacity` к рёбрам.

#### `process_csv_with_qsharp(input_csv, output_csv, metrics_csv, k_candidates=3, directed=False, generate_qasm=False, qasm_dir="qasm_circuits")`
Основная функция обработки CSV через Q# VRT-PW L2. Для каждого графа:
1. Парсит данные и строит граф
2. Подготавливает входные данные для Q#
3. Генерирует OpenQASM 3.0 схемы если `generate_qasm=True`
4. Запускает оптимизацию (квантовую или классическую)
5. Сохраняет результаты и метрики

При генерации QASM создаёт `circuits_summary.json` с метаданными.

#### `generate_openqasm_from_csv(input_csv, output_dir, k_candidates=3, directed=False)`
Генерирует только OpenQASM 3.0 схемы из CSV без запуска оптимизации. Создаёт:
- Стандартные схемы с примерными параметрами
- Параметризованные схемы для вариационной оптимизации
- `circuits_metadata.json` с подробной информацией
- `README.md` с инструкциями по использованию

#### `process_quantum_optimization_with_qasm(input_csv, output_csv, metrics_csv, k_candidates=3, directed=False, qasm_dir="qasm_circuits")`
Обёртка для запуска Qiskit оптимизации с одновременной генерацией OpenQASM файлов.

#### `main()`
Главная функция парсинга аргументов командной строки и вызова соответствующих функций обработки.

## Алгоритм VRT-PW L2

VRT-PW L2 представляет собой вариант QAOA (Quantum Approximate Optimization Algorithm) с 2 слоями для оптимизации транспортных маршрутов:

### Квантовая схема

1. **Инициализация**: Все кубиты переводятся в равную суперпозицию \(|+\rangle\) гейтами Адамара
2. **Cost Layer** (для каждого слоя \(p\)):
   - Применяются фазовые вращения RZ с параметрами \(\gamma_p\)
   - Кодируют стоимость маршрутов в квантовых фазах
3. **Entangling Layer**: CZ-гейты между кубитами разных водителей для учёта взаимодействий
4. **Mixer Layer**: RX-вращения с параметрами \(\beta_p\) для перемешивания состояний
5. **Измерение**: Все кубиты измеряются для получения классической битовой строки

### Декодирование результата

Каждая группа из \(\lceil \log_2(k) \rceil\) битов представляет выбор маршрута одного водителя. Двоичное значение по модулю \(k\) даёт индекс выбранного маршрута.

### Классическая симуляция

При недоступности квантовых ресурсов используется жадный алгоритм:
- Водители последовательно выбирают маршруты
- Стоимость маршрута = длина + сумма текущей загрузки всех рёбер маршрута
- Выбирается маршрут с минимальной стоимостью
- Обновляется загрузка рёбер

## Формат OpenQASM 3.0

Генерируемые схемы соответствуют стандарту OpenQASM 3.0 и включают:
- Объявление версии: `OPENQASM 3.0;`
- Импорт стандартных гейтов: `include "stdgates.inc";`
- Параметры задачи как константы: `const int n_drivers`, `n_qubits`, `layers`
- Вариационные параметры: `float[64] gamma_0`, `beta_0`, ...
- Квантовые и классические регистры: `qubit[n] q`, `bit[n] c`
- Полная схема QAOA с комментариями
- Инструкции измерения: `c = measure q;`

Схемы совместимы с IBM Quantum, Qiskit и другими платформами, поддерживающими OpenQASM 3.0.

## Примеры использования

### Пример 1: Полный цикл оптимизации с QASM

python quantum_traffic_runner.py
--input traffic_data.csv
--output optimal_routes.csv
--metrics performance.csv
--k 5
--generate-qasm
--qasm-dir ./quantum_circuits

### Пример 2: Программное использование

from quantum_traffic_runner import QSharpTrafficOptimizer, build_graph_from_matrix
import networkx as nx

## Создание оптимизатора
optimizer = QSharpTrafficOptimizer()

## Подготовка данных
matrix = [[0, 1.5, float('inf')], [1.5, 0, 2.0], [float('inf'), 2.0, 0]]
graph = build_graph_from_matrix(matrix)
trips = [(0, 2), (1, 2)]

## Подготовка входных данных
input_data = optimizer.prepare_qsharp_input(graph, trips, k_candidates=3)

## Генерация OpenQASM
circuit = optimizer.generate_openqasm3(
input_data,
gamma_values=[3.14159/4, 3.14159/6],
beta_values=[3.14159/3, 3.14159/5],
output_file="my_circuit.qasm"
)

## Запуск оптимизации
route_indices = optimizer.run_qsharp_optimizer(input_data)
print(f"Оптимальные маршруты: {route_indices}")


## Особенности реализации

- Автоматическое вычисление числа кубитов на основе количества водителей и кандидатных маршрутов
- Поддержка как направленных, так и ненаправленных графов
- Генерация k-кратчайших путей методом Yen через `networkx.shortest_simple_paths`
- Edge-based congestion model: штраф пропорционален текущей загрузке каждого ребра
- Автоматическое переключение между квантовым и классическим режимами при недоступности Q#
- Экспорт схем в формате OpenQASM 3.0 с полной трассируемостью параметров
- Генерация метаданных в JSON для интеграции с квантовыми платформами
- Поддержка пакетной обработки множества графов с прогресс-баром через `tqdm`
- Сохранение как фиксированных, так и параметризованных версий схем для вариационной оптимизации
