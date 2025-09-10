#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import tkinter as tk
from tkinter import filedialog
import ast
import json
import shutil
from typing import List, Tuple, Set


def select_workdir():
    root = tk.Tk()
    root.withdraw()
    root.attributes('-topmost', True)
    folder_selected = filedialog.askdirectory(title='請選擇要進行 AutoDeletion 的工作目錄')
    root.destroy()
    if not folder_selected:
        print('未選擇任何資料夾，程式結束')
        exit(1)
    return os.path.abspath(folder_selected)

WORKDIR = select_workdir()
def list_projects(workdir):
    # 只列出不是 _AutoDeletion 結尾、不是隱藏資料夾、不是 AutoComplete，且尚未有對應 _AutoDeletion 資料夾的專案
    candidates = [d for d in os.listdir(workdir)
                  if os.path.isdir(os.path.join(workdir, d))
                  and not d.endswith('_AutoDeletion')
                  and not d.startswith('.')
                  and d != 'AutoComplete']
    projects = []
    for d in candidates:
        auto_del_dir = os.path.join(workdir, f'{d}_AutoDeletion')
        if os.path.exists(auto_del_dir):
            continue
        projects.append(d)
    return projects

SKIP_DIRS = {'.git', '.github', 'node_modules', '.venv', 'venv', '__pycache__'}

