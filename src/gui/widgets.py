# reusable widgets in the gui style
# they are made from plain tk frames and labels because normal tk buttons
# ignore background colours on macOS

import tkinter as tk
from tkinter import ttk

import pandas as pd

from src.gui import theme
from src.gui.theme import BORDER, FONTS, INK, MUTED, PAPER, PAPER_ALT, SHADOW


def make_label(parent, text="", kind="body", **options):
    colour = MUTED if kind == "muted" else INK
    return tk.Label(parent, text=text, bg=parent["bg"], fg=colour, font=FONTS[kind],
                    justify="left", anchor="w", **options)


class ShadowBox(tk.Frame):
    # a box with a black border and a hard shadow, content goes in self.inner
    # "pressed" hides the shadow and moves the box onto it (used for clicked / selected things)

    def __init__(self, parent, color=PAPER, border=BORDER, shadow=SHADOW):
        super().__init__(parent, bg=parent["bg"])
        self.shadow = shadow
        self.edge = tk.Frame(self, bg=INK)
        self.inner = tk.Frame(self.edge, bg=color)
        self.inner.pack(fill="both", expand=True, padx=border, pady=border)
        self.right_shadow = tk.Frame(self, bg=INK, width=shadow)
        self.bottom_shadow = tk.Frame(self, bg=INK, height=shadow)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        self.set_state("raised")

    def set_state(self, state):
        if state == "raised":
            self.edge.grid(row=0, column=0, sticky="nsew", padx=0, pady=0)
            self.right_shadow.grid(row=0, column=1, sticky="ns", pady=(self.shadow, 0))
            self.bottom_shadow.grid(row=1, column=0, columnspan=2, sticky="ew", padx=(self.shadow, 0))
        else:
            self.right_shadow.grid_remove()
            self.bottom_shadow.grid_remove()
            self.edge.grid(row=0, column=0, sticky="nsew", padx=(self.shadow, 0), pady=(self.shadow, 0))

    def set_color(self, color):
        self.inner.configure(bg=color)
        for child in self.inner.winfo_children():
            if isinstance(child, tk.Label):
                child.configure(bg=color)


class BrutalButton(ShadowBox):
    def __init__(self, parent, text, command, color=theme.PINK, small=False, anchor="center"):
        super().__init__(parent, color=color, shadow=4 if small else SHADOW)
        self.command = command
        self.color = color
        self.enabled = True
        self.label = tk.Label(self.inner, text=text, bg=color, fg=INK, cursor="hand2", anchor=anchor,
                              font=FONTS["button_small" if small else "button"],
                              padx=12 if small else 22, pady=4 if small else 10)
        self.label.pack(fill="both", expand=True)
        self.label.bind("<ButtonPress-1>", self.pressed)
        self.label.bind("<ButtonRelease-1>", self.released)

    def pressed(self, event):
        if self.enabled:
            self.set_state("pressed")

    def released(self, event):
        if not self.enabled:
            return
        self.set_state("raised")
        # only counts as a click if the mouse is still on the button
        if 0 <= event.x <= self.label.winfo_width() and 0 <= event.y <= self.label.winfo_height():
            self.command()

    def set_enabled(self, enabled):
        self.enabled = enabled
        self.set_color(self.color if enabled else theme.GREY)
        self.label.configure(fg=INK if enabled else "#7a7a7a", cursor="hand2" if enabled else "arrow")
        self.set_state("raised" if enabled else "pressed")


class ChoiceGroup(tk.Frame):
    # a row of toggle buttons where only one can be chosen, the value goes in `variable`

    def __init__(self, parent, variable, options, color=theme.YELLOW):
        super().__init__(parent, bg=parent["bg"])
        self.variable = variable
        self.color = color
        self.boxes = {}
        for value, text in options:
            box = ShadowBox(self, color=PAPER, shadow=4)
            label = tk.Label(box.inner, text=text, bg=PAPER, fg=INK, font=FONTS["choice"],
                             padx=14, pady=7, cursor="hand2")
            label.pack()
            label.bind("<Button-1>", lambda event, value=value: self.variable.set(value))
            box.pack(side="left", padx=(0, 10))
            self.boxes[value] = box
        self.variable.trace_add("write", lambda *args: self.refresh())
        self.refresh()

    def refresh(self):
        for value, box in self.boxes.items():
            chosen = value == self.variable.get()
            box.set_color(self.color if chosen else PAPER)
            box.set_state("pressed" if chosen else "raised")


