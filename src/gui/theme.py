# colours, fonts and ttk styles for the gui ("neobrutalist" look: thick black borders,
# hard shadows, flat bright colours)

from tkinter import font, ttk

INK = "#000000"
CREAM = "#fff4e0"
PAPER = "#ffffff"
PAPER_ALT = "#fff9ee"
YELLOW = "#ffd23f"
PINK = "#ff90e8"
CYAN = "#7df9ff"
LIME = "#b8f46c"
RED = "#ff6b6b"
GREY = "#d9d9d9"
MUTED = "#4a4a4a"
SUCCESS_TEXT = "#0f7a36"
ERROR_TEXT = "#c0262d"

BORDER = 3
SHADOW = 6

FONTS = {}  # filled in by setup_theme, fonts need a window to exist first


def first_available(names, available):
    for name in names:
        if name in available:
            return name
    return "TkDefaultFont"


def setup_theme(root):
    available = set(font.families(root))
    display = first_available(["Archivo Black", "Arial Black", "Helvetica Neue", "Arial"], available)
    body = first_available(["Helvetica Neue", "Segoe UI", "Helvetica", "Arial", "DejaVu Sans"], available)
    mono = first_available(["Menlo", "Consolas", "DejaVu Sans Mono", "Courier New", "Courier"], available)
    FONTS.update({
        "app_title": (display, 20), "title": (display, 24),
        "label": (body, 12, "bold"), "body": (body, 14), "muted": (body, 13),
        "button": (body, 14, "bold"), "button_small": (body, 12, "bold"), "choice": (body, 13, "bold"),
        "nav": (body, 14, "bold"), "profile": (body, 15, "bold"), "entry": (body, 15),
        "table": (body, 13), "table_heading": (body, 12, "bold"),
        "section": (mono, 11, "bold"), "mono": (mono, 13), "status": (mono, 12, "bold"),
    })

    root.configure(background=CREAM)
    style = ttk.Style(root)
    style.theme_use("clam")  # the only built in theme where everything can be coloured

    style.configure("Treeview", background=PAPER, fieldbackground=PAPER, foreground=INK,
                    rowheight=28, font=FONTS["table"], borderwidth=0, relief="flat")
    style.map("Treeview", background=[("selected", PINK)], foreground=[("selected", INK)])
    style.configure("Treeview.Heading", background=YELLOW, foreground=INK, font=FONTS["table_heading"],
                    relief="flat", borderwidth=2, bordercolor=INK, lightcolor=YELLOW, darkcolor=YELLOW,
                    padding=(8, 6))
    style.map("Treeview.Heading", background=[("active", YELLOW)])
    for orientation in ("Vertical", "Horizontal"):
        style.configure(f"{orientation}.TScrollbar", troughcolor=CREAM, background=YELLOW, bordercolor=INK,
                        arrowcolor=INK, lightcolor=YELLOW, darkcolor=YELLOW, gripcount=0, arrowsize=16)
        style.map(f"{orientation}.TScrollbar", background=[("active", PINK)])
    style.configure("Brutal.Horizontal.TProgressbar", troughcolor=PAPER, background=LIME, bordercolor=INK,
                    lightcolor=LIME, darkcolor=LIME, thickness=14)


def style_chart(figure, bar_outline=1.6):
    # matplotlib charts in the same style: black frame, yellow bars with black outlines
    figure.set_facecolor(PAPER)
    for axes in figure.axes:
        axes.set_facecolor(PAPER_ALT)
        for spine in axes.spines.values():
            spine.set_visible(True)
            spine.set_color(INK)
            spine.set_linewidth(2.5)
        for bar in axes.patches:
            bar.set_facecolor(YELLOW)
            bar.set_edgecolor(INK)
            bar.set_linewidth(bar_outline)
        axes.grid(axis="y", color=INK, alpha=0.12, linestyle="--")
        axes.tick_params(colors=INK, width=2, labelsize=10)
        axes.title.set_fontweight("bold")
        axes.title.set_fontsize(12)
