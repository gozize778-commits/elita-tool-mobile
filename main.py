# -*- coding: utf-8 -*-
"""
ELITA TOOL Mobile — учёт инструмента (Android), ядро на Kivy + SQLite.
Адаптация десктоп-версии ООО «Элита-Петербург».
"""
import os
import sqlite3
import datetime

from kivy.app import App
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.textinput import TextInput
from kivy.uix.popup import Popup
from kivy.uix.spinner import Spinner
from kivy.uix.image import Image
from kivy.graphics import Color, RoundedRectangle

BRAND = (0.784, 0.063, 0.18, 1)      # #c8102e
BRAND_D = (0.61, 0.047, 0.137, 1)
INK = (0.10, 0.11, 0.14, 1)
SUB = (0.42, 0.45, 0.50, 1)
BG = (0.957, 0.961, 0.965, 1)
CARD = (1, 1, 1, 1)
OKC = (0.086, 0.639, 0.290, 1)
WARN = (0.851, 0.467, 0.024, 1)
BAD = (0.863, 0.149, 0.149, 1)
GREY = (0.6, 0.62, 0.66, 1)

STATUS = {"in": ("На складе", OKC), "out": ("Выдан", WARN),
          "repair": ("В ремонте", BAD), "lost": ("Утерян", GREY)}

APP_DIR = os.path.dirname(os.path.abspath(__file__))


def db_path():
    try:
        app = App.get_running_app()
        if app and app.user_data_dir:
            return os.path.join(app.user_data_dir, "elita_tool.db")
    except Exception:
        pass
    return os.path.join(APP_DIR, "elita_tool.db")


class DB:
    def __init__(self):
        self.cx = sqlite3.connect(db_path())
        self.cx.row_factory = sqlite3.Row
        self.cx.executescript("""
        CREATE TABLE IF NOT EXISTS employees(
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, role TEXT);
        CREATE TABLE IF NOT EXISTS tools(
            id INTEGER PRIMARY KEY AUTOINCREMENT, inv TEXT UNIQUE, name TEXT NOT NULL,
            category TEXT, status TEXT DEFAULT 'in', employee_id INTEGER, since TEXT);
        CREATE TABLE IF NOT EXISTS history(
            id INTEGER PRIMARY KEY AUTOINCREMENT, inv TEXT, text TEXT,
            ts TEXT DEFAULT (datetime('now','localtime')));
        """)
        self.cx.commit()
        self.seed()

    def seed(self):
        if self.cx.execute("SELECT COUNT(*) FROM employees").fetchone()[0]:
            return
        for n, r in [("Иванов А.С.", "Бригадир ОВ"), ("Петров В.Н.", "Сварщик"),
                     ("Сидоров М.К.", "Монтажник ВК"), ("Кузнецов Д.А.", "Монтажник ОВ")]:
            self.cx.execute("INSERT INTO employees(name,role) VALUES(?,?)", (n, r))
        demo = [("Перфоратор Bosch GBH 2-28", "Перфоратор"),
                ("УШМ Makita GA9050", "УШМ"),
                ("Сварочный инвертор Ресанта", "Сварка"),
                ("Шуруповёрт DeWalt DCD791", "Шуруповёрт"),
                ("Лазерный нивелир Bosch", "Измерительный"),
                ("Опрессовщик Rothenberger", "Опрессовщик")]
        for i, (nm, cat) in enumerate(demo, 1):
            self.cx.execute("INSERT INTO tools(inv,name,category) VALUES(?,?,?)",
                            ("ЭП-%04d" % i, nm, cat))
        self.cx.commit()
        self.cx.execute("UPDATE tools SET status='out', employee_id=1, since=? WHERE id=1",
                        (datetime.date.today().strftime("%d.%m.%Y"),))
        self.cx.commit()

    def employees(self):
        return self.cx.execute("SELECT * FROM employees ORDER BY name").fetchall()

    def tools(self, search="", status=None):
        q = ("SELECT t.*, e.name AS emp FROM tools t "
             "LEFT JOIN employees e ON e.id=t.employee_id WHERE 1=1")
        p = []
        if search:
            q += " AND (lower(t.name) LIKE ? OR lower(t.inv) LIKE ?)"
            s = "%" + search.lower() + "%"; p += [s, s]
        if status:
            q += " AND t.status=?"; p.append(status)
        return self.cx.execute(q + " ORDER BY t.inv", p).fetchall()

    def next_inv(self):
        n = self.cx.execute("SELECT COUNT(*) FROM tools").fetchone()[0] + 1
        while self.cx.execute("SELECT 1 FROM tools WHERE inv=?", ("ЭП-%04d" % n,)).fetchone():
            n += 1
        return "ЭП-%04d" % n

    def add_tool(self, name, category):
        inv = self.next_inv()
        with self.cx:
            self.cx.execute("INSERT INTO tools(inv,name,category) VALUES(?,?,?)", (inv, name, category))
            self.cx.execute("INSERT INTO history(inv,text) VALUES(?,?)", (inv, "Заведена карточка: " + name))
        return inv

    def issue(self, tid, eid):
        e = self.cx.execute("SELECT name FROM employees WHERE id=?", (eid,)).fetchone()
        t = self.cx.execute("SELECT inv FROM tools WHERE id=?", (tid,)).fetchone()
        with self.cx:
            self.cx.execute("UPDATE tools SET status='out',employee_id=?,since=? WHERE id=?",
                            (eid, datetime.date.today().strftime("%d.%m.%Y"), tid))
            self.cx.execute("INSERT INTO history(inv,text) VALUES(?,?)", (t["inv"], "Выдан: " + e["name"]))

    def take_back(self, tid):
        t = self.cx.execute("SELECT inv FROM tools WHERE id=?", (tid,)).fetchone()
        with self.cx:
            self.cx.execute("UPDATE tools SET status='in',employee_id=NULL,since=NULL WHERE id=?", (tid,))
            self.cx.execute("INSERT INTO history(inv,text) VALUES(?,?)", (t["inv"], "Принят на склад"))

    def counts(self):
        d = {"in": 0, "out": 0, "repair": 0, "lost": 0}
        for r in self.cx.execute("SELECT status,COUNT(*) c FROM tools GROUP BY status"):
            d[r["status"]] = r["c"]
        d["total"] = self.cx.execute("SELECT COUNT(*) FROM tools").fetchone()[0]
        return d

    def history(self, limit=200):
        return self.cx.execute("SELECT * FROM history ORDER BY id DESC LIMIT ?", (limit,)).fetchall()