class Badge(tk.Frame):
    # a short message in a coloured box, e.g. green when something worked or red for an error
    COLOURS = {"info": PAPER, "working": theme.CYAN, "success": theme.LIME, "error": theme.RED}

    def __init__(self, parent):
        super().__init__(parent, bg=parent["bg"])
        self.edge = tk.Frame(self, bg=INK)
        self.label = tk.Label(self.edge, text="", bg=PAPER, fg=INK, font=FONTS["button_small"],
                              padx=10, pady=4, wraplength=220, justify="left")
        self.label.pack(padx=2, pady=2)

    def show(self, text, kind="info"):
        if not text:
            self.edge.pack_forget()
            self.configure(width=1, height=1)  # an empty frame keeps its old size otherwise
            return
        self.label.configure(text=text, bg=self.COLOURS.get(kind, PAPER))
        self.edge.pack(anchor="e", pady=(0, 10))


def bordered_entry(parent, width=10, **options):
    # text box with a thick black border, returns (frame to place, entry)
    frame = tk.Frame(parent, bg=INK)
    entry = tk.Entry(frame, width=width, font=FONTS["entry"], relief="flat", bg=PAPER, fg=INK,
                     insertbackground=INK, highlightthickness=0, **options)
    entry.pack(padx=BORDER, pady=BORDER, ipady=5, ipadx=4, fill="x")
    return frame, entry


