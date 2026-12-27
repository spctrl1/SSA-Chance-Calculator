"""SSA Rarity Calculator

How rare is a Supreme Star Amulet, and how much honey does it take to roll one
that good or better?

"Better" = the same stats with every value equal or higher, and the same passives.

How a stat value is rolled (matches every wiki table cell to within rounding,
and matches about 19,000 recorded rolls):
    quality q = gifted bee types / 50   (capped at 1)
    x = q + (U - q) * V                 (U, V random between 0 and 1)
    value = min + x * (max - min), rounded to the nearest step

Needs: pip install customtkinter pillow
"""
import ctypes
import math
import os
import re
import sys
import tkinter as tk
import webbrowser
from ctypes import wintypes

import customtkinter as ctk
from PIL import Image

# ================================================================ game data

# (min, max) in whole steps. Convert Rate is stored in hundredths: 105 = x1.05
STATS = {
    "Pollen": (5, 20),
    "White Pollen": (15, 70),
    "Red Pollen": (15, 70),
    "Blue Pollen": (15, 70),
    "Bee Gather Pollen": (15, 70),
    "Instant Conversion": (3, 12),
    "Convert Rate": (105, 125),
    "Bee Ability Rate": (1, 7),
    "Critical Chance": (1, 7),
}
PASSIVES = ["Guiding Star", "Star Shower", "Pop Star", "Gummy Star", "Scorching Star", "Star Saw"]

MAX_STATS, MAX_PASSIVES = 5, 2
DOUBLE_CHANCE = 1 / 50          # chance of a second passive on a 10B roll
COST_NORMAL = 10_000_000_000
COST_DOUBLE = 500_000_000_000
QUADRILLION = 1e15
MIN_GIFTED, MAX_GIFTED, DEFAULT_GIFTED = 40, 50, 46
DEFAULT_TARGET = "63.2"         # 1 - 1/e: the chance after the average number of rolls


# ================================================================ maths

def chance_at_least(stat, value, gifted):
    """P(stat rolls `value` or higher), given that the stat is on the amulet."""
    low, high = STATS[stat]
    q = min(gifted / 50, 1.0)
    x = (value - 0.5 - low) / (high - low)
    if x <= 0:
        return 1.0
    if x < q:
        return 1 - x - (q - x) * math.log((q - x) / q)
    if x == q:
        return 1 - q
    above, width = x - q, 1 - q
    return width - above - above * math.log(width / above)


def chance_of_stats(count):
    """P(the amulet's 5 stats include these `count` specific ones)."""
    return math.comb(len(STATS) - count, MAX_STATS - count) / math.comb(len(STATS), MAX_STATS)


def chance_of_passives(count, double):
    """P(the amulet has these `count` specific passives, extras allowed)."""
    if count == 0:
        return 1.0
    if count == 1:
        return 2 / 6 if double else (1 - DOUBLE_CHANCE) * (1 / 6) + DOUBLE_CHANCE * (2 / 6)
    pair = 1 / math.comb(len(PASSIVES), 2)
    return pair if double else DOUBLE_CHANCE * pair


def rolls_for_chance(p, target):
    """Rolls needed to have at least `target` (0 to 1) chance of one success."""
    if p >= 1:
        return 1
    return max(1, math.ceil(math.log1p(-target) / math.log1p(-p) - 1e-9))


def chance_after_rolls(p, rolls):
    """Chance of at least one success in `rolls` rolls."""
    if rolls <= 0:
        return 0.0
    return 1.0 if p >= 1 else -math.expm1(rolls * math.log1p(-p))


# ================================================================ text

BIG_NAMES = [(1e33, "decillion"), (1e30, "nonillion"), (1e27, "octillion"), (1e24, "septillion"),
             (1e21, "sextillion"), (1e18, "quintillion"), (1e15, "quadrillion"), (1e12, "trillion"),
             (1e9, "billion")]


def big(n, decimals=2):
    """1234567 -> '1,234,567' and 2.5e15 -> '2.50 quadrillion'."""
    for size, name in BIG_NAMES:
        if n >= size:
            return f"{n / size:,.{decimals}f} {name}"
    return f"{n:,.0f}"


