import flet as ft
import os
from pathlib import Path

BASE = Path(__file__).resolve().parent
APP_DIR = Path(os.getenv("FLET_APP_STORAGE_DATA", str(BASE)))


def main(page: ft.Page):
    page.title = "诊断"
    page.bgcolor = "#0f1419"
    page.scroll = ft.ScrollMode.AUTO

    lines = []
    lines.append(f"BASE = {BASE}")
    lines.append(f"APP_DIR = {APP_DIR}")
    lines.append(f"STORAGE_ENV = {os.getenv('FLET_APP_STORAGE_DATA')}")
    lines.append("")
    lines.append("=== BASE 目录内容 ===")
    try:
        for f in sorted(BASE.iterdir()):
            kind = "dir" if f.is_dir() else f"{f.stat().st_size}b"
            lines.append(f"  {f.name}  ({kind})")
    except Exception as e:
        lines.append(f"  ERR: {e}")

    lines.append("")
    lines.append("=== BASE/data 目录内容 ===")
    try:
        d = BASE / "data"
        if d.exists():
            for f in sorted(d.iterdir()):
                lines.append(f"  {f.name}")
        else:
            lines.append("  (不存在)")
    except Exception as e:
        lines.append(f"  ERR: {e}")

    lines.append("")
    lines.append("=== APP_DIR 目录内容 ===")
    try:
        for f in sorted(APP_DIR.iterdir()):
            lines.append(f"  {f.name}")
    except Exception as e:
        lines.append(f"  ERR: {e}")

    for line in lines:
        page.add(ft.Text(line, color="#d4af6a", size=12, selectable=True))


if __name__ == "__main__":
    ft.app(main)