class ResultsTable(tk.Frame):
    # a table for a DataFrame with a rank column

    def __init__(self, parent, height=10):
        super().__init__(parent, bg=INK)
        inside = tk.Frame(self, bg=PAPER)
        inside.pack(fill="both", expand=True, padx=2, pady=2)
        self.tree = ttk.Treeview(inside, show="headings", height=height, selectmode="browse")
        scrollbar = ttk.Scrollbar(inside, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.tree.tag_configure("odd", background=PAPER_ALT)

    def clear(self):
        self.tree.delete(*self.tree.get_children())

    def show(self, table, columns):
        # columns: list of (column, heading, width, number format or None for text)
        self.clear()
        self.tree["columns"] = ["rank"] + [column for column, _, _, _ in columns]
        self.tree.heading("rank", text="#", anchor="center")
        self.tree.column("rank", width=50, anchor="center", stretch=False)
        for column, heading, width, number_format in columns:
            anchor = "e" if number_format else "w"
            self.tree.heading(column, text=heading.upper(), anchor=anchor)
            self.tree.column(column, width=width, anchor=anchor)

        for position, row in enumerate(table.to_dict("records"), start=1):
            values = [position]
            for column, _, _, number_format in columns:
                value = row[column]
                if pd.isna(value):
                    values.append("-")
                elif number_format:
                    values.append(number_format.format(value))
                else:
                    values.append(value)
            self.tree.insert("", "end", values=values, tags=("odd",) if position % 2 == 0 else ())
        self.tree.yview_moveto(0)

    def selected_value(self, column):
        selection = self.tree.selection()
        return self.tree.set(selection[0], column) if selection else None


class PlayerPicker(tk.Frame):
    # search box with a drop down list of matching player names
    # only names in the data are accepted, selected_player() is None for anything else

    MAX_SUGGESTIONS = 50
    VISIBLE_ROWS = 8

    def __init__(self, parent, on_submit=None):
        super().__init__(parent, bg=parent["bg"])
        self.on_submit = on_submit
        self.names = []
        self.lowercase_names = []
        self.name_set = set()
        self.lowercase_lookup = {}

        self.text = tk.StringVar()
        self.entry_frame, self.entry = bordered_entry(self, width=24, textvariable=self.text)
        self.entry_frame.pack(fill="x")
        self.hint = make_label(self, "Type at least 2 letters of a username.", "muted")
        self.hint.pack(fill="x", pady=(6, 0))

        # the drop down belongs to the whole window so it can float over the widgets below
        self.dropdown = tk.Frame(self.winfo_toplevel(), bg=INK)
        self.suggestions = tk.Listbox(self.dropdown, height=self.VISIBLE_ROWS, activestyle="none",
                                      exportselection=False, relief="flat", borderwidth=0, highlightthickness=0,
                                      bg=PAPER, fg=INK, font=FONTS["table"],
                                      selectbackground=theme.YELLOW, selectforeground=INK)
        self.suggestions.pack(fill="both", padx=BORDER, pady=BORDER)

        self.text.trace_add("write", lambda *args: self.text_changed())
        self.entry.bind("<Return>", lambda event: self.submit())
        self.entry.bind("<Down>", self.move_into_list)
        self.entry.bind("<Escape>", lambda event: self.hide_dropdown())
        self.entry.bind("<FocusOut>", lambda event: self.after(200, self.hide_if_not_focused))
        self.suggestions.bind("<ButtonRelease-1>", lambda event: self.choose_highlighted())
        self.suggestions.bind("<Return>", lambda event: self.choose_highlighted())
        self.suggestions.bind("<Escape>", lambda event: self.hide_dropdown())
        self.suggestions.bind("<FocusOut>", lambda event: self.after(200, self.hide_if_not_focused))

    def set_players(self, names):
        self.names = names
        self.lowercase_names = [name.lower() for name in names]
        self.name_set = set(names)
        self.lowercase_lookup = {name.lower(): name for name in names}
        self.set_player("")

    def set_player(self, name):
        self.text.set(name)
        self.entry.icursor("end")
        self.hide_dropdown()

    def selected_player(self):
        typed = self.text.get().strip()
        if typed in self.name_set:
            return typed
        return self.lowercase_lookup.get(typed.lower())  # case does not matter

    def matching_names(self, typed):
        # names starting with the text first, then names containing it
        starts, contains = [], []
        for name, lower in zip(self.names, self.lowercase_names):
            if lower.startswith(typed):
                starts.append(name)
                if len(starts) >= self.MAX_SUGGESTIONS:
                    break
            elif typed in lower:
                contains.append(name)
        return (starts + contains)[:self.MAX_SUGGESTIONS]

    def text_changed(self):
        typed = self.text.get().strip().lower()
        matches = self.matching_names(typed) if len(typed) >= 2 else []
        player = self.selected_player()

        self.suggestions.delete(0, "end")
        for name in matches:
            self.suggestions.insert("end", name)
        if matches and self.entry == self.focus_get() and matches != [player]:
            self.suggestions.configure(height=min(self.VISIBLE_ROWS, len(matches)))
            self.show_dropdown()
        else:
            self.hide_dropdown()

        if player:
            self.hint.configure(text=f"✓ {player} is in the dataset", fg=theme.SUCCESS_TEXT, font=FONTS["label"])
        elif len(typed) < 2:
            self.hint.configure(text="Type at least 2 letters of a username.", fg=MUTED, font=FONTS["muted"])
        elif not matches:
            self.hint.configure(text="✗ No player with that name in this dataset.", fg=theme.ERROR_TEXT,
                                font=FONTS["label"])
        else:
            more = "+" if len(matches) == self.MAX_SUGGESTIONS else ""
            self.hint.configure(text=f"{len(matches)}{more} matching players: pick one from the list.",
                                fg=MUTED, font=FONTS["muted"])

    def show_dropdown(self):
        self.dropdown.place(in_=self.entry_frame, relx=0, rely=1.0, y=4, relwidth=1.0)
        self.dropdown.lift()

    def hide_dropdown(self):
        self.dropdown.place_forget()

    def hide_if_not_focused(self):
        if self.focus_get() not in (self.entry, self.suggestions):
            self.hide_dropdown()

    def choose_highlighted(self):
        selection = self.suggestions.curselection()
        if selection:
            self.set_player(self.suggestions.get(selection[0]))
            self.entry.focus_set()

    def move_into_list(self, event=None):
        if self.suggestions.size() > 0:
            self.show_dropdown()
            self.suggestions.focus_set()
            self.suggestions.selection_clear(0, "end")
            self.suggestions.selection_set(0)
            self.suggestions.activate(0)
        return "break"

    def submit(self):
        self.hide_dropdown()
        if self.on_submit:
            self.on_submit()
