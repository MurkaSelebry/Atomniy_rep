import re
import json
import math
import secrets
from typing import List, Dict, Any, Tuple


GATE_MAP_BASE = {
    'h': 'H',
    'x': 'X',
    'y': 'Y',
    'z': 'Z',
    'sx': 'SQUARE_ROOT_X',
    's': 'S',
    'sdg': 'S_REVERSE',
    't': 'T',
    'tdg': 'T_REVERSE',
    'id': 'I',
}


AUX_MAP = {
    'barrier': 'BARRIER',
    'measure': 'MEASUREMENT',
    'control': 'CONTROL',
    'swap': 'SWAP',
}


COMPOSITE_MAP = {
    'qft': 'QFT',
    'qft_dg': 'QFT_REVERSE',
    'qftdg': 'QFT_REVERSE',
    'qft†': 'QFT_REVERSE',
}


QREG_RE = re.compile(r'qubit\s*\[\s*(\d+)\s*\]\s*([a-zA-Z_]\w*)\s*;')
CREG_RE = re.compile(r'bit\s*\[\s*(\d+)\s*\]\s*([a-zA-Z_]\w*)\s*;')
INSTR_RE = re.compile(r'^\s*([a-zA-Z_][\w]*)\s*(\([^)]*\))?\s+(.+?);')
INDEXED_ARG_RE = re.compile(r'([a-zA-Z_]\w*)\s*\[\s*(\d+)\s*\]')
ARGS_SPLIT_RE = re.compile(r'\s*,\s*')
FLOAT_RE = re.compile(r'^\s*([+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?)\s*$')
PI_EXPR_RE = re.compile(r'\bpi\b', re.IGNORECASE)
E_EXPR_RE = re.compile(r'(?<![a-zA-Z_])e(?![a-zA-Z_])')


def generate_id() -> str:
    """Генерирует уникальный ID в стиле 'mgzk4eh7m35q0mbkeo'."""
    chars = 'abcdefghijklmnopqrstuvwxyz0123456789'
    return 'mgzk' + ''.join(secrets.choice(chars) for _ in range(15))


def parse_float_or_symbol(s: str) -> Tuple[float, str]:
    """
    Парсит строку в float и определяет тип данных.
    Возвращает (значение, data_type), где data_type:
    - 'input-number' для обычных чисел
    - 'const-string-pi' если содержит pi
    - 'const-string-e' если содержит e
    """
    s_clean = s.strip()
    has_pi = bool(PI_EXPR_RE.search(s_clean))
    has_e = bool(E_EXPR_RE.search(s_clean)) and not has_pi
    
    if FLOAT_RE.match(s_clean):
        return float(s_clean), 'input-number'
    
    try:
        val = eval(s_clean, {"__builtins__": {}}, {"pi": math.pi, "e": math.e})
        if has_pi:
            return float(val), 'const-string-pi'
        elif has_e:
            return float(val), 'const-string-e'
        else:
            return float(val), 'input-number'
    except Exception:
        return 0.0, 'input-number'


def make_angle_value_array(value: float) -> List[Dict[str, Any]]:
    """Создает массив value для angle (input-number, const-string-pi, const-string-e)."""
    return [
        {"key": "input-number", "value": value},
        {"key": "const-string-pi", "value": "pi"},
        {"key": "const-string-e", "value": "e"}
    ]


def make_single_param_gate(theta_str: str, param_key: str, angle_key: str = "angle1") -> List[Dict[str, Any]]:
    """Создает params для RX, RY, RZ, U1."""
    val, data_type = parse_float_or_symbol(theta_str)
    return [{
        "key": param_key,
        "title": "Угол поворота в радианах",
        "manipulation": None,
        "value": [{
            "title": "Угол поворота",
            "key": angle_key,
            "types": [
                {
                    "input": "input",
                    "type": "number",
                    "key": "input-number",
                    "title": "Угол поворота в радианах",
                    "data": 0,
                    "step": 0.01,
                    "decimalDigits": 6
                },
                {
                    "input": "const",
                    "type": "string",
                    "key": "const-string-pi",
                    "title": "Число Пи (π)",
                    "data": "pi"
                },
                {
                    "input": "const",
                    "type": "string",
                    "key": "const-string-e",
                    "title": "Число е",
                    "data": "e"
                }
            ],
            "data": data_type
        }]
    }]


