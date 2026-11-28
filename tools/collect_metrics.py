"""Сбор метрик кода FitTime (ЛР 21, 22, 24, 33): SLOC, Маккейб, Холстед, стиль.

Запуск:  python tools/collect_metrics.py src/backend src/frontend  [--json out.json]
Опирается на библиотеку radon (сложность, Холстед, SLOC) и стандартный ast (стиль).
"""
import ast
import json
import os
import sys

from radon.complexity import cc_visit
from radon.metrics import h_visit
from radon.raw import analyze

BAD_NAMES = {"tmp", "temp", "data", "info", "res", "var", "val", "obj", "stuff", "foo", "x", "a", "b"}
NEST = (ast.If, ast.For, ast.While, ast.Try, ast.With)


def risk(m):
    """Уровень риска по порогам Маккейба."""
    if m <= 5:
        return "низкий"
    if m <= 10:
        return "средний"
    return "высокий" if m <= 20 else "критический"


def names_in(tree):
    """Имена переменных, функций и аргументов."""
    out = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            out.append(n.id)
        elif isinstance(n, ast.FunctionDef):
            out.append(n.name)
            out += [a.arg for a in n.args.args]
    return out


def depth(node, level=0):
    """Максимальная глубина вложенности управляющих конструкций."""
    best = level
    for child in ast.iter_child_nodes(node):
        nxt = level + 1 if isinstance(child, NEST) else level
        best = max(best, depth(child, nxt))
    return best


def bad_name_count(tree):
    """Неинформативные имена: переменные и аргументы из списка BAD_NAMES."""
    cnt = 0
    for n in ast.walk(tree):
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store) and n.id in BAD_NAMES:
            cnt += 1
        if isinstance(n, ast.arg) and n.arg in BAD_NAMES:
            cnt += 1
    return cnt


def dead_blocks(lines):
    """Блоки закомментированного кода длиннее 5 строк."""
    blocks, run = 0, []
    for line in lines + [""]:
        stripped = line.strip()
        if stripped.startswith("#"):
            run.append(stripped)
            continue
        if len(run) > 5 and sum(any(c in r for c in "(=") for r in run) > len(run) // 2:
            blocks += 1
        run = []
    return blocks


def docstring_lines(tree):
    """Число строк во всех docstring (модуль, функции) - тоже комментарии."""
    total = 0
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef)):
            doc = ast.get_docstring(node, clean=False)
            if doc:
                total += doc.count("\n") + 1
    return total


def file_metrics(path):
    """Все метрики одного файла."""
    with open(path, encoding="utf-8") as fh:
        src = fh.read()
    tree = ast.parse(src)
    lines = src.splitlines()
    raw = analyze(src)
    funcs = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]
    names = names_in(tree)
    return {
        "file": os.path.basename(path),
        "sloc": raw.sloc, "loc": raw.loc, "comments": raw.comments,
        "comment_density": round(100.0 * (raw.comments + docstring_lines(tree)) / max(raw.loc, 1), 1),
        "avg_name_len": round(sum(map(len, names)) / max(len(names), 1), 1),
        "bad_names": bad_name_count(tree),
        "max_func_len": max((f.end_lineno - f.lineno + 1 for f in funcs), default=0),
        "max_nesting": max((depth(f) for f in funcs), default=0),
        "long_lines": sum(1 for ln in lines if len(ln) > 120),
        "dead_blocks": dead_blocks(lines),
        "functions": [{"name": c.name, "M": c.complexity, "risk": risk(c.complexity),
                       "lineno": c.lineno, "loc": c.endline - c.lineno + 1}
                      for c in cc_visit(src)],
        "halstead": {name: {"n1": r.h1, "n2": r.h2, "N1": r.N1, "N2": r.N2,
                            "eta": r.vocabulary, "N": r.length, "V": round(r.volume, 1),
                            "D": round(r.difficulty, 2)}
                     for name, r in h_visit(src).functions},
    }


def duplication(paths, window=4):
    """Доля строк, входящих в повторяющиеся окна из 4 значимых строк, %."""
    seen, dup, total = {}, set(), 0
    for path in paths:
        with open(path, encoding="utf-8") as fh:
            rows = [(path, i, line.strip()) for i, line in enumerate(fh)
                    if len(line.strip()) > 12 and not line.strip().startswith(("#", '"""', "@"))]
        total += len(rows)
        for k in range(len(rows) - window + 1):
            key = tuple(r[2] for r in rows[k:k + window])
            if key in seen:
                dup.update((r[0], r[1]) for r in rows[k:k + window])
                dup.update((r[0], r[1]) for r in seen[key])
            else:
                seen[key] = rows[k:k + window]
    return round(100.0 * len(dup) / max(total, 1), 1)


def main():
    """Точка входа: печать сводки и (по --json) сохранение результата."""
    folders = [a for a in sys.argv[1:] if not a.startswith("--") and not a.endswith(".json")]
    files = sorted(os.path.join(f, n) for f in folders for n in os.listdir(f) if n.endswith(".py"))
    res = {"files": [file_metrics(f) for f in files], "duplication_pct": duplication(files)}
    allf = [f for fm in res["files"] for f in fm["functions"]]
    res["total_sloc"] = sum(fm["sloc"] for fm in res["files"])
    res["avg_M"] = round(sum(f["M"] for f in allf) / max(len(allf), 1), 2)
    res["max_M"] = max(f["M"] for f in allf)
    if "--json" in sys.argv:
        with open(sys.argv[sys.argv.index("--json") + 1], "w", encoding="utf-8") as fh:
            json.dump(res, fh, ensure_ascii=False, indent=1)
    for fm in res["files"]:
        print(fm["file"], "SLOC", fm["sloc"], "maxM", max(f["M"] for f in fm["functions"]),
              "bad", fm["bad_names"], "dead", fm["dead_blocks"], "nest", fm["max_nesting"],
              "dens", fm["comment_density"], "namelen", fm["avg_name_len"], "maxfn", fm["max_func_len"])
    print("TOTAL SLOC", res["total_sloc"], "avg M", res["avg_M"], "max M", res["max_M"],
          "dup%", res["duplication_pct"])


if __name__ == "__main__":
    main()