def card(widget_bg=CARD, radius=14):
    def _draw(inst, *a):
        inst.canvas.before.clear()
        with inst.canvas.before:
            Color(*widget_bg)
            RoundedRectangle(pos=inst.pos, size=inst.size, radius=[dp(radius)])
    return _draw


class ELITA(App):
    def build(self):
        self.title = "ELITA TOOL"
        Window.clearcolor = BG
        self.db = DB()
        self.search = ""
        self.flt = None
        self.root = BoxLayout(orientation="vertical")
        self._header()
        self.body = ScrollView()
        self.root.add_widget(self.body)
        self._tabbar()
        self.view = "tools"
        self.render()
        return self.root

    def _header(self):
        bar = BoxLayout(size_hint_y=None, height=dp(56), padding=[dp(10), dp(6)], spacing=dp(8))
        bar.bind(pos=card(BRAND, 0), size=card(BRAND, 0))
        logo = os.path.join(APP_DIR, "logo.png")
        if os.path.exists(logo):
            bar.add_widget(Image(source=logo, size_hint=(None, 1), width=dp(40)))
        bar.add_widget(Label(text="[b]ELITA TOOL[/b]", markup=True, color=(1, 1, 1, 1),
                             font_size=dp(18), halign="left"))
        self.root.add_widget(bar)
        sb = BoxLayout(size_hint_y=None, height=dp(46), padding=[dp(10), dp(4)], spacing=dp(6))
        self.search_in = TextInput(hint_text="Поиск / инв.№", multiline=False, size_hint_x=1)
        self.search_in.bind(text=self._on_search_text)
        sb.add_widget(self.search_in)
        sb.add_widget(self._btn("＋", self._add_tool_popup, w=dp(46), bg=BRAND, fg=(1, 1, 1, 1)))
        self.root.add_widget(sb)

    def _on_search_text(self, inst, val):
        self.search = val.strip()
        if self.view == "tools":
            self.render()

    def _tabbar(self):
        tb = BoxLayout(size_hint_y=None, height=dp(54))
        tb.bind(pos=card((1, 1, 1, 1), 0), size=card((1, 1, 1, 1), 0))
        for key, txt in [("dash", "Дашборд"), ("tools", "Инструмент"), ("history", "История")]:
            tb.add_widget(self._btn(txt, lambda *a, k=key: self.goto(k), bg=(1, 1, 1, 1), fg=INK))
        self.root.add_widget(tb)

    def goto(self, key):
        self.view = key
        self.render()

    def _btn(self, text, cb, w=None, bg=BRAND, fg=(1, 1, 1, 1), h=dp(40)):
        b = Button(text=text, font_size=dp(14), background_normal="", background_color=bg,
                   color=fg, size_hint=(None, None) if w else (1, None), height=h)
        if w:
            b.width = w
        b.bind(on_release=lambda *a: cb())
        return b

    def _badge(self, status):
        lbl, col = STATUS.get(status, ("?", GREY))
        b = Label(text=lbl, color=(1, 1, 1, 1), font_size=dp(12), size_hint=(None, None),
                  size=(dp(96), dp(26)))
        b.bind(pos=card(col, 13), size=card(col, 13))
        return b

    def render(self):
        self.body.clear_widgets()
        grid = GridLayout(cols=1, size_hint_y=None, padding=dp(10), spacing=dp(8))
        grid.bind(minimum_height=grid.setter("height"))
        getattr(self, "v_" + self.view)(grid)
        self.body.add_widget(grid)

    def v_dash(self, grid):
        c = self.db.counts()
        for lbl, key, col in [("Всего", "total", INK), ("Выдано", "out", WARN),
                              ("На складе", "in", OKC), ("В ремонте", "repair", BAD)]:
            row = BoxLayout(size_hint_y=None, height=dp(60), padding=dp(12))
            row.bind(pos=card(CARD), size=card(CARD))
            row.add_widget(Label(text=lbl, color=SUB, font_size=dp(15), halign="left"))
            row.add_widget(Label(text="[b]%d[/b]" % c.get(key, 0), markup=True, color=col, font_size=dp(22)))
            grid.add_widget(row)

    def v_tools(self, grid):
        flt = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(6))
        for key, txt in [(None, "Все"), ("in", "Склад"), ("out", "Выдан"), ("repair", "Ремонт")]:
            on = self.flt == key
            flt.add_widget(self._btn(txt, lambda *a, k=key: self._setflt(k),
                                     bg=BRAND if on else (0.9, 0.9, 0.92, 1),
                                     fg=(1, 1, 1, 1) if on else INK))
        grid.add_widget(flt)
        rows = self.db.tools(self.search, self.flt)
        if not rows:
            grid.add_widget(Label(text="Ничего не найдено", color=SUB, size_hint_y=None, height=dp(40)))
        for t in rows:
            c = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(104), padding=dp(12), spacing=dp(4))
            c.bind(pos=card(CARD), size=card(CARD))
            top = BoxLayout(size_hint_y=None, height=dp(28))
            top.add_widget(Label(text="[b]%s[/b]" % t["name"], markup=True, color=INK,
                                 font_size=dp(15), halign="left", text_size=(Window.width - dp(150), None)))
            top.add_widget(self._badge(t["status"]))
            c.add_widget(top)
            sub = "%s · %s" % (t["inv"], (t["emp"] if t["status"] == "out" else t["category"] or ""))
            c.add_widget(Label(text=sub, color=SUB, font_size=dp(12), halign="left",
                               size_hint_y=None, height=dp(20), text_size=(Window.width - dp(40), None)))
            act = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(6))
            if t["status"] == "in":
                act.add_widget(self._btn("Выдать", lambda *a, i=t["id"]: self._issue_popup(i)))
            elif t["status"] == "out":
                act.add_widget(self._btn("Принять", lambda *a, i=t["id"]: self._return(i), bg=OKC))
            c.add_widget(act)
            grid.add_widget(c)

    def _setflt(self, k):
        self.flt = k
        self.render()

    def _return(self, tid):
        self.db.take_back(tid)
        self.render()

    def v_history(self, grid):
        for h in self.db.history():
            row = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(54), padding=dp(10))
            row.bind(pos=card(CARD), size=card(CARD))
            row.add_widget(Label(text="[b]%s[/b]  %s" % (h["inv"] or "", h["text"]), markup=True,
                                 color=INK, font_size=dp(13), halign="left",
                                 text_size=(Window.width - dp(40), None)))
            row.add_widget(Label(text=h["ts"], color=SUB, font_size=dp(11), halign="left",
                                 text_size=(Window.width - dp(40), None)))
            grid.add_widget(row)

    def _add_tool_popup(self):
        box = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        name = TextInput(hint_text="Наименование", multiline=False, size_hint_y=None, height=dp(44))
        cat = TextInput(hint_text="Категория", multiline=False, size_hint_y=None, height=dp(44))
        box.add_widget(name)
        box.add_widget(cat)
        pop = Popup(title="Новый инструмент", content=box, size_hint=(0.9, None), height=dp(240))

        def save(*a):
            if name.text.strip():
                self.db.add_tool(name.text.strip(), cat.text.strip())
                pop.dismiss()
                self.render()
        box.add_widget(self._btn("Создать", save, bg=BRAND))
        pop.open()

    def _issue_popup(self, tid):
        emps = self.db.employees()
        names = ["%s — %s" % (e["name"], e["role"] or "") for e in emps]
        box = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10))
        sp = Spinner(text=names[0] if names else "", values=names, size_hint_y=None, height=dp(44))
        box.add_widget(Label(text="Кому выдать:", color=INK, size_hint_y=None, height=dp(24)))
        box.add_widget(sp)
        pop = Popup(title="Выдача", content=box, size_hint=(0.9, None), height=dp(220))

        def save(*a):
            if names:
                eid = emps[names.index(sp.text)]["id"]
                self.db.issue(tid, eid)
                pop.dismiss()
                self.render()
        box.add_widget(self._btn("Подтвердить", save, bg=BRAND))
        pop.open()


if __name__ == "__main__":
    ELITA().run()