def make_u2_params(phi_str: str, lam_str: str) -> List[Dict[str, Any]]:
    """Создает params для U2."""
    val1, data1 = parse_float_or_symbol(phi_str)
    val2, data2 = parse_float_or_symbol(lam_str)
    
    return [
        {
            "key": "phi",
            "title": "Угол поворота в радианах 1",
            "manipulation": None,
            "value": [{
                "title": "Угол поворота",
                "key": "angle1",
                "types": [
                    {"input": "input", "type": "number", "key": "input-number",
                     "title": "Угол поворота в радианах", "data": 0, "step": 0.01, "decimalDigits": 6},
                    {"input": "const", "type": "string", "key": "const-string-pi",
                     "title": "Число Пи (π)", "data": "pi"},
                    {"input": "const", "type": "string", "key": "const-string-e",
                     "title": "Число е", "data": "e"}
                ],
                "data": data1
            }]
        },
        {
            "key": "lambda",
            "title": "Угол поворота в радианах 2",
            "manipulation": None,
            "value": [{
                "title": "Угол поворота",
                "key": "angle2",
                "types": [
                    {"input": "input", "type": "number", "key": "input-number",
                     "title": "Угол поворота в радианах", "data": 0, "step": 0.01, "decimalDigits": 6},
                    {"input": "const", "type": "string", "key": "const-string-pi",
                     "title": "Число Пи (π)", "data": "pi"},
                    {"input": "const", "type": "string", "key": "const-string-e",
                     "title": "Число е", "data": "e"}
                ],
                "data": data2
            }]
        }
    ]


def make_u3_params(theta_str: str, phi_str: str, lam_str: str) -> List[Dict[str, Any]]:
    """Создает params для U3."""
    v1, d1 = parse_float_or_symbol(theta_str)
    v2, d2 = parse_float_or_symbol(phi_str)
    v3, d3 = parse_float_or_symbol(lam_str)
    
    return [
        {
            "key": "theta",
            "title": "Угол поворота в радианах 1",
            "manipulation": None,
            "value": [{
                "title": "Угол поворота",
                "key": "angle1",
                "types": [
                    {"input": "input", "type": "number", "key": "input-number",
                     "title": "Угол поворота в радианах", "data": 0, "step": 0.01, "decimalDigits": 6},
                    {"input": "const", "type": "string", "key": "const-string-pi",
                     "title": "Число Пи (π)", "data": "pi"},
                    {"input": "const", "type": "string", "key": "const-string-e",
                     "title": "Число е", "data": "e"}
                ],
                "data": d1
            }]
        },
        {
            "key": "phi",
            "title": "Угол поворота в радианах 2",
            "manipulation": None,
            "value": [{
                "title": "Угол поворота",
                "key": "angle2",
                "types": [
                    {"input": "input", "type": "number", "key": "input-number",
                     "title": "Угол поворота в радианах", "data": 0, "step": 0.01, "decimalDigits": 6},
                    {"input": "const", "type": "string", "key": "const-string-pi",
                     "title": "Число Пи (π)", "data": "pi"},
                    {"input": "const", "type": "string", "key": "const-string-e",
                     "title": "Число е", "data": "e"}
                ],
                "data": d2
            }]
        },
        {
            "key": "lambda",
            "title": "Угол поворота в радианах 3",
            "manipulation": None,
            "value": [{
                "title": "Угол поворота",
                "key": "angle3",
                "types": [
                    {"input": "input", "type": "number", "key": "input-number",
                     "title": "Угол поворота в радианах", "data": 0, "step": 0.01, "decimalDigits": 6},
                    {"input": "const", "type": "string", "key": "const-string-pi",
                     "title": "Число Пи (π)", "data": "pi"},
                    {"input": "const", "type": "string", "key": "const-string-e",
                     "title": "Число е", "data": "e"}
                ],
                "data": d3
            }]
        }
    ]


def create_gate_element(title: str, gate_type: str, params=None) -> Dict[str, Any]:
    """Создает элемент гейта с уникальным ID."""
    gate_id = generate_id()
    return {
        "id": gate_id,
        "title": title,
        "type": gate_type,
        "params": params,
        "error": None,
        "body": None,
        "idGate": None
    }


def collect_qreg_sizes(text: str) -> Tuple[int, str, int, str]:
    """Извлекает размеры квантовых и классических регистров."""
    qn = 0
    qname = 'q'
    cn = 0
    cname = 'c'
    for m in QREG_RE.finditer(text):
        qn = int(m.group(1))
        qname = m.group(2)
    for m in CREG_RE.finditer(text):
        cn = int(m.group(1))
        cname = m.group(2)
    return qn, qname, cn, cname


def normalize_gate(name: str) -> str:
    """Нормализует имя гейта к нижнему регистру."""
    return name.strip().lower()


