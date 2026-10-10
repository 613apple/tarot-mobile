import flet as ft
import random
import json
import asyncio
import zipfile
import os
import shutil
from pathlib import Path
from datetime import datetime

# 脚本所在目录（打包后是 APK 内部资源目录，桌面时是项目目录）
BASE = Path(__file__).resolve().parent
# 可写数据目录：打包后是系统分配的沙箱目录，桌面时就是项目目录
APP_DIR = Path(os.getenv("FLET_APP_STORAGE_DATA", str(BASE)))
DATA = APP_DIR / "data"
HISTORY = APP_DIR / "history"
BACKUPS = APP_DIR / "backups"


def ensure_data_dirs():
    """首次启动：确保可写目录存在；打包环境下首次启动时从 APK 内复制牌库。"""
    DATA.mkdir(parents=True, exist_ok=True)
    HISTORY.mkdir(parents=True, exist_ok=True)
    BACKUPS.mkdir(parents=True, exist_ok=True)
    src = BASE / "data"
    if src.resolve() == DATA.resolve():
        return  # 桌面模式，无需复制
    if not any(DATA.glob("*.json")) and src.exists():
        for f in src.glob("*.json"):
            shutil.copy2(f, DATA / f.name)

THEMES = {
    "night_gold": {
        "name": "深夜金",
        "bg": "#0f1419", "surface": "#1a1f2a", "surface_hi": "#232a38",
        "gold": "#d4af6a", "gold_dim": "#8a7440",
        "text": "#e8e0d0", "text_dim": "#8a8a7a",
        "blue": "#7aa8d8", "border": "#2a3040",
    },
    "purple": {
        "name": "暮色深紫",
        "bg": "#18131e", "surface": "#251d2e", "surface_hi": "#352a40",
        "gold": "#c49fd4", "gold_dim": "#7a6388",
        "text": "#e8e0ee", "text_dim": "#9a8fa3",
        "blue": "#9aa4c8", "border": "#3a3044",
    },
    "light_gray": {
        "name": "素雅浅灰",
        "bg": "#eeecf2", "surface": "#f8f6fb", "surface_hi": "#e4e0ea",
        "gold": "#7a6a94", "gold_dim": "#b5a8c4",
        "text": "#3a3444", "text_dim": "#8a8395",
        "blue": "#6a80a8", "border": "#d4d0dc",
    },
    "night_pink": {
        "name": "夜蓝金粉",
        "bg": "#161c38", "surface": "#202747", "surface_hi": "#303d66",
        "gold": "#f0c0c0", "gold_dim": "#a8899a",
        "text": "#e8e8f0", "text_dim": "#9a9bb0",
        "blue": "#a8b4d8", "border": "#3a4060",
    },
    "warm_yellow": {
        "name": "浅黄暖阳",
        "bg": "#faf5e8", "surface": "#fffbf0", "surface_hi": "#f0e8d0",
        "gold": "#b8944a", "gold_dim": "#d4b478",
        "text": "#3a3020", "text_dim": "#8a7a5a",
        "blue": "#7a96a8", "border": "#e0d4b8",
    },
}

BG = THEMES["night_gold"]["bg"]
SURFACE = THEMES["night_gold"]["surface"]
SURFACE_HI = THEMES["night_gold"]["surface_hi"]
GOLD = THEMES["night_gold"]["gold"]
GOLD_DIM = THEMES["night_gold"]["gold_dim"]
TEXT = THEMES["night_gold"]["text"]
TEXT_DIM = THEMES["night_gold"]["text_dim"]
BLUE = THEMES["night_gold"]["blue"]
BORDER = THEMES["night_gold"]["border"]


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


class Deck:
    def __init__(self, cards):
        self.all_cards = list(cards)
        self.pool = []
        self.discard = []

    def shuffle(self):
        self.pool = list(self.all_cards)
        random.shuffle(self.pool)
        self.discard = []

    def draw_at(self, index):
        if index >= len(self.pool):
            return None
        card = self.pool.pop(index)
        item = {"card": card, "reversed": random.random() < 0.5}
        self.discard.append(item)
        return item