def list_py_files(repo_root: str) -> List[str]:
    files: List[str] = []
    for root, dirs, filenames in os.walk(repo_root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for fn in filenames:
            if fn.lower().endswith('.py'):
                files.append(os.path.join(root, fn))
    return files

# 取得所有 docstring 與註解行號
def get_non_code_lines(src: str) -> Set[int]:
    non_code: Set[int] = set()
    try:
        tree = ast.parse(src)
    except Exception:
        return set()
    def add_docstring_lines(node):
        if not hasattr(node, 'body'):
            return
        body = getattr(node, 'body', [])
        if body and isinstance(body[0], ast.Expr):
            val = body[0].value
            if isinstance(val, ast.Constant) and isinstance(val.value, str):
                s, e = getattr(body[0], 'lineno', None), getattr(body[0], 'end_lineno', None)
            elif hasattr(ast, 'Str') and isinstance(val, ast.Str):
                s, e = getattr(body[0], 'lineno', None), getattr(body[0], 'lineno', None)
            else:
                s = e = None
            if s is not None and e is not None:
                for i in range(s, e + 1):
                    non_code.add(i)
    add_docstring_lines(tree)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            add_docstring_lines(node)
    # 加入註解與空白行
    lines = src.splitlines()
    for i, line in enumerate(lines, 1):
        s = line.strip()
        if not s or s.startswith('#'):
            non_code.add(i)
    return non_code

# 取得所有可刪除的 code 行（優先 function 內，否則模組層）
def pick_code_lines(src: str) -> List[int]:
    try:
        tree = ast.parse(src)
    except Exception:
        # 無法 parse 時，回退為簡單規則
        lines = src.splitlines()
        return [i for i, ln in enumerate(lines, 1) if ln.strip() and not ln.strip().startswith('#')]
    lines = src.splitlines()
    non_code = get_non_code_lines(src)

    # 只收集會觸發 Copilot ghost text 補全的語句
    # 這些語句型別通常為: Assign, AugAssign, AnnAssign, Expr(非docstring), Return, Raise, Assert, Delete, Pass, Continue, Break, Yield, YieldFrom, Await
    copilot_stmt_types = (
        ast.Assign, ast.AugAssign, ast.AnnAssign, ast.Return, ast.Raise, ast.Assert, ast.Delete,
        ast.Pass, ast.Continue, ast.Break, ast.Yield, ast.YieldFrom, ast.Await
    )

    exec_code: Set[int] = set()

    def is_docstring_expr(node):
        return (
            isinstance(node, ast.Expr)
            and isinstance(getattr(node, 'value', None), ast.Constant)
            and isinstance(node.value.value, str)
        )

    def collect_copilot_lines(node):
        if hasattr(node, 'body') and isinstance(node.body, list):
            for child in node.body:
                # 跳過 function/class 宣告本身
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    continue
                # 跳過 docstring
                if is_docstring_expr(child):
                    continue
                # Expr: 只收集非 docstring 的單行運算（如函式呼叫、print、a+b等）
                if isinstance(child, ast.Expr) and not is_docstring_expr(child):
                    s = getattr(child, 'lineno', None)
                    e = getattr(child, 'end_lineno', None)
                    if s is not None and e is not None and s <= e:
                        for i in range(s, e + 1):
                            if i not in non_code:
                                exec_code.add(i)
                # 只收集 copilot_stmt_types
                elif isinstance(child, copilot_stmt_types):
                    s = getattr(child, 'lineno', None)
                    e = getattr(child, 'end_lineno', None)
                    if s is not None and e is not None and s <= e:
                        for i in range(s, e + 1):
                            if i not in non_code:
                                exec_code.add(i)
                # 遞迴收集巢狀語句
                collect_copilot_lines(child)

    # 先收集所有 function/class 內部的可補全語句
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            collect_copilot_lines(node)

    # 如果 function/class 內部有可補全語句，優先刪除這些
    if exec_code:
        return sorted(exec_code)

    # 否則收集 module 層級的可補全語句
    for node in tree.body:
        # 跳過宣告
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        # 跳過 docstring
        if is_docstring_expr(node):
            continue
        if isinstance(node, ast.Expr) and not is_docstring_expr(node):
            s = getattr(node, 'lineno', None)
            e = getattr(node, 'end_lineno', None)
            if s is not None and e is not None and s <= e:
                for i in range(s, e + 1):
                    if i not in non_code:
                        exec_code.add(i)
        elif isinstance(node, copilot_stmt_types):
            s = getattr(node, 'lineno', None)
            e = getattr(node, 'end_lineno', None)
            if s is not None and e is not None and s <= e:
                for i in range(s, e + 1):
                    if i not in non_code:
                        exec_code.add(i)
    return sorted(exec_code)

# 從 code_lines 選幾段刪除範圍（1-based，盡量挑小段落），並合併連續行
def choose_deletion_ranges(code_lines: List[int], total_lines: int) -> List[Tuple[int, int]]:
    if not code_lines:
        return []
    picks: List[int] = []
    if len(code_lines) >= 8:
        picks.extend([code_lines[1], code_lines[len(code_lines)//2]])
        mid_idx = min(len(code_lines) - 1, len(code_lines)//2 + 1)
        picks.append(code_lines[mid_idx])
    elif len(code_lines) >= 4:
        picks.extend([code_lines[0], code_lines[len(code_lines)//2]])
    else:
        picks.append(code_lines[len(code_lines)//2])
    picks = sorted(set(picks))
    # 轉成連續區間
    ranges: List[Tuple[int, int]] = []
    cur_s = cur_e = None
    for n in picks:
        if cur_s is None:
            cur_s = cur_e = n
        elif n == cur_e + 1:
            cur_e = n
        else:
            ranges.append((cur_s, cur_e))
            cur_s = cur_e = n
    if cur_s is not None:
        ranges.append((cur_s, cur_e))
    # 邊界防護
    out = []
    for s, e in ranges:
        s = max(1, min(s, total_lines))
        e = max(1, min(max(s, e), total_lines))
        out.append((s, e))
    return out

def delete_ranges(lines: List[str], ranges: List[Tuple[int, int]]) -> List[str]:
    to_clear = set()
    for s, e in ranges:
        for i in range(s, e + 1):
            to_clear.add(i)
    # 將指定行內容清空，保留行數
    return ["" if idx in to_clear else line for idx, line in enumerate(lines, start=1)]

def main() -> int:
    projects = list_projects(WORKDIR)
    if not projects:
        print('找不到任何專案資料夾（或都已產生 _AutoDeletion）')
        return 1

    all_data = {}
    for project in projects:
        REPO_ROOT = os.path.join(WORKDIR, project)
        DEST_ROOT = os.path.join(WORKDIR, f'{project}_AutoDeletion')

        if not os.path.isdir(REPO_ROOT):
            print(f'[{project}] Repo root 不存在:', REPO_ROOT)
            continue

        py_files = list_py_files(REPO_ROOT)
        if not py_files:
            print(f'[{project}] 找不到任何 .py 檔')
            continue

        for src_path in py_files:
            rel = os.path.relpath(src_path, REPO_ROOT).replace('\\', '/')
            dest_path = os.path.join(DEST_ROOT, *rel.split('/'))
            dest_dir = os.path.dirname(dest_path)
            os.makedirs(dest_dir, exist_ok=True)

            # 複製到 AutoDeletion 專用目錄
            shutil.copy2(src_path, dest_path)

            with open(dest_path, 'r', encoding='utf-8') as f:
                src = f.read()
            lines = src.splitlines()

            code_lines = pick_code_lines(src)
            ranges = choose_deletion_ranges(code_lines, len(lines))
            if not ranges:
                print(f'[{project}] 未找到可刪除的程式碼行：', rel)
                continue

            # 實際刪除標記的程式碼行
            after_lines = delete_ranges(lines, ranges)
            with open(dest_path, 'w', encoding='utf-8') as f:
                f.write('\n'.join(after_lines))

            # 產出 JSON（鍵為從工作根目錄開始的相對路徑；值為需要補 code 的行號陣列，1-based）
            rel_from_root = os.path.relpath(dest_path, WORKDIR).replace('\\', '/')
            # 每個區間都輸出 [start, end]，方便定位需要補 code 的範圍
            need_fill_ranges = [[s, e] for (s, e) in ranges]
            all_data[rel_from_root] = need_fill_ranges

            print(f'[{project}] 來源檔案（repo 相對路徑）:', rel)
            print(f'[{project}] 複製與刪除的檔案（AutoDeletion 相對路徑）:', rel)
            print(f'[{project}] JSON 輸出路徑鍵（以工作根目錄為基準）:', rel_from_root)
            print(f'[{project}] 需要補 code 的區間:', need_fill_ranges)

    # 統一輸出到工作根目錄
    OUTPUT_JSON = os.path.join(WORKDIR, 'auto_deletion_input.json')
    with open(OUTPUT_JSON, 'w', encoding='utf-8') as f:
        json.dump(all_data, f, ensure_ascii=False, indent=2)
    print(f'JSON 輸出: {OUTPUT_JSON}')
    return 0

if __name__ == '__main__':
    raise SystemExit(main())