def parse_qasm_to_api_format(text: str, launch: int = 1024) -> Dict[str, Any]:
    """
    Парсит OpenQASM 3.0 код в формат API.
    
    Возвращает словарь с ключами:
    - elementsObject: объект с гейтами
    - actualHistoryMap: двумерный массив
    - launch: количество запусков
    """
    qn, qname, cn, cname = collect_qreg_sizes(text)
    
    # Парсим инструкции
    instrs_raw = []
    for line in text.splitlines():
        l = line.strip()
        if not l or l.startswith('//'):
            continue
        m = INSTR_RE.match(l)
        if not m:
            continue
        name = m.group(1)
        paren = m.group(2) or ''
        args_str = m.group(3)
        
        # Парсим аргументы
        args_list = []
        for a in ARGS_SPLIT_RE.split(args_str):
            a = a.strip()
            if not a:
                continue
            m2 = INDEXED_ARG_RE.match(a)
            if m2:
                args_list.append((m2.group(1), int(m2.group(2))))
            else:
                args_list.append(a)
        
        # Парсим параметры
        params = []
        if paren:
            inside = paren[1:-1].strip()
            if inside:
                params = [p.strip() for p in ARGS_SPLIT_RE.split(inside)]
        
        instrs_raw.append((name, args_list, params))
    
    # Создаем структуры данных
    elements_object = {}
    history_map = [['none'] * 100 for _ in range(qn)]  # Начинаем с большого массива
    column = 0
    measured_qubits = set()  # Отслеживаем измеренные кубиты
    
    def ensure_column_capacity(col):
        """Убеждаемся, что history_map имеет достаточно столбцов"""
        if col >= len(history_map[0]):
            # Расширяем все строки
            for row in history_map:
                row.extend(['none'] * 100)
    
    def safe_set_gate(qb, col, gate_id):
        """Безопасно устанавливает гейт в history_map"""
        ensure_column_capacity(col)
        if qb < len(history_map) and col < len(history_map[qb]):
            history_map[qb][col] = gate_id
    
    for name, args, params in instrs_raw:
        n = normalize_gate(name)
        
        # BARRIER - занимает весь столбец
        if n == 'barrier':
            for qb in range(qn):
                gate = create_gate_element('BARRIER', 'auxiliary')
                elements_object[gate['id']] = gate
                safe_set_gate(qb, column, gate['id'])
            column += 1
            continue
        
        # SWAP - два элемента в одном столбце
        if n == 'swap':
            inds = [a[1] for a in args if isinstance(a, tuple) and a[0] == qname]
            if len(inds) == 2:
                for qb in inds:
                    gate = create_gate_element('SWAP', 'auxiliary')
                    elements_object[gate['id']] = gate
                    safe_set_gate(qb, column, gate['id'])
                column += 1
            continue
        
        # CX, CZ - контролируемые гейты
        if n in ('cx', 'cz'):
            inds = [a[1] for a in args if isinstance(a, tuple) and a[0] == qname]
            if len(inds) == 2:
                ctrl, tgt = inds
                # CONTROL на управляющем кубите
                ctrl_gate = create_gate_element('CONTROL', 'auxiliary')
                elements_object[ctrl_gate['id']] = ctrl_gate
                safe_set_gate(ctrl, column, ctrl_gate['id'])
                
                # Целевой гейт (X или Z)
                target_title = 'X' if n == 'cx' else 'Z'
                tgt_gate = create_gate_element(target_title, 'base')
                elements_object[tgt_gate['id']] = tgt_gate
                safe_set_gate(tgt, column, tgt_gate['id'])
                
                column += 1
            continue
        
        # Параметрические гейты
        if n in ('rx', 'ry', 'rz', 'u1', 'u2', 'u3'):
            inds = [a[1] for a in args if isinstance(a, tuple) and a[0] == qname]
            if not inds:
                column += 1
                continue
            qb = inds[0]
            
            if n == 'rx':
                gate_params = make_single_param_gate(params[0] if params else "0", "theta")
                gate = create_gate_element('RX', 'params', gate_params)
            elif n == 'ry':
                gate_params = make_single_param_gate(params[0] if params else "0", "theta")
                gate = create_gate_element('RY', 'params', gate_params)
            elif n == 'rz':
                gate_params = make_single_param_gate(params[0] if params else "0", "lambda")
                gate = create_gate_element('RZ', 'params', gate_params)
            elif n == 'u1':
                gate_params = make_single_param_gate(params[0] if params else "0", "lambda")
                gate = create_gate_element('U1', 'params', gate_params)
            elif n == 'u2':
                phi = params[0] if len(params) > 0 else "0"
                lam = params[1] if len(params) > 1 else "0"
                gate_params = make_u2_params(phi, lam)
                gate = create_gate_element('U2', 'params', gate_params)
            elif n == 'u3':
                theta = params[0] if len(params) > 0 else "0"
                phi = params[1] if len(params) > 1 else "0"
                lam = params[2] if len(params) > 2 else "0"
                gate_params = make_u3_params(theta, phi, lam)
                gate = create_gate_element('U3', 'params', gate_params)
            
            elements_object[gate['id']] = gate
            safe_set_gate(qb, column, gate['id'])
            column += 1
            continue
        
        # Композитные гейты (QFT, QFT_REVERSE)
        if n in COMPOSITE_MAP:
            inds = [a[1] for a in args if isinstance(a, tuple) and a[0] == qname]
            if not inds:
                inds = list(range(qn))
            
            gate = create_gate_element(COMPOSITE_MAP[n], 'composite')
            elements_object[gate['id']] = gate
            for qb in inds:
                safe_set_gate(qb, column, gate['id'])
            column += 1
            continue
        

        # MEASURE - после него блокируем оставшуюся часть линии
        if n == 'measure':
            qinds = [a[1] for a in args if isinstance(a, tuple) and a[0] == qname]
            for qb in qinds:
                gate = create_gate_element('MEASUREMENT', 'auxiliary')
                elements_object[gate['id']] = gate
                safe_set_gate(qb, column, gate['id'])
                measured_qubits.add(qb)
                # Блокируем оставшиеся позиции
                for c in range(column + 1, column + 100):
                    ensure_column_capacity(c)
                    if qb < len(history_map):
                        history_map[qb][c] = 'block'
            column += 1
            continue
        
        # Базовые гейты без параметров
        if n in GATE_MAP_BASE:
            inds = [a[1] for a in args if isinstance(a, tuple) and a[0] == qname]
            for qb in inds:
                gate = create_gate_element(GATE_MAP_BASE[n], 'base')
                elements_object[gate['id']] = gate
                safe_set_gate(qb, column, gate['id'])
            column += 1
            continue
        
        # Неизвестная инструкция - пропускаем
        column += 1
    
    # АВТОМАТИЧЕСКОЕ ДОБАВЛЕНИЕ MEASUREMENT НА КАЖДЫЙ КУБИТ
    # Если кубит еще не измерялся, добавляем MEASUREMENT
    unmeasured_qubits = [qb for qb in range(qn) if qb not in measured_qubits]
    
    if unmeasured_qubits:
        for qb in unmeasured_qubits:
            gate = create_gate_element('MEASUREMENT', 'auxiliary')
            elements_object[gate['id']] = gate
            safe_set_gate(qb, column, gate['id'])
            # Блокируем оставшиеся позиции после measurement
            for c in range(column + 1, column + 100):
                ensure_column_capacity(c)
                if qb < len(history_map):
                    history_map[qb][c] = 'block'
        column += 1
    
    # Обрезаем history_map до используемых столбцов
    history_map = [row[:column] for row in history_map]
    
    return {
        "elementsObject": elements_object,
        "actualHistoryMap": history_map,
        "launch": launch
    }