def main(page: ft.Page):
    ensure_data_dirs()
    settings_path = APP_DIR / "settings.json"
    try:
        theme_key = json.loads(settings_path.read_text(encoding="utf-8")).get("theme", "night_gold")
    except Exception:
        theme_key = "night_gold"
    if theme_key not in THEMES:
        theme_key = "night_gold"
    th = THEMES[theme_key]

    BG = th["bg"]; SURFACE = th["surface"]; SURFACE_HI = th["surface_hi"]
    GOLD = th["gold"]; GOLD_DIM = th["gold_dim"]
    TEXT = th["text"]; TEXT_DIM = th["text_dim"]
    BLUE = th["blue"]; BORDER = th["border"]

    page.title = "抽卡器"
    page.bgcolor = BG
    page.padding = ft.padding.only(top=48, left=16, right=16, bottom=8)
    page.theme_mode = ft.ThemeMode.DARK
    page.window.width = 440
    page.window.height = 900


    spreads = load_json(DATA / "spreads.json")["spreads"]
    notes_path = DATA / "notes.json"
    try:
        notes_data = json.loads(notes_path.read_text(encoding="utf-8")) if notes_path.exists() else {}
    except Exception:
        notes_data = {}

    def save_notes():
        notes_path.write_text(json.dumps(notes_data, ensure_ascii=False, indent=2), encoding="utf-8")

    # ====================================================
    # 塔罗页
    # ====================================================
    state = {
        "deck": None, "spread": None,
        "slots": [], "slot_ui": [],
        "rounds_used": 0, "max_rounds": 5,
        "last_record_file": None,
        "viewing_idx": None,
        "current_deck": "tarot",
    }

    def note_key(card_id):
        return f"{state.get('current_deck', 'tarot')}:{card_id}"
        # ---- 卡组筛选 ----
    filter_state = {
        "major": True, "wands": True, "cups": True,
        "swords": True, "pentacles": True,
    }
    filter_labels = [
        ("major", "大阿卡纳"), ("wands", "权杖"),
        ("cups", "圣杯"), ("swords", "宝剑"), ("pentacles", "星币"),
    ]
    filter_row = ft.Row(spacing=6, wrap=True, run_spacing=6)

    def rebuild_filter_chips():
        filter_row.controls.clear()
        for key, label in filter_labels:
            sel = filter_state[key]
            filter_row.controls.append(
                ft.Container(
                    content=ft.Text(label, color=BG if sel else TEXT_DIM, size=11),
                    bgcolor=GOLD if sel else SURFACE,
                    border=ft.border.all(1, BORDER),
                    border_radius=14,
                    padding=ft.padding.symmetric(horizontal=12, vertical=6),
                    on_click=(lambda e, k=key: toggle_filter(k)),
                    ink=True,
                )
            )

    def toggle_filter(key):
        if filter_state[key] and sum(1 for v in filter_state.values() if v) == 1:
            return
        filter_state[key] = not filter_state[key]
        rebuild_filter_chips()
        page.update()

    def filter_cards(cards):
        out = []
        for c in cards:
            if c.get("arcana") == "major" and filter_state["major"]:
                out.append(c)
            elif c.get("arcana") == "minor" and filter_state.get(c.get("suit")):
                out.append(c)
        return out

    rebuild_filter_chips()

    def on_deck_change():
        filter_row.visible = (deck_dd.value == "tarot")
        page.update()

    question = ft.TextField(
        hint_text="写下你的问题……",
        bgcolor=SURFACE, border_color=BORDER, focused_border_color=GOLD,
        color=TEXT, hint_style=ft.TextStyle(color=TEXT_DIM, size=14),
        border_radius=10, text_size=14, height=48,
    )
    deck_dd = ft.Dropdown(
        options=[ft.dropdown.Option("tarot", "塔罗"),
                 ft.dropdown.Option("lenormand", "雷诺曼"),
                 ft.dropdown.Option("oracle_energy", "能量神谕卡")],
        value="tarot", bgcolor=SURFACE, border_color=BORDER,
        color=TEXT, border_radius=10, text_size=13, width=120,
        content_padding=ft.padding.symmetric(horizontal=12, vertical=8),
        on_change=lambda e: on_deck_change(),
    )
    mode_dd = ft.Dropdown(
        options=[ft.dropdown.Option("self", "自己抽牌"),
                 ft.dropdown.Option("connection", "连接对象")],
        value="self", bgcolor=SURFACE, border_color=BORDER,
        color=TEXT, border_radius=10, text_size=13, width=160,
    )
    spread_dd = ft.Dropdown(
        options=[ft.dropdown.Option(s["id"], s["name"]) for s in spreads],
        value=spreads[0]["id"], bgcolor=SURFACE, border_color=BORDER,
        color=TEXT, border_radius=10, text_size=13, width=220,
    )
    status_text = ft.Text("点「开始 / 洗牌」开始一局。", color=BLUE, size=12)
    spread_row = ft.Row(alignment=ft.MainAxisAlignment.CENTER,
                        spacing=10, wrap=True, run_spacing=10)
    back_grid = ft.Row(alignment=ft.MainAxisAlignment.START,
                       spacing=6, wrap=True, run_spacing=6)

    note_title = ft.Text("—", color=GOLD, size=15, weight=ft.FontWeight.BOLD)
    note_body = ft.Text("", color=TEXT, size=13, selectable=True)

    my_note = ft.TextField(
        hint_text="我的解读……（自动保存）", multiline=True, min_lines=2, max_lines=4,
        bgcolor=SURFACE, border_color=BORDER, focused_border_color=GOLD,
        color=TEXT, hint_style=ft.TextStyle(color=TEXT_DIM, size=13),
        border_radius=10, text_size=13,
    )
    reverse_btn = ft.TextButton(
        "⇄ 反转此牌",
        on_click=lambda e: do_reverse(),
        style=ft.ButtonStyle(color=BLUE),
        visible=False,
    )
    card_note_field = ft.TextField(
        hint_text="我的批注（这张牌，自动保存）……",
        multiline=True, min_lines=2, max_lines=4,
        bgcolor=SURFACE, border_color=BORDER, focused_border_color=BLUE,
        color=TEXT, hint_style=ft.TextStyle(color=TEXT_DIM, size=13),
        border_radius=10, text_size=13,
    )

    def make_empty_slot(pos_label):
        box = ft.Container(
            width=96, height=156,
            border=ft.border.all(2, BORDER),
            border_radius=10,
            alignment=ft.alignment.center,
        )
        col = ft.Column(
            [ft.Text(pos_label, color=BLUE, size=11), box],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=4,
        )
        return col, box

    def fill_slot(box, item):
        card = item["card"]
        rev = item["reversed"]
        info = card["reversed"] if rev else card["upright"]
        name = card["name"] + ("（逆）" if rev else "")
        box.bgcolor = SURFACE
        box.border = ft.border.all(2, GOLD)
        box.content = ft.Column(
            [
                ft.Text(name, color=GOLD, size=12, weight=ft.FontWeight.BOLD,
                        text_align=ft.TextAlign.CENTER),
                ft.Text(info.get("keywords", ""), color=TEXT_DIM, size=9,
                        text_align=ft.TextAlign.CENTER),
            ],
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=4, tight=True,
        )
    def fade_in_widget(widget):
        """淡入效果：直接用 Flet 的声明式动画，不用 async。"""
        widget.opacity = 0
        widget.animate_opacity = ft.Animation(250, ft.AnimationCurve.EASE_OUT)
        widget.opacity = 1

    def reset_slot(box):
        box.bgcolor = None
        box.border = ft.border.all(2, BORDER)
        box.content = None

    def all_full():
        return len(state["slots"]) > 0 and all(x is not None for x in state["slots"])

    def update_status():
        if not state["deck"]:
            return
        left = state["max_rounds"] - state["rounds_used"]
        msg = f"剩余抽牌次数：{left} / {state['max_rounds']}　牌堆剩余：{len(state['deck'].pool)} 张"
        if all_full():
            msg += "　✔ 可下一轮" if left > 0 else "　✔ 已完成"
        status_text.value = msg
        page.update()

    def show_note(idx, item):
        card = item["card"]
        rev = item["reversed"]
        info = card["reversed"] if rev else card["upright"]
        pos = state["spread"]["positions"][idx]
        tag = "逆位" if rev else "正位"
        note_title.value = f"{pos} · {card['name']}（{tag}）"
        note_body.value = f"关键词：{info.get('keywords','')}\n\n{info.get('text','')}"
        load_note_for_viewing()
        page.update()

    def render_spread():
        spread_row.controls.clear()
        state["slot_ui"] = []
        state["slots"] = [None] * len(state["spread"]["positions"])
        for i, pos in enumerate(state["spread"]["positions"]):
            col, box = make_empty_slot(pos)
            box.on_click = (lambda e, idx=i: on_slot_click(idx))
            state["slot_ui"].append(box)
            spread_row.controls.append(col)

    def render_backs():
        back_grid.controls.clear()
        if not state["deck"]:
            return
        for i in range(len(state["deck"].pool)):
            b = ft.Container(
                width=44, height=64,
                bgcolor=SURFACE_HI,
                border=ft.border.all(1, BORDER),
                border_radius=6,
                alignment=ft.alignment.center,
                content=ft.Text("?", color=GOLD_DIM, size=16, weight=ft.FontWeight.BOLD),
                on_click=(lambda e, idx=i: on_back_click(idx)),
                ink=True,
            )
            back_grid.controls.append(b)

    def on_back_click(index):
        if not state["deck"]:
            return
        if state["rounds_used"] >= state["max_rounds"]:
            status_text.value = f"本局已抽满 {state['max_rounds']} 次，请重新洗牌。"
            page.update(); return
        if all_full():
            status_text.value = "本轮已满，点「下一轮」继续。"
            page.update(); return
        empty_count = sum(1 for x in state["slots"] if x is None)
        if len(state["deck"].pool) < empty_count:
            status_text.value = "牌堆剩余不足以填满本轮，请重新洗牌。"
            page.update(); return
        item = state["deck"].draw_at(index)
        if item is None:
            return
        idx = next(i for i, x in enumerate(state["slots"]) if x is None)
        state["slots"][idx] = item
        fill_slot(state["slot_ui"][idx], item)
        fade_in_widget(state["slot_ui"][idx])
        state["viewing_idx"] = idx
        show_note(idx, item)
        reverse_btn.visible = True
        page.update()
        render_backs()
        if all_full():
            state["rounds_used"] += 1
            auto_save_round()
        update_status()

    def on_slot_click(idx):
        item = state["slots"][idx]
        if item:
            state["viewing_idx"] = idx
            show_note(idx, item)
            reverse_btn.visible = True
            page.update()

    def start_session(e=None):
        try:
            if deck_dd.value == "tarot":
                data = load_json(DATA / "tarot.json")
                cards = list(data["cards"])
                import glob as _glob
                for f in sorted(_glob.glob(str(DATA / "tarot_minor_*.json"))):
                    cards += load_json(Path(f))["cards"]
                cards = filter_cards(cards)
                filter_row.visible = True
            elif deck_dd.value == "lenormand":
                data = load_json(DATA / "lenormand.json")
                cards = list(data["cards"])
                filter_row.visible = False
            elif deck_dd.value == "oracle_energy":
                data = load_json(DATA / "oracle_energy.json")
                cards = list(data["cards"])
                filter_row.visible = False
            else:
                cards = []
                filter_row.visible = False
        except Exception as ex:
            status_text.value = f"读取牌库失败：{ex}"
            page.update(); return
        if not cards:
            status_text.value = "没有可用牌组。"
            page.update(); return
        deck = Deck(cards); deck.shuffle()
        state["deck"] = deck
        state["rounds_used"] = 0
        state["last_record_file"] = None
        state["current_deck"] = deck_dd.value
        state["spread"] = next(s for s in spreads if s["id"] == spread_dd.value)
        render_spread(); render_backs()
        note_title.value = "—"; note_body.value = ""
        my_note.value = ""
        state["viewing_idx"] = None
        reverse_btn.visible = False
        card_note_field.value = ""
        update_status()

    def next_round(e=None):
        if not all_full():
            status_text.value = "本轮还未抽满。"
            page.update(); return
        if state["rounds_used"] >= state["max_rounds"]:
            status_text.value = "本局已抽满，请重新洗牌。"
            page.update(); return
        state["slots"] = [None] * len(state["spread"]["positions"])
        state["last_record_file"] = None
        for b in state["slot_ui"]:
            reset_slot(b)
        note_title.value = "—"; note_body.value = ""
        my_note.value = ""
        state["viewing_idx"] = None
        reverse_btn.visible = False
        card_note_field.value = ""
        update_status()
    def _build_record():
        cards = []
        for i, s in enumerate(state["slots"]):
            if s:
                c = s["card"]
                info = c["reversed"] if s["reversed"] else c["upright"]
                cards.append({
                    "position": state["spread"]["positions"][i],
                    "name": c["name"], "reversed": s["reversed"],
                    "keywords": info.get("keywords", ""),
                })
        return {
            "time": datetime.now().isoformat(timespec="seconds"),
            "question": question.value or "",
            "mode": mode_dd.value,
            "spread_name": state["spread"]["name"],
            "cards": cards, "note": my_note.value or "",
        }

    def _write_record_files(record, path):
        path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
        lines = [
            "# 抽卡记录", "",
            f"- 时间：{record['time']}",
            f"- 问题：{record['question'] or '（未填写）'}",
            f"- 模式：{'连接对象' if record['mode']=='connection' else '自己'}",
            f"- 牌阵：{record['spread_name']}", "",
            "## 牌面", "",
        ]
        for c in record["cards"]:
            tag = "逆位" if c["reversed"] else "正位"
            lines.append(f"- **{c['position']}**：{c['name']}（{tag}） — {c['keywords']}")
        lines += ["", "## 我的解读", "", record["note"] or "（空）"]
        path.with_suffix(".md").write_text("\n".join(lines), encoding="utf-8")

    def auto_save_round():
        """抽满一轮时自动存一条新记录。"""
        if not any(state["slots"]):
            return
        HISTORY.mkdir(exist_ok=True)
        record = _build_record()
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        p = HISTORY / f"{ts}.json"
        _write_record_files(record, p)
        state["last_record_file"] = p
        status_text.value = f"已自动保存 · {p.name}"
        page.update()
    def update_saved_record_for_current():
        p = state.get("last_record_file")
        if not p or not p.exists():
            return
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            new_cards = []
            for i, s in enumerate(state["slots"]):
                if s:
                    c = s["card"]
                    info = c["reversed"] if s["reversed"] else c["upright"]
                    new_cards.append({
                        "position": state["spread"]["positions"][i],
                        "name": c["name"], "reversed": s["reversed"],
                        "keywords": info.get("keywords", ""),
                    })
            data["cards"] = new_cards
            _write_record_files(data, p)
        except Exception:
            pass

    def do_reverse():
        idx = state.get("viewing_idx")
        if idx is None or idx >= len(state["slots"]):
            return
        item = state["slots"][idx]
        if not item:
            return
        item["reversed"] = not item["reversed"]
        fill_slot(state["slot_ui"][idx], item)
        show_note(idx, item)
        update_saved_record_for_current()
        page.update()
    def load_note_for_viewing():
        idx = state.get("viewing_idx")
        if idx is None or idx >= len(state["slots"]):
            card_note_field.value = ""
            return
        item = state["slots"][idx]
        if not item:
            card_note_field.value = ""
            return
        card_note_field.value = notes_data.get(note_key(item["card"]["id"]), "")

    def on_card_note_change(e=None):
        idx = state.get("viewing_idx")
        if idx is None or idx >= len(state["slots"]):
            return
        item = state["slots"][idx]
        if not item:
            return
        key = note_key(item["card"]["id"])
        text = card_note_field.value or ""
        if text.strip():
            notes_data[key] = text
        else:
            notes_data.pop(key, None)
        save_notes()
    card_note_field.on_change = on_card_note_change

    def update_current_note(e=None):
        """解读输入变化时，更新当前这条记录。"""
        p = state.get("last_record_file")
        if not p or not p.exists():
            return
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            data["note"] = my_note.value or ""
            _write_record_files(data, p)
        except Exception:
            pass

    def go_history(e=None):
        page.navigation_bar.selected_index = 3
        on_nav_change(type("E", (), {"control": page.navigation_bar})())
        page.update()

    my_note.on_change = update_current_note

    start_btn = ft.FilledButton("开始 / 洗牌", on_click=start_session,
                                height=48,
                                style=ft.ButtonStyle(bgcolor=GOLD, color=BG))
    next_btn = ft.OutlinedButton("下一轮", on_click=next_round,
                                 style=ft.ButtonStyle(color=GOLD, side=ft.BorderSide(1, GOLD_DIM)))
    export_btn = ft.OutlinedButton("查看历史", on_click=go_history,
                                   style=ft.ButtonStyle(color=TEXT, side=ft.BorderSide(1, BORDER)))

    tarot_page = ft.Column(
        [
            question,
            ft.Row([deck_dd, mode_dd], spacing=8),
            spread_dd,
            filter_row,
            ft.Row([start_btn], alignment=ft.MainAxisAlignment.CENTER),
            status_text,
            spread_row,
            ft.Container(
                content=ft.Column([note_title, note_body, reverse_btn], spacing=4, tight=True),
                bgcolor=SURFACE, border_radius=10, padding=16,
            ),
            ft.Text("我的批注（这张牌 · 长期保存）", color=TEXT_DIM, size=11),
            card_note_field,
            ft.Text("我的解读（这一轮）", color=TEXT_DIM, size=11),
            my_note,
            ft.Text("牌堆（点哪张抽哪张）", color=TEXT_DIM, size=11),
            back_grid,
            ft.Row([next_btn, export_btn], spacing=8,
                   alignment=ft.MainAxisAlignment.CENTER),
            ft.Container(height=20),
        ],
        spacing=16, scroll=ft.ScrollMode.AUTO, expand=True, visible=True,
    )

    # ====================================================
    # 骰子页
    # ====================================================
    astro_data = load_json(DATA / "dice_astro.json")["signs"]
    num_data = load_json(DATA / "dice_number.json")["numbers"]
    COLOR_DATA = {
        "红": {"hex": "#c84a4a", "keywords": "热情 / 行动 / 生命力 / 冲动", "text": "此刻需要点燃。用你的热血推动事情，但小心烧过头。"},
        "棕": {"hex": "#8a6a4a", "keywords": "稳定 / 务实 / 根基 / 土地", "text": "扎稳脚，回到基本。眼下的问题需要用实际的方式解决。"},
        "橙": {"hex": "#d88a3a", "keywords": "创意 / 活力 / 社交 / 欢愉", "text": "让自己亮起来，和人互动。此刻的快乐不是浪费，是燃料。"},
        "黄": {"hex": "#d4c04a", "keywords": "理性 / 思考 / 光明 / 希望", "text": "用脑子理清。此刻适合学习、规划、看清一件事的全貌。"},
        "绿": {"hex": "#5a9a5a", "keywords": "生长 / 疗愈 / 平衡 / 机会", "text": "事情正在生长。保持耐心，让它自然长成它该有的样子。"},
        "青": {"hex": "#4ab8b8", "keywords": "清澈 / 沟通 / 更新 / 冷静", "text": "把话说清，把情绪滤掉。此刻需要透明和真实。"},
        "白": {"hex": "#e8e8e8", "keywords": "纯净 / 空白 / 开始 / 净化", "text": "回到零。放下既有的判断，从一张白纸重新看这件事。"},
        "黑": {"hex": "#2a2a2a", "keywords": "隐藏 / 保护 / 结束 / 潜藏", "text": "有些东西还在暗处。不必急着揭晓，先守好自己。"},
        "蓝": {"hex": "#4a7ac8", "keywords": "平静 / 信任 / 深度 / 沟通", "text": "深呼吸。用安静的方式处理，比用力更有效。"},
        "紫": {"hex": "#8a5ac8", "keywords": "灵性 / 直觉 / 转化 / 尊贵", "text": "相信那个说不清的感觉。此刻你连接着更深的东西。"},
    }

    dice_state = {"tab": "astro", "count": 1, "results": [], "astro_sign": None, "color": None}

    astro_name = ft.Text("", color=GOLD, size=22, weight=ft.FontWeight.BOLD,
                         text_align=ft.TextAlign.CENTER)
    astro_kw = ft.Text("", color=BLUE, size=13, text_align=ft.TextAlign.CENTER)
    astro_text = ft.Text("", color=TEXT, size=13, text_align=ft.TextAlign.CENTER)

    num_results_row = ft.Row(alignment=ft.MainAxisAlignment.CENTER, spacing=10, wrap=True)
    num_total = ft.Text("", color=GOLD, size=16, weight=ft.FontWeight.BOLD)
    num_notes = ft.Text("", color=TEXT, size=12, selectable=True)

    count_buttons = ft.Row(alignment=ft.MainAxisAlignment.CENTER, spacing=6,
                           wrap=True, run_spacing=6)
    astro_box = ft.Container(
        content=ft.Column([astro_name, astro_kw, ft.Container(height=8), astro_text],
                          horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                          spacing=6, tight=True),
        bgcolor=SURFACE, border=ft.border.all(2, GOLD_DIM),
        border_radius=16, padding=20, width=300, height=240,
        alignment=ft.alignment.center,
    )
    color_swatch = ft.Container(
        width=100, height=100, border_radius=50,
        bgcolor=SURFACE_HI, border=ft.border.all(2, GOLD_DIM),
        alignment=ft.alignment.center,
        content=ft.Text("?", color=GOLD_DIM, size=32, weight=ft.FontWeight.BOLD),
    )
    color_name = ft.Text("", color=GOLD, size=22, weight=ft.FontWeight.BOLD,
                         text_align=ft.TextAlign.CENTER)
    color_kw = ft.Text("", color=BLUE, size=13, text_align=ft.TextAlign.CENTER)
    color_desc = ft.Text("", color=TEXT, size=13, text_align=ft.TextAlign.CENTER)

    color_box = ft.Container(
        content=ft.Column([color_swatch, color_name, color_kw, color_desc],
                          horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                          spacing=8, tight=True),
        bgcolor=SURFACE, border=ft.border.all(2, GOLD_DIM),
        border_radius=16, padding=20, width=300, height=240,
        alignment=ft.alignment.center, visible=False,
    )
    num_box = ft.Container(
        content=ft.Column([num_results_row, num_total],
                          horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                          spacing=10, tight=True),
        bgcolor=SURFACE, border=ft.border.all(2, GOLD_DIM),
        border_radius=16, padding=20, width=300, height=240,
        alignment=ft.alignment.center,
    )

    def update_dice_view():
        tab = dice_state["tab"]
        astro_box.visible = (tab == "astro")
        astro_text.visible = (tab == "astro")
        num_box.visible = (tab == "num")
        num_notes.visible = (tab == "num")
        count_buttons.visible = (tab == "num")
        color_box.visible = (tab == "color")
        tab_astro_btn.style = ft.ButtonStyle(
            bgcolor=GOLD if tab == "astro" else SURFACE,
            color=BG if tab == "astro" else TEXT_DIM)
        tab_num_btn.style = ft.ButtonStyle(
            bgcolor=GOLD if tab == "num" else SURFACE,
            color=BG if tab == "num" else TEXT_DIM)
        tab_color_btn.style = ft.ButtonStyle(
            bgcolor=GOLD if tab == "color" else SURFACE,
            color=BG if tab == "color" else TEXT_DIM)
        page.update()

    def roll_astro(e=None):
        s = random.choice(astro_data)
        dice_state["astro_sign"] = s
        astro_name.value = s["name"]
        astro_kw.value = s["keywords"]
        astro_text.value = s["text"]
        update_dice_view()

    def roll_number(e=None):
        n = dice_state["count"]
        rolls = [random.randint(1, 6) for _ in range(n)]
        dice_state["results"] = rolls
        num_results_row.controls.clear()
        for r in rolls:
            num_results_row.controls.append(
                ft.Container(
                    width=52, height=52,
                    bgcolor=SURFACE_HI, border=ft.border.all(2, GOLD),
                    border_radius=10, alignment=ft.alignment.center,
                    content=ft.Text(str(r), color=GOLD, size=22,
                                    weight=ft.FontWeight.BOLD),
                )
            )
        total = sum(rolls)
        num_total.value = f"总点数：{total}"
        uniq = sorted(set(rolls))
        parts = []
        for u in uniq:
            info = num_data.get(str(u))
            if info:
                parts.append(f"【{u}】{info['keywords']}\n{info['text']}")
        num_notes.value = "\n\n".join(parts)
        update_dice_view()

    def roll_color(e=None):
        name = random.choice(list(COLOR_DATA.keys()))
        info = COLOR_DATA[name]
        dice_state["color"] = name
        color_swatch.bgcolor = info["hex"]
        color_swatch.border = ft.border.all(3, GOLD)
        color_swatch.content = None
        color_name.value = name
        color_kw.value = info["keywords"]
        color_desc.value = info["text"]
        update_dice_view()
    def set_count(n):
        dice_state["count"] = n
        rebuild_count_buttons()
        page.update()

    def rebuild_count_buttons():
        count_buttons.controls.clear()
        for i in range(1, 11):
            sel = (i == dice_state["count"])
            count_buttons.controls.append(
                ft.Container(
                    content=ft.Text(str(i), color=BG if sel else TEXT_DIM,
                                    size=14, weight=ft.FontWeight.BOLD),
                    width=42, height=42, border_radius=8,
                    bgcolor=GOLD if sel else SURFACE,
                    border=ft.border.all(1, BORDER),
                    alignment=ft.alignment.center,
                    on_click=(lambda e, n=i: set_count(n)),
                    ink=True,
                )
            )

    def switch_dice(tab):
        dice_state["tab"] = tab
        update_dice_view()

    tab_astro_btn = ft.Button("星座骰", on_click=lambda e: switch_dice("astro"),
                              style=ft.ButtonStyle(bgcolor=GOLD, color=BG))
    tab_num_btn = ft.Button("数字骰", on_click=lambda e: switch_dice("num"),
                            style=ft.ButtonStyle(bgcolor=SURFACE, color=TEXT_DIM))
    tab_color_btn = ft.Button("颜色骰", on_click=lambda e: switch_dice("color"),
                             style=ft.ButtonStyle(bgcolor=SURFACE, color=TEXT_DIM))

    rebuild_count_buttons()

    dice_page = ft.Column(
        [
            ft.Row([tab_astro_btn, tab_num_btn, tab_color_btn],
                   alignment=ft.MainAxisAlignment.CENTER, spacing=8),
            ft.Container(height=10),
            ft.Row([astro_box, num_box, color_box],
                   alignment=ft.MainAxisAlignment.CENTER),
            ft.Container(height=6),
            num_notes,
            ft.Container(height=6),
            count_buttons,
            ft.Container(height=10),
            ft.Row([
                ft.FilledButton("掷骰", on_click=lambda e: do_roll(),
                                style=ft.ButtonStyle(bgcolor=GOLD, color=BG)),
            ], alignment=ft.MainAxisAlignment.CENTER),
            ft.Container(height=20),
        ],
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        spacing=16, scroll=ft.ScrollMode.AUTO, expand=True, visible=False,
    )
    update_dice_view()
    def do_roll(e=None):
        t = dice_state["tab"]
        if t == "astro":
            roll_astro()
        elif t == "num":
            roll_number()
        else:
            roll_color()

    # ====================================================
    # 字卡页
    # ====================================================
    words_path = DATA / "words.json"
    try:
        words_data = load_json(words_path)
    except Exception:
        words_data = {"name": "字卡", "words": []}
        save_json(words_path, words_data)

    word_state = {"drawn": [], "editing": None, "list_open": False}

    new_word = ft.TextField(
        hint_text="添加字卡……（可多行粘贴，每行一张）",
        bgcolor=SURFACE, border_color=BORDER,
        focused_border_color=GOLD, color=TEXT,
        hint_style=ft.TextStyle(color=TEXT_DIM, size=13),
        border_radius=10, text_size=13, expand=True,
        multiline=True, min_lines=1, max_lines=6,
    )

    add_btn = ft.FilledButton("添加", on_click=lambda e: submit_word(),
                              style=ft.ButtonStyle(bgcolor=GOLD, color=BG))
    cancel_edit_btn = ft.TextButton("取消", on_click=lambda e: cancel_edit(),
                                    style=ft.ButtonStyle(color=BLUE), visible=False)
    edit_hint = ft.Text("", color=BLUE, size=11, visible=False)

    drawn_row = ft.Row(alignment=ft.MainAxisAlignment.CENTER,
                       spacing=10, wrap=True, run_spacing=10)
    word_list_col = ft.Column(spacing=6)
    word_list_container = ft.Container(content=word_list_col, visible=False)
    manage_btn = ft.TextButton("", on_click=lambda e: toggle_word_list(),
                               style=ft.ButtonStyle(color=GOLD))

    def refresh_word_list():
        word_list_col.controls.clear()
        for w in words_data["words"]:
            word_list_col.controls.append(
                ft.Container(
                    content=ft.Row([
                        ft.Text(w, color=TEXT, size=13, expand=True),
                        ft.Container(
                            content=ft.Text("✎", color=BLUE, size=14),
                            padding=ft.padding.symmetric(horizontal=8, vertical=2),
                            on_click=(lambda e, ww=w: start_edit(ww)),
                            ink=True, border_radius=6,
                        ),
                        ft.Container(
                            content=ft.Text("✕", color="#d47a7a", size=14),
                            padding=ft.padding.symmetric(horizontal=8, vertical=2),
                            on_click=(lambda e, ww=w: del_word(ww)),
                            ink=True, border_radius=6,
                        ),
                    ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                       vertical_alignment=ft.CrossAxisAlignment.CENTER),
                    bgcolor=SURFACE, border_radius=8, padding=10,
                )
            )
        n = len(words_data["words"])
        manage_btn.text = f"管理字卡（{n} 张）"

    def toggle_word_list():
        word_state["list_open"] = not word_state["list_open"]
        word_list_container.visible = word_state["list_open"]
        page.update()

    def submit_word():
        raw = (new_word.value or "").strip()
        if not raw:
            return

        # 编辑模式：只更新一张
        if word_state["editing"] is not None:
            old = word_state["editing"]
            if old in words_data["words"]:
                idx = words_data["words"].index(old)
                words_data["words"][idx] = raw
            cancel_edit()
            save_json(words_path, words_data)
            refresh_word_list()
            page.update()
            return

        # 普通模式：按行拆分，批量添加
        lines = [ln.strip() for ln in raw.split("\n")]
        added = 0
        skipped = 0
        for w in lines:
            if not w:
                continue
            if w in words_data["words"]:
                skipped += 1
                continue
            words_data["words"].append(w)
            added += 1

        if added > 0:
            save_json(words_path, words_data)
            refresh_word_list()

        new_word.value = ""
        page.update()

    def start_edit(w):
        word_state["editing"] = w
        new_word.value = w
        add_btn.text = "更新"
        cancel_edit_btn.visible = True
        edit_hint.value = f"正在编辑：{w}"
        edit_hint.visible = True
        page.update()

    def cancel_edit():
        word_state["editing"] = None
        new_word.value = ""
        add_btn.text = "添加"
        cancel_edit_btn.visible = False
        edit_hint.visible = False
        page.update()

    def del_word(w):
        if w in words_data["words"]:
            words_data["words"].remove(w)
            save_json(words_path, words_data)
            if word_state["editing"] == w:
                cancel_edit()
            refresh_word_list()
            page.update()

    def draw_words(n):
        pool = words_data["words"]
        if not pool:
            return
        picked = random.sample(pool, min(n, len(pool)))
        word_state["drawn"] = picked
        drawn_row.controls.clear()
        for w in picked:
            drawn_row.controls.append(
                ft.Container(
                    width=100 if n <= 3 else 86,
                    height=140 if n <= 3 else 118,
                    bgcolor=SURFACE, border=ft.border.all(2, GOLD),
                    border_radius=12, alignment=ft.alignment.center,
                    content=ft.Text(w, color=GOLD, size=14,
                                    text_align=ft.TextAlign.CENTER,
                                    max_lines=4,
                                    overflow=ft.TextOverflow.ELLIPSIS,
                                    weight=ft.FontWeight.BOLD),
           )
                )
        page.update()

    refresh_word_list()

    word_page = ft.Column(
        [
            ft.Row([new_word, add_btn, cancel_edit_btn], spacing=8),
            edit_hint,
            ft.Container(height=6),
            ft.Row([
                ft.OutlinedButton("抽 1 张", on_click=lambda e: draw_words(1),
                                  style=ft.ButtonStyle(color=GOLD, side=ft.BorderSide(1, GOLD_DIM))),
                ft.OutlinedButton("抽 3 张", on_click=lambda e: draw_words(3),
                                  style=ft.ButtonStyle(color=GOLD, side=ft.BorderSide(1, GOLD_DIM))),
            ], alignment=ft.MainAxisAlignment.CENTER, spacing=10),
            ft.Container(height=6),
            drawn_row,
            ft.Container(height=10),
            ft.Row([manage_btn], alignment=ft.MainAxisAlignment.CENTER),
            word_list_container,
            ft.Container(height=20),
        ],
        spacing=8, scroll=ft.ScrollMode.AUTO, expand=True, visible=False,
    )

    # ====================================================
    # 占位页（下一轮做）
    # ====================================================
    def placeholder(title, subtitle):
        return ft.Column(
            [
                ft.Container(height=60),
                ft.Text(title, color=GOLD, size=22, weight=ft.FontWeight.BOLD),
                ft.Text(subtitle, color=TEXT_DIM, size=13),
                ft.Container(height=20),
                ft.Container(
                    content=ft.Text("（待开发）", color=TEXT_DIM, size=12),
                    bgcolor=SURFACE, border_radius=10, padding=24,
                ),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            expand=True, visible=False,
        )

    history_page = placeholder("历史记录", "回看过去的抽牌")
        # ====================================================
    # 历史页
    # ====================================================
    history_state = {"records": [], "selected": None}

    history_list_col = ft.Column(spacing=8)
    history_detail_col = ft.Column(spacing=10, visible=False)
    history_info = ft.Text("", color=TEXT_DIM, size=10, selectable=True)

    def load_history_records():
        if not HISTORY.exists():
            return []
        files = sorted(HISTORY.glob("*.json"), reverse=True)
        records = []
        for f in files:
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
                data["_file"] = f.name
                records.append(data)
            except Exception:
                continue
        return records

    def make_history_card(r):
        cards = r.get("cards", [])
        names = " · ".join([c.get("name", "") for c in cards[:3]])
        if len(cards) > 3:
            names += f" …+{len(cards)-3}"
        q = r.get("question", "") or "（未填写）"
        if len(q) > 20:
            q = q[:20] + "…"
        return ft.Container(
            content=ft.Column([
                ft.Text(r.get("time", ""), color=TEXT_DIM, size=11),
                ft.Text(q, color=GOLD, size=13, weight=ft.FontWeight.BOLD),
                ft.Text(f"{r.get('spread_name','')} · {names}", color=TEXT, size=11),
            ], spacing=4, tight=True),
            bgcolor=SURFACE, border_radius=10, padding=16,
            on_click=(lambda e, rec=r: show_history_detail(rec)),
            ink=True,
        )

    def render_history_list():
        history_list_col.controls.clear()
        records = history_state["records"]
        if not records:
            history_list_col.controls.append(
                ft.Text("暂无记录，去塔罗页抽一次并导出吧。", color=TEXT_DIM, size=13)
            )
            return
        for r in records:
            history_list_col.controls.append(make_history_card(r))

    def show_history_detail(r):
        history_detail_col.controls.clear()
        history_detail_col.controls.append(
            ft.TextButton("← 返回列表", on_click=back_to_history_list,
                          style=ft.ButtonStyle(color=GOLD))
        )

        def do_delete(e=None):
            f = HISTORY / r.get("_file", "")
            if f.exists():
                f.unlink()
            md = f.with_suffix(".md")
            if md.exists():
                md.unlink()
            refresh_history()

        history_detail_col.controls.append(
            ft.Row([
                ft.Container(expand=True),
                ft.TextButton("删除此条", on_click=do_delete,
                              style=ft.ButtonStyle(color="#d47a7a")),
            ])
        )
        history_detail_col.controls.append(
            ft.Text(r.get("time", ""), color=TEXT_DIM, size=12)
        )
        history_detail_col.controls.append(
            ft.Text(f"问题：{r.get('question','') or '（未填写）'}",
                    color=TEXT, size=13, selectable=True)
        )
        mode_label = "连接对象抽牌" if r.get("mode") == "connection" else "自己抽牌"
        history_detail_col.controls.append(
            ft.Text(f"模式：{mode_label}　牌阵：{r.get('spread_name','')}",
                    color=TEXT_DIM, size=11)
        )
        history_detail_col.controls.append(ft.Container(height=4))
        history_detail_col.controls.append(
            ft.Text("牌面", color=GOLD, size=13, weight=ft.FontWeight.BOLD)
        )
        for c in r.get("cards", []):
            tag = "逆位" if c.get("reversed") else "正位"
            history_detail_col.controls.append(
                ft.Container(
                    content=ft.Column([
                        ft.Text(f"{c.get('position','')} · {c.get('name','')}（{tag}）",
                                color=GOLD, size=12, weight=ft.FontWeight.BOLD),
                        ft.Text(c.get("keywords", ""), color=TEXT_DIM, size=10),
                    ], spacing=2, tight=True),
                    bgcolor=SURFACE, border_radius=8, padding=10,
                )
            )
        note = r.get("note", "")
        if note:
            history_detail_col.controls.append(ft.Container(height=6))
            history_detail_col.controls.append(
                ft.Text("我的解读", color=GOLD, size=13, weight=ft.FontWeight.BOLD)
            )
            history_detail_col.controls.append(
                ft.Text(note, color=TEXT, size=12, selectable=True)
            )
        history_list_col.visible = False
        history_detail_col.visible = True
        page.update()

    def refresh_history(e=None):
        history_state["records"] = load_history_records()
        render_history_list()
        history_list_col.visible = True
        history_detail_col.visible = False
        page.update()

    def back_to_history_list(e=None):
        history_list_col.visible = True
        history_detail_col.visible = False
        page.update()

        def do_delete(e=None):
            f = HISTORY / r.get("_file", "")
            if f.exists():
                f.unlink()
            md = f.with_suffix(".md")
            if md.exists():
                md.unlink()
            refresh_history()

        history_detail_col.controls.append(
            ft.Row([
                ft.Container(expand=True),
                ft.TextButton("删除此条", on_click=do_delete,
                              style=ft.ButtonStyle(color="#d47a7a")),
            ])
        )
        history_detail_col.controls.append(
            ft.Text(r.get("time", ""), color=TEXT_DIM, size=12)
        )
        history_detail_col.controls.append(
            ft.Text(f"问题：{r.get('question','') or '（未填写）'}",
                    color=TEXT, size=13, selectable=True)
        )
        mode_label = "连接对象抽牌" if r.get("mode") == "connection" else "自己抽牌"
        history_detail_col.controls.append(
            ft.Text(f"模式：{mode_label}　牌阵：{r.get('spread_name','')}",
                    color=TEXT_DIM, size=11)
        )
        history_detail_col.controls.append(ft.Container(height=4))
        history_detail_col.controls.append(
            ft.Text("牌面", color=GOLD, size=13, weight=ft.FontWeight.BOLD)
        )
        for c in r.get("cards", []):
            tag = "逆位" if c.get("reversed") else "正位"
            history_detail_col.controls.append(
                ft.Container(
                    content=ft.Column([
                        ft.Text(f"{c.get('position','')} · {c.get('name','')}（{tag}）",
                                color=GOLD, size=12, weight=ft.FontWeight.BOLD),
                        ft.Text(c.get("keywords", ""), color=TEXT_DIM, size=10),
                    ], spacing=2, tight=True),
                    bgcolor=SURFACE, border_radius=8, padding=10,
                )
            )
        note = r.get("note", "")
        if note:
            history_detail_col.controls.append(ft.Container(height=6))
            history_detail_col.controls.append(
                ft.Text("我的解读", color=GOLD, size=13, weight=ft.FontWeight.BOLD)
            )
            history_detail_col.controls.append(
                ft.Text(note, color=TEXT, size=12, selectable=True)
            )
        history_list_col.visible = False
        history_detail_col.visible = True
        page.update()

    refresh_history()

    
       # ---- 数据备份 / 恢复 ----
    backup_status = ft.Text("", color=TEXT_DIM, size=11, selectable=True)

    def do_export_backup(e=None):
        backup_dir = BACKUPS
        backup_dir.mkdir(exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = backup_dir / f"tarot_backup_{ts}.zip"
        try:
            with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
                if notes_path.exists():
                    zf.write(notes_path, "notes.json")
                wpath = DATA / "words.json"
                if wpath.exists():
                    zf.write(wpath, "words.json")
                if HISTORY.exists():
                    for f in HISTORY.glob("*.json"):
                        zf.write(f, f"history/{f.name}")
                    for f in HISTORY.glob("*.md"):
                        zf.write(f, f"history/{f.name}")
            backup_status.value = f"✅ 已备份到 backups/{path.name}"
        except Exception as ex:
            backup_status.value = f"❌ 备份失败：{ex}"
        page.update()

    def do_import_backup(e=None):
        backup_dir = BACKUPS
        if not backup_dir.exists():
            backup_status.value = "❌ 没有 backups 目录，先做一次导出"
            page.update()
            return
        zips = sorted(backup_dir.glob("*.zip"), reverse=True)
        if not zips:
            backup_status.value = "❌ backups/ 里没有 .zip 文件"
            page.update()
            return
        path = zips[0]  # 用最新的一个
        try:
            with zipfile.ZipFile(path, "r") as zf:
                for name in zf.namelist():
                    if name == "notes.json":
                        notes_path.write_bytes(zf.read(name))
                    elif name == "words.json":
                        (DATA / "words.json").write_bytes(zf.read(name))
                    elif name.startswith("history/") and not name.endswith("/"):
                        target = HISTORY / name[len("history/"):]
                        target.parent.mkdir(parents=True, exist_ok=True)
                        target.write_bytes(zf.read(name))
            backup_status.value = f"✅ 已恢复自 {path.name}，请重启应用"
        except Exception as ex:
            backup_status.value = f"❌ 恢复失败：{ex}"
        page.update()
    history_page = ft.Column(
        [
            ft.Row([
                ft.Text("历史记录", color=GOLD, size=18, weight=ft.FontWeight.BOLD),
                ft.Container(expand=True),
                ft.TextButton("刷新", on_click=refresh_history,
                              style=ft.ButtonStyle(color=BLUE)),
            ]),
            ft.Row([
                ft.TextButton("导出备份", on_click=do_export_backup,
                              style=ft.ButtonStyle(color=GOLD)),
                ft.TextButton("导入备份", on_click=do_import_backup,
                              style=ft.ButtonStyle(color=GOLD)),
            ]),
            backup_status,
            history_info,
            ft.Container(height=4),
            history_list_col,
            history_detail_col,
            ft.Container(height=20),
        ],
        spacing=8, scroll=ft.ScrollMode.AUTO, expand=True, visible=False,
    )

        # ====================================================
    # 设置页
    # ====================================================
    theme_msg = ft.Text("", color=BLUE, size=12)

    def set_theme(key):
        try:
            settings_path.write_text(
                json.dumps({"theme": key}, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception as ex:
            theme_msg.value = f"❌ 保存失败：{ex}"
            page.update()
            return
        theme_msg.value = f"✅ 已选择「{THEMES[key]['name']}」，请重启应用"
        page.update()

    theme_list = ft.Column(spacing=10)
    for key, t in THEMES.items():
        selected = (key == theme_key)
        swatches = ft.Row([
            ft.Container(width=22, height=22, bgcolor=t["bg"], border_radius=4,
                         border=ft.border.all(1, t["border"])),
            ft.Container(width=22, height=22, bgcolor=t["surface"], border_radius=4,
                         border=ft.border.all(1, t["border"])),
            ft.Container(width=22, height=22, bgcolor=t["gold"], border_radius=4),
            ft.Container(width=22, height=22, bgcolor=t["text"], border_radius=4),
        ], spacing=6)

        theme_list.controls.append(
            ft.Container(
                content=ft.Row([
                    ft.Column([
                        ft.Text(t["name"], color=GOLD if selected else TEXT,
                                size=14, weight=ft.FontWeight.BOLD),
                        swatches,
                    ], spacing=6, tight=True, expand=True),
                    ft.Text("●", color=GOLD, size=18) if selected else ft.Container(width=18),
                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                   vertical_alignment=ft.CrossAxisAlignment.CENTER),
                bgcolor=SURFACE,
                border=ft.border.all(2, GOLD if selected else BORDER),
                border_radius=10, padding=12,
                on_click=(lambda e, k=key: set_theme(k)),
                ink=True,
            )
        )

    settings_page = ft.Column(
        [
            ft.Text("主题", color=GOLD, size=18, weight=ft.FontWeight.BOLD),
            ft.Text("点击切换，重启应用后生效", color=TEXT_DIM, size=11),
            theme_msg,
            ft.Container(height=4),
            theme_list,
            ft.Container(height=20),
            ft.Text("关于", color=GOLD, size=18, weight=ft.FontWeight.BOLD),
            ft.Text("抽卡器 v1.0", color=TEXT_DIM, size=12),
            ft.Text("单机 · 自用 · Python + Flet", color=TEXT_DIM, size=11),
            ft.Container(height=20),
        ],
        spacing=8, scroll=ft.ScrollMode.AUTO, expand=True, visible=False,
    )
    pages = [tarot_page, word_page, dice_page, history_page, settings_page]

    def on_nav_change(e):
        idx = e.control.selected_index
        for i, p in enumerate(pages):
            p.visible = (i == idx)
        if idx == 3:   # 历史页
            refresh_history()
        page.update()

    page.navigation_bar = ft.NavigationBar(
        selected_index=0,
        on_change=on_nav_change,
        bgcolor=SURFACE,
        indicator_color=GOLD_DIM,
        label_behavior=ft.NavigationBarLabelBehavior.ALWAYS_SHOW,
        destinations=[
            ft.NavigationBarDestination(icon=ft.Icons.STYLE,       label="抽牌"),
            ft.NavigationBarDestination(icon=ft.Icons.TEXT_FIELDS, label="字卡"),
            ft.NavigationBarDestination(icon=ft.Icons.CASINO,      label="骰子"),
            ft.NavigationBarDestination(icon=ft.Icons.HISTORY,     label="历史"),
            ft.NavigationBarDestination(icon=ft.Icons.SETTINGS,    label="设置"),
        ],
    )

    page.add(ft.Column(pages, expand=True))


if __name__ == "__main__":
    ft.app(main)