def one_in(p):
    n = 1 / p
    return f"1 in {big(n)}" if n >= 100 else f"1 in {n:.3g}"


def percent(p):
    value = p * 100
    if value <= 0:
        return "0%"
    if value < 0.000001:
        return "under 0.000001%"
    if 99.99 < value < 100:
        return "over 99.99%"
    if value >= 1:
        return f"{value:.2f}".rstrip("0").rstrip(".") + "%"
    digits = 2 - math.floor(math.log10(value))      # 3 significant digits
    return f"{value:.{digits}f}".rstrip("0").rstrip(".") + "%"


def number_text(stat, steps):
    """The number as typed in the box: 50 or 1.21"""
    return f"{steps / 100:.2f}" if stat == "Convert Rate" else str(steps)


def value_text(stat, steps):
    """The number as shown in game: +50% or x1.21"""
    return f"x{steps / 100:.2f}" if stat == "Convert Rate" else f"+{steps}%"


def parse_stat(stat, text):
    """Whole steps, or None if the text is not (yet) a value this stat can have."""
    try:
        number = float(text)
    except ValueError:
        return None
    steps = round(number * 100 if stat == "Convert Rate" else number)
    low, high = STATS[stat]
    return steps if low <= steps <= high else None


def can_become_stat(stat, text):
    """Is `text` the start of some value this stat can have? Used to block bad keys."""
    low, high = STATS[stat]
    return any(number_text(stat, v).startswith(text) for v in range(low, high + 1))


# ================================================================ look

PAGE, CARD, LINE = "#EEF4FB", "#FFFFFF", "#D6E2F0"
INK, MUTED, FAINT = "#16263B", "#5C6F86", "#A9B8C9"
BLUE, BLUE_DARK, BLUE_SOFT, BLUE_PICK = "#1F6FEB", "#1757BD", "#E4EFFE", "#B5D2FC"
AMBER = "#B45309"
FONT = "Segoe UI"
CREDIT = "made by spectral (spctrl - discord  45LEGEND_X - Roblox)"
GITHUB = "https://github.com/spctrl1"
DISCORD = "https://discord.gg/5pfySdjecR"
FULL_W, FULL_H = 1044, 632       # window size at 100% scaling