def qasm_to_json(input_qasm_path: str, output_json_path: str, launch: int = 1024):
    """Конвертирует QASM файл в JSON формат API."""
    print(f"Converting QASM file: {input_qasm_path}")
    print(f"Output JSON file: {output_json_path}")
    print(f"Launch parameter: {launch}")
    
    with open(input_qasm_path, 'r', encoding='utf-8') as f:
        text = f.read()
    
    print(f"QASM file size: {len(text)} characters")
    print(f"QASM content preview: {text[:200]}...")
    
    result = parse_qasm_to_api_format(text, launch)
    
    print(f"Parsed result - elements: {len(result['elementsObject'])}, history_map size: {len(result['actualHistoryMap'])}x{len(result['actualHistoryMap'][0]) if result['actualHistoryMap'] else 0}")
    
    with open(output_json_path, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    
    print(f"JSON file created successfully: {output_json_path}")


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Convert OpenQASM 3.0 to API JSON format")
    ap.add_argument("input", help="Path to .qasm file (OpenQASM 3.0)")
    ap.add_argument("output", help="Path to output .json")
    ap.add_argument("--launch", type=int, default=1024, help="Number of simulation runs (default: 1024)")
    args = ap.parse_args()
    qasm_to_json(args.input, args.output, args.launch)
