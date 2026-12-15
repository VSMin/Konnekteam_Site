#!/usr/bin/env python3
"""Сторож реквизитов сайта konnekteam.kz.

Сравнивает базовую ветку (main) и предложенные изменения (PR) и падает, если
в тексте сайта изменились телефоны, email, БИН/ИИН, адреса или цены, а также
если PR трогает папку .github (проверки и публикацию).

Запуск: guard-facts.py <папка main> <папка PR>
Скрипт только читает файлы и ничего не исполняет из PR.
"""
import os
import re
import sys

ROOTS = ["packages/web/src", "packages/web/public", "packages/web/index.html", "packages/web/prerender.ts"]
TEXT_EXT = {".ts", ".tsx", ".js", ".jsx", ".html", ".txt", ".xml", ".json", ".php", ".md", ".csv", ".css"}
SP = r"[\s  ]"

PATTERNS = {
    "Телефон": re.compile(r"(?:\+7|(?<![\d.])8)[\s \-()]*\d[\d\s \-()]{8,16}\d"),
    "Email": re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}"),
    "БИН/ИИН": re.compile(r"(?<!\d)\d{12}(?!\d)"),
    "Цена": re.compile(r"(?<![\d.,])\d{1,3}(?:" + SP + r"?\d{3})*(?:[.,]\d+)?" + SP + r"?(?:₸|тг\.?|тенге|KZT)", re.I),
    "Адрес": re.compile(r"(?:ул\.|улица|проспект|пр-т|мкр\.?|микрорайон)" + SP + r"*[^,\"'<>\n{}]{1,40}?\d+(?:/\d+)?", re.I),
}


def norm(kind, s):
    if kind == "Телефон":
        d = re.sub(r"\D", "", s)
        return "7" + d[1:] if len(d) == 11 else None
    if kind in ("Цена", "Адрес"):
        return re.sub(SP + r"+", " ", s).strip().lower()
    return s.lower()


def collect(base):
    found = {k: {} for k in PATTERNS}
    for root in ROOTS:
        p = os.path.join(base, root)
        files = [p] if os.path.isfile(p) else [os.path.join(dp, f) for dp, _, fs in os.walk(p) for f in fs]
        for f in files:
            if os.path.splitext(f)[1].lower() not in TEXT_EXT:
                continue
            try:
                text = open(f, encoding="utf-8").read()
            except (UnicodeDecodeError, OSError):
                continue
            rel = os.path.relpath(f, base)
            for kind, rx in PATTERNS.items():
                for m in rx.finditer(text):
                    v = norm(kind, m.group(0))
                    if v:
                        found[kind].setdefault(v, set()).add(rel)
    return found


def changed_github(base, head):
    """Список файлов в .github, которые отличаются между main и PR."""
    out = []
    for side in (base, head):
        g = os.path.join(side, ".github")
        for dp, _, fs in os.walk(g):
            for f in fs:
                out.append(os.path.relpath(os.path.join(dp, f), side))
    diff = []
    for rel in sorted(set(out)):
        a, b = os.path.join(base, rel), os.path.join(head, rel)
        if not (os.path.isfile(a) and os.path.isfile(b)) or open(a, "rb").read() != open(b, "rb").read():
            diff.append(rel)
    return diff


def main():
    if len(sys.argv) != 3:
        print("Запуск: guard-facts.py <папка main> <папка PR>")
        return 2
    base, head = sys.argv[1], sys.argv[2]
    b, h = collect(base), collect(head)
    problems = 0
    for kind in PATTERNS:
        added = sorted(set(h[kind]) - set(b[kind]))
        removed = sorted(set(b[kind]) - set(h[kind]))
        if added or removed:
            problems += 1
            print(f"!! {kind}: изменения")
            for v in removed:
                print(f"   - убрано:    {v}   ({', '.join(sorted(b[kind][v]))})")
            for v in added:
                print(f"   + добавлено: {v}   ({', '.join(sorted(h[kind][v]))})")
    gh = changed_github(base, head)
    if gh:
        problems += 1
        print("!! Изменены проверки или публикация (.github):")
        for f in gh:
            print(f"   {f}")
    if problems:
        print()
        print("PR меняет реквизиты, цены или настройки публикации.")
        print("Если это сделано намеренно, слить его может только администратор (bypass rules).")
        return 1
    total = {k: len(v) for k, v in b.items()}
    print("OK: реквизиты, цены и .github не изменились.", ", ".join(f"{k}: {n}" for k, n in total.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
