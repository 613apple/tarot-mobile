import flet as ft
import os
import traceback
from pathlib import Path

BASE = Path(__file__).resolve().parent
APP_DIR = Path(os.getenv("FLET_APP_STORAGE_DATA", str(BASE)))
LOG = APP_DIR / "debug.log"

def log(msg):
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(str(msg) + "\n")
            f.flush()
    except Exception:
        pass

try:
    LOG.write_text("=== 诊断开始 ===\n", encoding="utf-8")
except Exception:
    pass

log("Step 1: 尝试 import app")
try:
    import app as app_module
    log("Step 1: import app 成功")
except BaseException as e:
    log(f"Step 1 失败: {type(e).__name__}: {e}")
    log(traceback.format_exc())
    app_module = None

log("Step 2: 检查模块属性")
if app_module is not None:
    for name in ["BASE", "DATA", "HISTORY", "THEMES", "load_json", "Deck"]:
        log(f"  有 {name}: {hasattr(app_module, name)}")

log("Step 3: 准备调用 app.main")
call_ok = False
call_err = None
if app_module is not None and hasattr(app_module, "main"):
    def wrapped_main(page):
        global call_ok, call_err
        log("Step 4: wrapped_main 被调用")
        try:
            log("Step 5: 开始执行 app.main")
            app_module.main(page)
            log("Step 5: app.main 执行完毕")
            call_ok = True
        except BaseException as e:
            call_err = f"{type(e).__name__}: {e}"
            log(f"Step 5 失败: {call_err}")
            log(traceback.format_exc())
            try:
                page.add(ft.Text(f"app.main 崩溃:\n{call_err}", color="#ff6666", selectable=True))
            except Exception:
                pass
else:
    def wrapped_main(page):
        page.add(ft.Text("app 无法 import", color="#ff6666"))


def main(page):
    page.title = "诊断"
    page.bgcolor = "#0f1419"
    page.scroll = ft.ScrollMode.AUTO
    wrapped_main(page)

    try:
        content = LOG.read_text(encoding="utf-8")
    except Exception as e:
        content = f"读日志失败: {e}"

    page.add(ft.Container(height=20))
    page.add(ft.Text("====== 诊断日志 ======", color="#d4af6a", size=14))
    page.add(ft.Text(content, selectable=True, size=11, color="#e8e0d0"))


if __name__ == "__main__":
    ft.app(main)