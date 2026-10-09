import flet as ft

def main(page: ft.Page):
    page.title = "测试"
    page.bgcolor = "#0f1419"
    page.add(
        ft.Text("Hello Flet!", color="#d4af6a", size=32),
        ft.Text("如果能看到这段文字，说明 Flet 没问题", color="#e8e0d0", size=16),
    )

if __name__ == "__main__":
    ft.app(main)