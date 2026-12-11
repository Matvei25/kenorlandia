#!/usr/bin/env python3
"""
merge_kenorlandia.py
объединяет .md-файлы из ~/kenorlandia/{ru,en}/... в единые Кенорландия.md / Kenorlandia.md
исходные файлы НЕ удаляются и НЕ изменяются.
"""

from pathlib import Path
import re
import sys

HOME = Path.home()

# (исходная папка, имя выхода, финальный ватермарк)
TARGETS = [
    (HOME / "kenorlandia/ru/Кенорландия", "Кенорландия.md", "*Автор контента: Курлыка*"),
    (HOME / "kenorlandia/en/Kenorlandia", "Kenorlandia.md",  "*Content Author: Kurlyka*"),
]

WATERMARKS = [
    "*Автор файлов: Курлыка*",
    "*Автор словарей: Курлыка*",
    "*File author: Kurlyka*",
    "*Author of the files: Kurlyka*",        # ← добавил
    "*Author of the dictionaries: Kurlyka*",
]


def merge(src_dir: Path, out_name: str, final_wm: str, script_dir: Path) -> None:
    if not src_dir.exists():
        print(f"[skip] нет папки: {src_dir}")
        return

    md_files = sorted(p for p in src_dir.rglob("*.md") if p.is_file())
    if not md_files:
        print(f"[skip] нет .md в {src_dir}")
        return

    out_path = script_dir / out_name
    # страховка: никогда не писать поверх исходника
    for f in md_files:
        if f.resolve() == out_path.resolve():
            print(f"[abort] выходной файл совпадает с исходником: {out_path}")
            return

    parts = []
    for f in md_files:
        try:
            text = f.read_text(encoding="utf-8")
        except Exception as e:
            print(f"[warn] не прочитал {f}: {e}")
            continue

        # вырезаем все варианты ватермарков (вместе с окружающей пустой строкой)
        for wm in WATERMARKS:
            pat = re.compile(r"^\s*" + re.escape(wm) + r"\s*\n?", re.MULTILINE)
            text = pat.sub("", text)

        stripped = text.strip()
        if stripped:
            parts.append(stripped)

    if not parts:
        print(f"[skip] нечего объединять в {src_dir}")
        return

    merged = ("\n\n---\n\n".join(parts))
    merged += f"\n\n---\n\n{final_wm}\n"

    out_path.write_text(merged, encoding="utf-8")
    print(f"[ok] {out_path}  ({len(parts)} файлов)")


def main() -> int:
    script_dir = Path(__file__).resolve().parent

    # если передали 'ru' или 'en' — только эту папку; иначе обе
    if len(sys.argv) > 1:
        lang = sys.argv[1].lower()
        targets = [t for t in TARGETS if lang in str(t[0]).lower()]
        if not targets:
            print(f"неизвестный язык: {sys.argv[1]} (ожидается ru/en)")
            return 1
    else:
        targets = TARGETS

    for src, out, wm in targets:
        merge(src, out, wm, script_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
