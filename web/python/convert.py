import numpy as np
import csv
import sys
import os


def analyze_npy_file(file_path):
    """
    Анализирует NPY файл и определяет его содержимое
    """
    try:
        data = np.load(file_path)
        print(f"Анализ файла: {os.path.basename(file_path)}")
        print(f"  Форма данных: {data.shape}")
        print(f"  Тип данных: {data.dtype}")
        print(f"  Размерность: {data.ndim}")
        
        # Определяем тип файла по структуре данных
        if data.ndim == 3:
            # Для 3D массивов: если последние два измерения равны - это графы
            if data.shape[1] == data.shape[2]:
                return "graph_matrices"  # Матрицы графов (квадратные)
            else:
                return "routes"  # Маршруты (не квадратные)
        elif data.ndim == 2:
            # Для 2D массивов: если размеры равны - это один граф
            if data.shape[0] == data.shape[1]:
                return "single_graph"  # Один граф
            else:
                return "routes"  # Маршруты
        else:
            return "unknown"
            
    except Exception as e:
        print(f"Ошибка при анализе файла {file_path}: {e}")
        return "error"


def convert_npy_to_csv_format(file1_path, file2_path, output_file):
    """
    Автоматически определяет содержимое NPY файлов и конвертирует в CSV формат
    """
    
    print("=" * 70)
    print("Автоматический анализ NPY файлов")
    print("=" * 70)
    
    # Анализируем оба файла
    file1_type = analyze_npy_file(file1_path)
    file2_type = analyze_npy_file(file2_path)
    
    print(f"\nРезультат анализа:")
    print(f"  Файл 1 ({os.path.basename(file1_path)}): {file1_type}")
    print(f"  Файл 2 ({os.path.basename(file2_path)}): {file2_type}")
    
    # Определяем, какой файл содержит графы, а какой - маршруты
    if file1_type in ["graph_matrices", "single_graph"] and file2_type == "routes":
        graphs_path = file1_path
        routes_path = file2_path
        print(f"\n✓ Определено: {os.path.basename(graphs_path)} содержит графы")
        print(f"✓ Определено: {os.path.basename(routes_path)} содержит маршруты")
    elif file2_type in ["graph_matrices", "single_graph"] and file1_type == "routes":
        graphs_path = file2_path
        routes_path = file1_path
        print(f"\n✓ Определено: {os.path.basename(graphs_path)} содержит графы")
        print(f"✓ Определено: {os.path.basename(routes_path)} содержит маршруты")
    else:
        print(f"\n❌ Ошибка: Не удалось определить содержимое файлов")
        print(f"  Ожидаются: один файл с графами и один с маршрутами")
        return False
    
    # Загружаем данные
    print(f"\nЗагрузка данных...")
    graphs_data = np.load(graphs_path)
    routes_data = np.load(routes_path)
    
    print(f"Графы: {graphs_data.shape}")
    print(f"Маршруты: {routes_data.shape}")
    
    # Проверяем совместимость
    if graphs_data.shape[0] != routes_data.shape[0]:
        print(f"❌ Ошибка: Количество графов ({graphs_data.shape[0]}) не совпадает с количеством маршрутов ({routes_data.shape[0]})")
        return False
    
    print(f"✓ Совместимость данных подтверждена")
    
    # Конвертируем в CSV
    print(f"\nКонвертация в CSV...")
    with open(output_file, 'w', newline='', encoding='utf-8') as csvfile:
        writer = csv.writer(csvfile)
        
        # Заголовок
        writer.writerow(['graph_index', 'graph_matrix', 'routes_start_end'])
        
        # Обрабатываем каждый граф
        for graph_idx in range(graphs_data.shape[0]):
            # Получаем матрицу графа
            if graphs_data.ndim == 3:
                graph_matrix = graphs_data[graph_idx]
            else:
                graph_matrix = graphs_data  # Один граф
            
            # Получаем маршруты
            if routes_data.ndim == 3:
                routes = routes_data[graph_idx]
            else:
                routes = routes_data[graph_idx]
            
            # Конвертируем в списки
            graph_matrix_list = graph_matrix.tolist()
            routes_list = routes.tolist()
            
            # Записываем строку
            writer.writerow([
                graph_idx,
                str(graph_matrix_list),
                str(routes_list)
            ])
            
            # Прогресс
            if (graph_idx + 1) % 10 == 0:
                print(f"  Обработано {graph_idx + 1} графов...")
    
    print(f"\n✓ CSV файл сохранён: {output_file}")
    print(f"  Всего строк: {graphs_data.shape[0]}")
    
    # Показываем первые строки для проверки
    print(f"\nПервые 3 строки CSV:")
    with open(output_file, 'r', encoding='utf-8') as f:
        for i, line in enumerate(f):
            if i < 3:
                print(line[:150] + "...")
            else:
                break
    
    return True


if __name__ == "__main__":
    if len(sys.argv) != 4:
        print("Использование: python convert.py <файл1.npy> <файл2.npy> <выходной_csv_файл>")
        print("Пример: python convert.py data1.npy data2.npy output.csv")
        print("\nСкрипт автоматически определит, какой файл содержит графы, а какой - маршруты")
        sys.exit(1)
    
    file1_path = sys.argv[1]
    file2_path = sys.argv[2]
    output_file = sys.argv[3]
    
    # Проверяем существование входных файлов
    if not os.path.exists(file1_path):
        print(f"❌ Ошибка: Файл не найден: {file1_path}")
        sys.exit(1)
    
    if not os.path.exists(file2_path):
        print(f"❌ Ошибка: Файл не найден: {file2_path}")
        sys.exit(1)
    
    print("=" * 70)
    print("Умный конвертер NPY → CSV")
    print("Автоматическое определение содержимого файлов")
    print("=" * 70)
    print(f"Файл 1: {file1_path}")
    print(f"Файл 2: {file2_path}")
    print(f"Выходной файл: {output_file}")
    print()
    
    try:
        success = convert_npy_to_csv_format(file1_path, file2_path, output_file)
        if success:
            print("\n✅ Конвертация завершена успешно!")
            print(f"📁 Результат сохранён в: {output_file}")
        else:
            print("\n❌ Конвертация не удалась")
            sys.exit(1)
    except Exception as e:
        print(f"\n❌ Ошибка при конвертации: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
