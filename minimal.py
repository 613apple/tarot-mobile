import flet as ft
import os
import traceback
from pathlib import Path
from datetime import datetime

BASE = Path(__file__).resolve().parent
APP_DIR = Path(os.getenv("FLET_APP_STORAGE_DATA", str(BASE)))
LOG = APP_DIR / "debug.log"


def log(msg):
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}\n")
            f.flush()
    except Exception:
        pass


def main(page):
    page.title = "诊断"
    page.bgcolor = "#0f1419"
    page.scroll = ft.ScrollMode.AUTO

    # 关键逻辑：如果日志已经存在，说明上次崩了 → 直接显示日志
    if LOG.exists() and LOG.stat().st_size > 0:
        page.add(ft.Text("========== 上次运行日志 ==========", color="#d4af6a", size=14))
        try:
            content = LOG.read_text(encoding="utf-8")
        except Exception as e:
            content = f"读日志失败: {e}"
        page.add(ft.Text(content, selectable=True, size=10, color="#e8e0d0"))
        page.add(ft.Text("如需重新诊断：设置→应用→清除数据", color="#888", size=10))
        return

    # 首次运行：清空日志，开始诊断
    try:
        LOG.write_text("", encoding="utf-8")
    except Exception:
        pass

    log("========== 诊断开始 ==========")
    log(f"BASE = {BASE}")
    log(f"APP_DIR = {APP_DIR}")

    log(">>> Step 1: import app")
    try:
        import app as app_module
        log("<<< Step 1 OK")
    except BaseException as e:
        log(f"!!! Step 1 失败: {type(e).__name__}: {e}")
        log(traceback.format_exc())
        app_module = None

    if app_module is not None:
        log(">>> Step 2: 访问 THEMES")
        try:
            log(f"    THEMES keys = {list(app_module.THEMES.keys())}")
            log("<<< Step 2 OK")
        except BaseException as e:
            log(f"!!! Step 2 失败: {type(e).__name__}: {e}")

        log(">>> Step 3: 读取 spreads.json")
        try:
            import json
            data = json.loads((app_module.DATA / "spreads.json").read_text(encoding="utf-8"))
            log(f"    spreads = {len(data['spreads'])} 个")
            log("<<< Step 3 OK")
        except BaseException as e:
            log(f"!!! Step 3 失败: {type(e).__name__}: {e}")

        log(">>> Step 4: 调用 app.main（这一步最容易崩）")
        try:
            app_module.main(page)
            log("<<< Step 4 OK，app.main 执行完毕")
        except BaseException as e:
            log(f"!!! Step 4 失败: {type(e).__name__}: {e}")
            log(traceback.format_exc())

    log("========== 诊断结束 ==========")

    # 显示日志（如果能走到这里，说明没崩）
    try:
        page.controls.clear()
        page.add(ft.Text("诊断完成", color="#d4af6a", size=16))
        content = LOG.read_text(encoding="utf-8")
        page.add(ft.Text(content, selectable=True, size=10, color="#e8e0d0"))
    except Exception:
        pass


if __name__ == "__main__":
    ft.app(main)