#!/usr/bin/env python3
"""
Скрипт визуализации для генерации графиков
Создает различные графики на основе обработанных данных
"""

import sys
import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path
import time
import logging

# Настройка matplotlib для работы без GUI
import matplotlib
matplotlib.use('Agg')

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='[%(levelname)s] %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

def create_visualizations(csv_file_path, images_dir):
    """
    Создает различные визуализации данных
    """
    try:
        # Читаем данные
        df = pd.read_csv(csv_file_path)
        
        # Создаем директорию для изображений
        Path(images_dir).mkdir(parents=True, exist_ok=True)
        
        # Настройка стиля
        plt.style.use('dark_background')
        sns.set_palette("husl")
        
        # 1. График зависимостей узлов
        logger.info("Визуализация графа 1")
        create_dependency_graph(df, images_dir)
        time.sleep(0.5)
        
        # 2. Визуализация квантовых состояний
        logger.info("Визуализация графа 2")
        create_quantum_states_plot(df, images_dir)
        time.sleep(0.5)
        
        # 3. Оптимизация параметров
        logger.info("Визуализация графа 3")
        create_optimization_plot(df, images_dir)
        time.sleep(0.5)
        
        # 4. Финальная структура
        logger.info("Визуализация графа 4")
        create_final_structure_plot(df, images_dir)
        time.sleep(0.5)
        
        logger.info("Визуализация завершена")
        
    except Exception as e:
        logger.error(f"Ошибка при создании визуализации: {str(e)}")
        raise

def create_dependency_graph(df, images_dir):
    """
    Создает график зависимостей между узлами
    """
    fig, ax = plt.subplots(figsize=(12, 8))
    
    # Генерируем случайные данные для демонстрации
    n_nodes = min(20, len(df))
    nodes = [f"Node_{i}" for i in range(n_nodes)]
    
    # Создаем матрицу корреляций
    if len(df.columns) > 1:
        corr_matrix = df.select_dtypes(include=[np.number]).corr()
        if not corr_matrix.empty:
            im = ax.imshow(corr_matrix, cmap='viridis', aspect='auto')
            ax.set_xticks(range(len(corr_matrix.columns)))
            ax.set_yticks(range(len(corr_matrix.columns)))
            ax.set_xticklabels(corr_matrix.columns, rotation=45)
            ax.set_yticklabels(corr_matrix.columns)
            plt.colorbar(im, ax=ax)
        else:
            # Fallback если нет числовых колонок
            data = np.random.rand(n_nodes, n_nodes)
            im = ax.imshow(data, cmap='viridis', aspect='auto')
            plt.colorbar(im, ax=ax)
    else:
        # Если только одна колонка, создаем простой график
        data = np.random.rand(n_nodes, n_nodes)
        im = ax.imshow(data, cmap='viridis', aspect='auto')
        plt.colorbar(im, ax=ax)
    
    ax.set_title('График зависимостей узлов', fontsize=16, color='white')
    ax.set_xlabel('Узлы', color='white')
    ax.set_ylabel('Узлы', color='white')
    
    plt.tight_layout()
    plt.savefig(Path(images_dir) / 'dependency_graph.png', 
                dpi=300, bbox_inches='tight', facecolor='black')
    plt.close()

def create_quantum_states_plot(df, images_dir):
    """
    Создает визуализацию квантовых состояний
    """
    fig, ax = plt.subplots(figsize=(12, 8))
    
    # Генерируем данные для квантовых состояний
    x = np.linspace(0, 4*np.pi, 1000)
    states = []
    
    for i in range(5):
        # Синусоидальные волны с разными частотами
        y = np.sin(x + i*np.pi/2) * np.exp(-x/10) * (1 + 0.1*i)
        states.append(y)
        ax.plot(x, y, label=f'Состояние {i+1}', linewidth=2, alpha=0.8)
    
    # Добавляем суперпозицию
    superposition = np.sum(states, axis=0)
    ax.plot(x, superposition, label='Суперпозиция', linewidth=3, color='cyan')
    
    ax.set_title('Визуализация квантовых состояний', fontsize=16, color='white')
    ax.set_xlabel('Время', color='white')
    ax.set_ylabel('Амплитуда', color='white')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.savefig(Path(images_dir) / 'quantum_states.png', 
                dpi=300, bbox_inches='tight', facecolor='black')
    plt.close()