def resource(*parts):
    """Path to a bundled file, both from source and inside the .exe."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, *parts)


def label(parent, text="", size=13, colour=INK, bold=False, **options):
    options.setdefault("anchor", "w")
    return ctk.CTkLabel(parent, text=text, text_color=colour,
                        font=(FONT, size, "bold" if bold else "normal"), **options)


def number_box(parent, width, allowed, on_change, on_leave):
    """An entry that refuses keys `allowed(text)` says no to. Deleting is always allowed."""
    var = tk.StringVar()
    check = parent.register(lambda action, text: action != "1" or allowed(text))
    box = ctk.CTkEntry(parent, width=width, height=30, textvariable=var, justify="center",
                       font=(FONT, 14), border_width=1, corner_radius=6, border_color=LINE,
                       fg_color=CARD, text_color=INK, validate="key", validatecommand=(check, "%d", "%P"))
    box.var = var

    def comma(_event):              # decimal comma keyboards
        if box.cget("state") == "normal":
            if box._entry.selection_present():
                box.delete("sel.first", "sel.last")
            box.insert("insert", ".")
        return "break"

    box.bind("<Key-comma>", comma)
    box.bind("<FocusIn>", lambda _e: box.after_idle(lambda: box.select_range(0, "end")))
    box.bind("<FocusOut>", lambda _e: on_leave())
    box.bind("<Return>", lambda _e: on_leave())
    var.trace_add("write", lambda *_: on_change())
    return box


class StatRow:
    """One stat: tick box, slider and number box, kept in step with each other."""

    def __init__(self, app, parent, stat, row):
        self.app, self.stat = app, stat
        self.low, self.high = STATS[stat]
        self.on, self.blocked, self.syncing = False, False, False
        self.value = self.low       # last valid value

        self.tick = ctk.CTkCheckBox(parent, text=stat, width=172, command=self.toggle, font=(FONT, 14),
                                    text_color=INK, text_color_disabled=FAINT, fg_color=BLUE,
                                    hover_color=BLUE_DARK, border_color=FAINT, border_width=2,
                                    checkbox_width=20, checkbox_height=20, corner_radius=5)
        self.tick.grid(row=row, column=0, padx=(14, 4), pady=6, sticky="w")
        self.slider = ctk.CTkSlider(parent, from_=self.low, to=self.high, width=170, height=16,
                                    number_of_steps=self.high - self.low, command=self.slide)
        self.slider.grid(row=row, column=1, padx=4)
        label(parent, "x" if stat == "Convert Rate" else "+", 13, MUTED, width=14, anchor="e").grid(row=row, column=2)
        self.box = number_box(parent, 62, lambda t: can_become_stat(stat, t), self.typed, self.leave)
        self.box.grid(row=row, column=3, padx=3)
        label(parent, "" if stat == "Convert Rate" else "%", 13, MUTED, width=14).grid(row=row, column=4)
        ends = f"{number_text(stat, self.low)} to {number_text(stat, self.high)}"
        label(parent, ends, 12, MUTED, width=74).grid(row=row, column=5, padx=(2, 12))

        self.box.bind("<Button-1>", lambda _e: None if self.on else self.turn_on())
        self.box.bind("<Up>", lambda _e: self.nudge(1))
        self.box.bind("<Down>", lambda _e: self.nudge(-1))
        self.refresh()

    # -- state
    def current(self):
        """The value in the box, or None while it is unfinished."""
        return parse_stat(self.stat, self.box.var.get())

    def turn_on(self, focus=True):
        if self.on or self.blocked:
            return
        self.on = True
        self.refresh()
        self.app.selection_changed()
        if focus:
            self.box.focus()

    def turn_off(self):
        self.on = False
        self.refresh()
        self.app.selection_changed()

    def toggle(self):
        self.turn_off() if self.on else self.turn_on()

    def set_blocked(self, blocked):
        if blocked != self.blocked:
            self.blocked = blocked
            self.refresh()

    def set_value(self, value):
        self.value = max(self.low, min(self.high, value))
        self.syncing = True
        self.box.var.set(number_text(self.stat, self.value))
        self.slider.set(self.value)
        self.syncing = False
        self.app.recalculate()

    # -- events
    def slide(self, position):
        if self.blocked:
            self.slider.set(self.value)
            return
        self.turn_on(focus=False)
        self.set_value(round(position))

    def typed(self):
        if self.syncing or not self.on:
            return
        value = self.current()
        if value is not None:
            self.value = value
            self.slider.set(value)
        self.box.configure(border_color=BLUE if value is not None else AMBER)
        self.app.recalculate()

    def leave(self):
        """Tidy up a half-typed number when leaving the box."""
        if not self.on:
            return
        if self.current() is None:
            try:
                number = float(self.box.var.get())
                self.value = self.low if number < self.high else self.high
            except ValueError:
                pass                # empty: go back to the last valid value
        self.set_value(self.value)
        self.box.configure(border_color=BLUE)

    def nudge(self, step):
        if self.on:
            self.set_value(self.value + step)
        return "break"

    def refresh(self):
        self.tick.select() if self.on else self.tick.deselect()
        self.tick.configure(state="disabled" if self.blocked else "normal")
        self.slider.configure(state="disabled" if self.blocked else "normal",
                              progress_color=BLUE if self.on else LINE, fg_color=LINE,
                              button_color=BLUE if self.on else FAINT,
                              button_hover_color=BLUE_DARK if self.on else FAINT)
        self.syncing = True
        self.box.configure(state="normal")
        self.box.var.set(number_text(self.stat, self.value) if self.on else "")
        self.slider.set(self.value)
        self.syncing = False
        self.box.configure(state="normal" if self.on else "disabled",
                           border_color=BLUE if self.on else LINE, fg_color=CARD if self.on else PAGE)


class App(ctk.CTk):
    def __init__(self):
        super().__init__(fg_color=PAGE)
        self.title("SSA Rarity Calculator")
        try:
            self.iconbitmap(resource("assets", "icon.ico"))
        except tk.TclError:
            pass
        self.ready = False
        self.gifted = DEFAULT_GIFTED
        self.picked = []            # chosen passives
        self.p = None               # chance per roll, None when there is nothing to show
        self.last_target, self.last_honey = DEFAULT_TARGET, "1"

        page = ctk.CTkFrame(self, fg_color="transparent")
        page.pack(padx=18, pady=(12, 10))
        self.build_header(page)
        left = ctk.CTkFrame(page, fg_color="transparent")
        left.grid(row=1, column=0, sticky="n")
        right = ctk.CTkFrame(page, fg_color="transparent")
        right.grid(row=1, column=1, sticky="ns", padx=(14, 0))
        self.build_stats(left)
        self.build_passives(left)
        self.build_result(right)
        self.build_planner(right)
        self.build_footer(page)

        # clicking an empty spot finishes typing
        self.bind_all("<Button-1>", self.click_away, add="+")
        self.ready = True
        self.recalculate()

    # ------------------------------------------------------------ layout

    def card(self, parent, title, note=""):
        frame = ctk.CTkFrame(parent, fg_color=CARD, corner_radius=12, border_width=1, border_color=LINE)
        frame.pack(fill="x", pady=(0, 10))
        head = ctk.CTkFrame(frame, fg_color="transparent")
        head.pack(fill="x", padx=16, pady=(9, 3))
        label(head, title, 15, INK, True, height=22).pack(side="left")
        note_label = label(head, note, 12, MUTED, height=22)
        note_label.pack(side="right")
        body = ctk.CTkFrame(frame, fg_color="transparent")
        body.pack(fill="x", padx=2, pady=(0, 10))      # padx keeps the card border visible
        return body, note_label

    def build_header(self, page):
        bar = ctk.CTkFrame(page, fg_color="transparent")
        bar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        label(bar, "SSA Rarity Calculator", 22, INK, True).pack(side="left")
        ctk.CTkButton(bar, text="Reset", width=70, height=32, command=self.reset, font=(FONT, 13),
                      fg_color=CARD, hover_color=BLUE_SOFT, text_color=BLUE, border_width=1,
                      border_color=LINE).pack(side="right")
        self.roll_type = ctk.CTkSegmentedButton(
            bar, values=["500B (two passives)", "10B (normal)"], height=32, font=(FONT, 13),
            command=lambda _v: self.recalculate(), fg_color=LINE, unselected_color=CARD,
            unselected_hover_color=BLUE_SOFT, selected_color=BLUE_PICK, selected_hover_color=BLUE_PICK,
            text_color=INK, border_width=1)
        self.roll_type.pack(side="right", padx=(8, 14))
        self.roll_type.set("500B (two passives)")
        label(bar, "Roll type", 13, MUTED).pack(side="right", padx=(18, 0))
        step = dict(width=32, height=32, font=(FONT, 16, "bold"), fg_color=CARD, hover_color=BLUE_SOFT,
                    text_color=BLUE, text_color_disabled=FAINT, border_width=1, border_color=LINE)
        self.more = ctk.CTkButton(bar, text="+", command=lambda: self.set_gifted(self.gifted + 1), **step)
        self.more.pack(side="right")
        self.gifted_label = label(bar, str(self.gifted), 16, INK, True, width=44, anchor="center")
        self.gifted_label.pack(side="right")
        self.less = ctk.CTkButton(bar, text="\u2212", command=lambda: self.set_gifted(self.gifted - 1), **step)
        self.less.pack(side="right")
        label(bar, "Gifted bee types found", 13, MUTED).pack(side="right", padx=(0, 8))

    def build_footer(self, page):
        footer = ctk.CTkFrame(page, fg_color="transparent")
        footer.grid(row=2, column=0, columnspan=2, pady=(6, 0))
        label(footer, CREDIT, 12, MUTED, height=18).pack()
        links = ctk.CTkFrame(footer, fg_color="transparent")
        links.pack()
        for text, url in (("Check out other tools here:", GITHUB), ("Discord:", DISCORD)):
            label(links, text, 12, MUTED, height=18).pack(side="left", padx=(8, 4))
            link = ctk.CTkLabel(links, text=url, text_color=BLUE, height=18, cursor="hand2",
                                font=ctk.CTkFont(FONT, 12, underline=True))
            link.pack(side="left", padx=(0, 8))
            link.bind("<Button-1>", lambda _e, u=url: webbrowser.open(u))

    def build_stats(self, parent):
        body, self.stat_note = self.card(parent, "Stats")
        self.rows = [StatRow(self, body, stat, i) for i, stat in enumerate(STATS)]

    def build_passives(self, parent):
        body, self.passive_note = self.card(parent, "Passives")
        body.pack_configure(padx=12)
        self.tiles = {}
        for i, name in enumerate(PASSIVES):
            picture = Image.open(resource("assets", name.lower().replace(" ", "_") + ".png")).convert("RGBA")
            faded = picture.copy()
            faded.putalpha(picture.getchannel("A").point(lambda a: a * 35 // 100))
            images = [ctk.CTkImage(im, size=(46, 46)) for im in (picture, faded)]
            tile = ctk.CTkButton(body, text=name, image=images[0], compound="top", width=86, height=82,
                                 font=(FONT, 11), corner_radius=8, border_width=2, border_spacing=2,
                                 fg_color=CARD, border_color=LINE, hover_color=BLUE_SOFT, text_color=INK,
                                 text_color_disabled=FAINT, command=lambda n=name: self.toggle_passive(n))
            tile.grid(row=0, column=i, padx=2)
            self.tiles[name] = (tile, images)

    def build_result(self, parent):
        body, _ = self.card(parent, "How rare is it?")
        self.headline = label(body, "", 32, BLUE, True, height=44)
        self.headline.pack(fill="x", padx=16)
        self.summary = label(body, "", 13, MUTED, justify="left", height=38, wraplength=390)
        self.summary.pack(fill="x", padx=16)
        table = ctk.CTkFrame(body, fg_color=PAGE, corner_radius=8)
        table.pack(fill="x", padx=16, pady=(8, 0))
        table.grid_columnconfigure(0, weight=1)
        self.lines = []
        for i in range(MAX_STATS + 2):
            pad = (6 if i == 0 else 0, 6 if i == MAX_STATS + 1 else 0)
            cells = (label(table, "", 12, INK, height=20), label(table, "", 12, MUTED, height=20, width=70, anchor="e"),
                     label(table, "", 12, INK, height=20, width=90, anchor="e"))
            for column, cell in enumerate(cells):
                cell.grid(row=i, column=column, sticky="ew", padx=(10, 10) if column != 1 else 0, pady=pad)
            self.lines.append(cells)

    def build_planner(self, parent):
        body, _ = self.card(parent, "Honey planner")

        def allow_target(text):
            return bool(re.fullmatch(r"\d{0,2}(\.\d{0,2})?", text))

        def allow_honey(text):
            return bool(re.fullmatch(r"\d{0,7}(\.\d{0,5})?", text))

        row = ctk.CTkFrame(body, fg_color="transparent")
        row.pack(fill="x", padx=16)
        label(row, "I want a").pack(side="left")
        self.target = number_box(row, 66, allow_target, self.show_planner, self.leave_target)
        self.target.pack(side="left", padx=6)
        label(row, "% chance").pack(side="left")
        for text in ("99", "90", DEFAULT_TARGET, "50"):
            ctk.CTkButton(row, text=text + "%", width=44, height=26, font=(FONT, 12), fg_color=BLUE_SOFT,
                          hover_color=LINE, text_color=BLUE_DARK, corner_radius=6,
                          command=lambda t=text: self.set_target(t)).pack(side="right", padx=(4, 0))
        self.need = label(body, "", 15, INK, True, height=24)
        self.need.pack(fill="x", padx=16, pady=(5, 0))
        label(body, "63.2% is the default because it's your chance after the average number of rolls. "
                    "You can still be luckier or unluckier than that.",
              12, MUTED, justify="left", wraplength=390, height=34).pack(fill="x", padx=16)

        tk.Frame(body, bg=LINE, height=1).pack(fill="x", padx=16, pady=8)

        row = ctk.CTkFrame(body, fg_color="transparent")
        row.pack(fill="x", padx=16)
        label(row, "I have").pack(side="left")
        self.honey = number_box(row, 110, allow_honey, self.show_planner, self.leave_honey)
        self.honey.pack(side="left", padx=6)
        label(row, "quadrillion honey").pack(side="left")
        label(row, "400T = 0.4", 12, MUTED).pack(side="right")
        self.odds = label(body, "", 15, INK, True, height=24)
        self.odds.pack(fill="x", padx=16, pady=(5, 0))

        self.target.var.set(self.last_target)
        self.honey.var.set(self.last_honey)

    # ------------------------------------------------------------ actions

    def click_away(self, event):
        # Entries keep focus; a click anywhere else moves it to the window.
        if isinstance(event.widget, tk.Misc) and not isinstance(event.widget, tk.Entry):
            if isinstance(self.focus_get(), tk.Entry):
                self.focus_set()

    def set_gifted(self, count):
        self.gifted = max(MIN_GIFTED, min(MAX_GIFTED, count))
        self.gifted_label.configure(text="50+" if self.gifted == MAX_GIFTED else str(self.gifted))
        self.less.configure(state="disabled" if self.gifted == MIN_GIFTED else "normal")
        self.more.configure(state="disabled" if self.gifted == MAX_GIFTED else "normal")
        self.recalculate()

    def toggle_passive(self, name):
        if name in self.picked:
            self.picked.remove(name)
        elif len(self.picked) < MAX_PASSIVES:
            self.picked.append(name)
        full = len(self.picked) == MAX_PASSIVES
        for other, (tile, images) in self.tiles.items():
            chosen = other in self.picked
            faded = full and not chosen
            tile.configure(fg_color=BLUE_SOFT if chosen else CARD, border_color=BLUE if chosen else LINE,
                           image=images[faded], state="disabled" if faded else "normal")
        self.recalculate()

    def selection_changed(self):
        full = sum(row.on for row in self.rows) >= MAX_STATS
        for row in self.rows:
            row.set_blocked(full and not row.on)
        self.recalculate()

    def set_target(self, text):
        self.last_target = text
        self.target.var.set(text)

    def leave_target(self):
        try:
            ok = float(self.target.var.get()) > 0
        except ValueError:
            ok = False
        self.last_target = self.target.var.get() if ok else self.last_target
        self.target.var.set(self.last_target)

    def leave_honey(self):
        try:
            float(self.honey.var.get())
            self.last_honey = self.honey.var.get()
        except ValueError:
            self.honey.var.set(self.last_honey)

    def reset(self):
        self.focus_set()
        self.ready = False
        for row in self.rows:
            row.value = row.low
            row.turn_off()
        for name in list(self.picked):
            self.toggle_passive(name)
        self.roll_type.set("500B (two passives)")
        self.set_target(DEFAULT_TARGET)
        self.last_honey = "1"
        self.honey.var.set("1")
        self.ready = True
        self.set_gifted(DEFAULT_GIFTED)

    # ------------------------------------------------------------ results

    @property
    def double(self):
        return self.roll_type.get().startswith("500B")

    def recalculate(self):
        if not self.ready:
            return
        rows = [row for row in self.rows if row.on]
        self.stat_note.configure(text=f"{len(rows)} of {MAX_STATS} picked")
        self.passive_note.configure(text=f"{len(self.picked)} of {MAX_PASSIVES} picked")

        unfinished = next((row for row in rows if row.current() is None), None)
        if unfinished:
            stat = unfinished.stat
            self.show_nothing("Keep typing...", f"{stat} goes from {value_text(stat, unfinished.low)} "
                                                f"to {value_text(stat, unfinished.high)}.")
            return
        if not rows and not self.picked:
            self.show_nothing("Pick your stats", "Tick the stats on your SSA, set their values, then "
                                                 "click its passives. You can leave out any you don't care about.")
            return

        table, p = [], 1.0
        if rows:
            chance = chance_of_stats(len(rows))
            p *= chance
            table.append(("Rolling this stat" if len(rows) == 1 else f"Rolling these {len(rows)} stats", chance))
        for row in rows:
            chance = chance_at_least(row.stat, row.current(), self.gifted)
            p *= chance
            value = value_text(row.stat, row.current())
            table.append((f"{row.stat} {value}" + ("" if row.current() == row.high else " or more"), chance))
        if self.picked:
            chance = chance_of_passives(len(self.picked), self.double)
            p *= chance
            table.append((" + ".join(self.picked), chance))

        self.p = p
        cost = COST_DOUBLE if self.double else COST_NORMAL
        self.headline.configure(text=one_in(p), text_color=BLUE)
        note = f"{percent(p)} per roll for this SSA or better.\n"
        if len(self.picked) == 1 and self.double:
            note += f"Counts any double with {self.picked[0]}. For a single, use 10B."
        else:
            note += f"Average cost: {big(cost / p)} honey."
        self.summary.configure(text=note)
        self.fill_table(table)
        self.show_planner()

    def show_nothing(self, headline, text):
        self.p = None
        self.headline.configure(text=headline, text_color=FAINT)
        self.summary.configure(text=text)
        self.fill_table([])
        self.show_planner()

    def fill_table(self, table):
        for i, cells in enumerate(self.lines):
            name, chance = table[i] if i < len(table) else ("", None)
            texts = (name, "", "") if chance is None else (name, percent(chance), one_in(chance))
            for cell, text in zip(cells, texts):
                if cell.cget("text") != text:
                    cell.configure(text=text)

    def show_planner(self):
        if not self.ready:
            return
        if self.p is None:
            self.need.configure(text="Waiting for your stats", text_color=FAINT)
            self.odds.configure(text="Waiting for your stats", text_color=FAINT)
            return
        cost = COST_DOUBLE if self.double else COST_NORMAL
        try:
            target = float(self.target.var.get()) / 100
        except ValueError:
            target = 0
        if target > 0:
            rolls = rolls_for_chance(self.p, target)
            self.need.configure(text=f"{big(rolls)} roll{'s' * (rolls != 1)}  =  {big(rolls * cost)} honey",
                                text_color=INK)
        else:
            self.need.configure(text="Enter a chance from 0.01 to 99.99", text_color=AMBER)
        try:
            honey = float(self.honey.var.get())
        except ValueError:
            self.odds.configure(text="Enter how much honey you have", text_color=AMBER)
            return
        rolls = math.floor(honey * QUADRILLION / cost + 1e-6)
        chance = chance_after_rolls(self.p, rolls)
        if self.p < 1:
            chance = min(chance, 0.99999)       # never promise 100%
        if rolls < 1:
            self.odds.configure(text=f"Not enough for one {'500B' if self.double else '10B'} roll", text_color=AMBER)
        else:
            self.odds.configure(text=f"{percent(chance)} chance  "
                                     f"({big(rolls)} roll{'s' * (rolls != 1)})", text_color=INK)


def usable_screen():
    """(width, height, scale) of the main screen without the taskbar, in real pixels."""
    try:
        area = wintypes.RECT()
        ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(area), 0)
        scale = ctypes.windll.user32.GetDpiForSystem() / 96
        if area.right > area.left and area.bottom > area.top:
            return area.right - area.left, area.bottom - area.top, scale
    except (AttributeError, OSError):       # Windows before 10
        pass
    return 1920, 1040, 1.0


def main():
    ctk.set_appearance_mode("light")
    ctk.ScalingTracker.activate_high_dpi_awareness()
    # Shrink to fit small screens. Must happen before the window is created.
    screen_w, screen_h, scale = usable_screen()
    fit = min(1.0, (screen_w - 16) / (FULL_W * scale), (screen_h - 40) / (FULL_H * scale))
    ctk.set_widget_scaling(max(fit, 0.5))
    app = App()
    app.update_idletasks()
    width, height = app.winfo_reqwidth(), app.winfo_reqheight()
    dpi = ctk.ScalingTracker.get_window_scaling(app)
    app.geometry(f"{math.ceil(width / dpi)}x{math.ceil(height / dpi)}"
                 f"+{max(0, (screen_w - width) // 2)}+{max(0, (screen_h - height - 32) // 2)}")
    app.resizable(False, False)
    app.mainloop()


if __name__ == "__main__":
    main()