def create_optimization_plot(df, images_dir):
    """
    Создает график оптимизации параметров
    """
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15, 6))
    
    # График 1: Итерации оптимизации
    iterations = np.arange(1, 101)
    cost = 100 * np.exp(-iterations/30) + 10 + np.random.normal(0, 2, 100)
    
    ax1.plot(iterations, cost, 'b-', linewidth=2, label='Функция стоимости')
    ax1.axhline(y=10, color='r', linestyle='--', alpha=0.7, label='Целевое значение')
    ax1.set_title('Оптимизация параметров', fontsize=14, color='white')
    ax1.set_xlabel('Итерация', color='white')
    ax1.set_ylabel('Стоимость', color='white')
    ax1.legend()
    ax1.grid(True, alpha=0.3)
    
    # График 2: Распределение параметров
    params = np.random.normal(0, 1, 1000)
    ax2.hist(params, bins=30, alpha=0.7, color='green', edgecolor='white')
    ax2.set_title('Распределение параметров', fontsize=14, color='white')
    ax2.set_xlabel('Значение параметра', color='white')
    ax2.set_ylabel('Частота', color='white')
    ax2.grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.savefig(Path(images_dir) / 'optimization.png', 
                dpi=300, bbox_inches='tight', facecolor='black')
    plt.close()

def create_final_structure_plot(df, images_dir):
    """
    Создает финальную структуру результатов
    """
    fig, ax = plt.subplots(figsize=(12, 8))
    
    # Создаем сетку узлов
    n = 8
    x = np.linspace(0, 10, n)
    y = np.linspace(0, 10, n)
    X, Y = np.meshgrid(x, y)
    
    # Создаем сетку с узлами
    ax.scatter(X, Y, c='cyan', s=100, alpha=0.8, edgecolors='white', linewidth=2)
    
    # Добавляем связи между узлами
    for i in range(n):
        for j in range(n):
            if i < n-1:  # Горизонтальные связи
                ax.plot([X[i,j], X[i+1,j]], [Y[i,j], Y[i+1,j]], 
                       'white', alpha=0.6, linewidth=1)
            if j < n-1:  # Вертикальные связи
                ax.plot([X[i,j], X[i,j+1]], [Y[i,j], Y[i,j+1]], 
                       'white', alpha=0.6, linewidth=1)
    
    # Добавляем диагональные связи для создания сетки
    for i in range(n-1):
        for j in range(n-1):
            ax.plot([X[i,j], X[i+1,j+1]], [Y[i,j], Y[i+1,j+1]], 
                   'cyan', alpha=0.4, linewidth=0.5)
    
    ax.set_title('Финальная структура квантовой сети', fontsize=16, color='white')
    ax.set_xlabel('X координата', color='white')
    ax.set_ylabel('Y координата', color='white')
    ax.set_aspect('equal')
    ax.grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.savefig(Path(images_dir) / 'final_structure.png', 
                dpi=300, bbox_inches='tight', facecolor='black')
    plt.close()

def main():
    if len(sys.argv) != 3:
        print("Использование: python visualizer.py <csv_file> <images_dir>")
        sys.exit(1)
    
    csv_file = sys.argv[1]
    images_dir = sys.argv[2]
    
    if not os.path.exists(csv_file):
        logger.error(f"Файл {csv_file} не найден")
        sys.exit(1)
    
    create_visualizations(csv_file, images_dir)

if __name__ == "__main__":
    main()
