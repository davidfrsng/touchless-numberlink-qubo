"""Tkinter-Editor fuer Flow-Free-Instanzen.

Gittergroesse + Farbanzahl waehlen, Endpunkte per Klick setzen (Linksklick:
aktive Farbe setzen, Rechtsklick: Zelle leeren), dann speichern. Die Datei wird
im exakten data/-Format geschrieben (siehe render_instance_source), sodass sie
von load_instance/solve_sat/build_qubo etc. unveraendert genutzt werden kann.

Optionaler Solvability-Check beim Speichern nutzt denselben SAT-Solver
(Glucose3 + CEGAR, src/sat/sat_solver.solve_sat) wie die uebrige BA.
"""
import io
import sys
import types
import contextlib
from pathlib import Path

import tkinter as tk
from tkinter import messagebox

ROOT = Path(__file__).resolve().parent.parent.parent
DATA = ROOT / "data"
SRC = ROOT / "src"

# Master-Palette (Name, Hex, Kuerzel). Kuerzel paarweise verschieden. Es werden
# immer die ersten NUM_COLORS Eintraege benutzt - konsistent mit den bestehenden
# Instanzen (Yellow/Blue/Green/Red/Orange ...).
PALETTE = [
    ("Yellow",  "#F5E642", "Y"),
    ("Blue",    "#4287F5", "B"),
    ("Green",   "#42F54E", "G"),
    ("Red",     "#F54242", "R"),
    ("Orange",  "#F5A442", "O"),
    ("Pink",    "#F542C8", "P"),
    ("Cyan",    "#42E6F5", "C"),
    ("Magenta", "#B042F5", "M"),
    ("Violet",  "#8A2BE2", "V"),
    ("Salmon",  "#FA8072", "S"),
    ("Lime",    "#A6F542", "L"),
    ("Teal",    "#1FB5A1", "T"),
]
MAX_COLORS = len(PALETTE)

FUNCTIONS_BLOCK = '''
def cell_index(x, y):
    return y * WIDTH + x

def variable_index(x, y, c):
    return cell_index(x, y) * NUM_COLORS + c

def neighbors(x, y):
    result = []
    for dx, dy in [(-1,0),(1,0),(0,-1),(0,1)]:
        nx, ny = x+dx, y+dy
        if 0 <= nx < WIDTH and 0 <= ny < HEIGHT:
            result.append((nx, ny))
    return result

def is_endpoint(x, y, c):
    return (x, y) in ENDPOINTS.get(c, [])

def get_endpoint_color(x, y):
    for c, pts in ENDPOINTS.items():
        if (x, y) in pts:
            return c
    return None
'''


def provenance_line(source, width, height, n):
    """Kopfzeile mit der Herkunft der Instanz.
    source: {"kind": "game" | "self", "pack": str, "level": str}; None = selbst
    erstellt (z.B. im Test_Program gezeichnete Puzzles)."""
    size = f"{width}x{height}, {n} colors"
    if source is None or source.get("kind") != "game":
        return f"# Self-created instance, NOT from the Flow Free app, {size}"
    pack = source.get("pack", "").strip()
    level = source.get("level", "").strip()
    if pack and level:
        where = f"pack: {pack}, level: {level}"
    elif pack:
        where = f"pack: {pack}, level not recorded"
    elif level:
        where = f"level {level}, pack not recorded"
    else:
        where = "pack/level not recorded"
    return (f"# Flow Free instance, transcribed from the Flow Free app "
            f"({where}), {size}")


def render_instance_source(width, height, used_colors, endpoints, source=None):
    """Erzeugt den vollstaendigen Quelltext einer Instanz-Datei (str).
    used_colors: Liste [(name, hex, short)] (Index = Farb-ID).
    endpoints:   {farb_id: [(x1,y1), (x2,y2)]}.
    source:      Herkunft fuer die Kopfzeile, siehe provenance_line."""
    n = len(used_colors)
    const = [name.upper() for name, _, _ in used_colors]
    cell_short = {}
    for c, pts in endpoints.items():
        for p in pts:
            cell_short[p] = used_colors[c][2]

    L = [provenance_line(source, width, height, n),
         "#"]
    for y in range(height):
        row = "#  " + "  ".join(cell_short.get((x, y), ".")
                                for x in range(width))
        L.append(row)
    L += ["#",
          "# Koordinaten: (x, y), x = Spalte, y = Zeile, (0,0) = oben-links",
          "",
          f"WIDTH      = {width}",
          f"HEIGHT     = {height}",
          f"NUM_COLORS = {n}",
          "",
          "# Farben als Konstanten"]
    for i, name in enumerate(const):
        L.append(f"{name} = {i}")
    L += ["", "COLOR_NAMES = {"]
    for i, (name, _, _) in enumerate(used_colors):
        L.append(f'    {const[i]}: "{name}",')
    L += ["}", "", "COLOR_HEX = {"]
    for i, (_, hx, _) in enumerate(used_colors):
        L.append(f'    {const[i]}: "{hx}",')
    L += ["}", "", "# Endpunkte: { farbe: [(x1,y1), (x2,y2)] }", "ENDPOINTS = {"]
    for i in range(n):
        p = endpoints[i]
        L.append(f"    {const[i]}: [{p[0]}, {p[1]}],")
    L.append("}")
    L.append(FUNCTIONS_BLOCK.rstrip("\n"))

    short_items = ", ".join(f'{const[i]}:"{used_colors[i][2]}"' for i in range(n))
    L += ['', 'if __name__ == "__main__":',
          '    print(f"Instanz: {WIDTH}x{HEIGHT}, {NUM_COLORS} Farben")',
          '    print(f"Gesamtvariablen: {WIDTH * HEIGHT * NUM_COLORS}")',
          '    print()',
          '    for c, pts in ENDPOINTS.items():',
          '        print(f"  {COLOR_NAMES[c]:8s}: {pts[0]} -> {pts[1]}")',
          '    print()',
          '    print("Gitter:")',
          f'    short = {{{short_items}}}',
          '    for y in range(HEIGHT):',
          '        row = ""',
          '        for x in range(WIDTH):',
          '            c = get_endpoint_color(x, y)',
          '            row += (short[c] if c is not None else ".") + "  "',
          '        print(" ", row)',
          '']
    return "\n".join(L)


def check_solvable(width, height, used_colors, endpoints):
    """Solvability via SAT (Glucose3 + CEGAR). Liefert True/False/None
    (None = Solver nicht verfuegbar)."""
    try:
        if str(SRC / "sat") not in sys.path:
            sys.path.insert(0, str(SRC / "sat"))
        from sat_solver import solve_sat

        def neighbors(x, y):
            out = []
            for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
                nx, ny = x + dx, y + dy
                if 0 <= nx < width and 0 <= ny < height:
                    out.append((nx, ny))
            return out

        def is_endpoint(x, y, c):
            return (x, y) in endpoints.get(c, [])

        inst = types.SimpleNamespace(
            WIDTH=width, HEIGHT=height, NUM_COLORS=len(used_colors),
            ENDPOINTS=endpoints, neighbors=neighbors, is_endpoint=is_endpoint)
        with contextlib.redirect_stdout(io.StringIO()):
            sol, _, _ = solve_sat(inst)
        return sol is not None
    except Exception:
        return None


def _endpoint_signature(width, height, endpoints):
    """Farb-AGNOSTISCHE Signatur eines Puzzles: Gittergroesse + Menge der
    Endpunkt-Paare (Paar als ungeordnete 2er-Menge, Farbzuordnung egal).
    Zwei Instanzen mit gleicher Signatur sind dasselbe Flow-Free-Raetsel."""
    pairs = frozenset(frozenset(map(tuple, pts)) for pts in endpoints.values())
    return (width, height, pairs)


def find_duplicate(width, height, endpoints):
    """Sucht in data/<WxH>/*/v*.py eine Instanz mit identischer Endpunkt-
    Signatur. Gibt den relativen Pfad (str) der ersten Uebereinstimmung oder None."""
    import importlib.util
    target = _endpoint_signature(width, height, endpoints)
    for p in sorted((DATA / f"{width}x{height}").glob("*/v*.py")):
        try:
            spec = importlib.util.spec_from_file_location("dup_check", p)
            m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
            sig = _endpoint_signature(m.WIDTH, m.HEIGHT, m.ENDPOINTS)
        except Exception:
            continue
        if sig == target:
            return str(p.relative_to(ROOT))
    return None


def next_version(folder):
    """Naechste freie vN.py-Nummer in folder."""
    n = 0
    if folder.exists():
        for p in folder.glob("v*.py"):
            try:
                n = max(n, int(p.stem[1:]))
            except ValueError:
                pass
    return f"v{n + 1}"


class EditorApp:
    def __init__(self, root):
        self.root = root
        root.title("Flow-Free Instanz-Editor")
        self.active = 0
        self.endpoints = {}          # farb_id -> [(x,y), ...]
        self.cells = {}              # (x,y) -> Button
        self.palette_btns = []

        top = tk.Frame(root, padx=8, pady=8)
        top.pack(fill="x")
        tk.Label(top, text="Breite").grid(row=0, column=0)
        self.w_var = tk.IntVar(value=5)
        tk.Spinbox(top, from_=2, to=12, width=4, textvariable=self.w_var).grid(
            row=0, column=1, padx=(2, 10))
        tk.Label(top, text="Hoehe").grid(row=0, column=2)
        self.h_var = tk.IntVar(value=5)
        tk.Spinbox(top, from_=2, to=12, width=4, textvariable=self.h_var).grid(
            row=0, column=3, padx=(2, 10))
        tk.Label(top, text="Farben").grid(row=0, column=4)
        self.c_var = tk.IntVar(value=5)
        tk.Spinbox(top, from_=1, to=MAX_COLORS, width=4,
                   textvariable=self.c_var).grid(row=0, column=5, padx=(2, 10))
        tk.Button(top, text="Neues Gitter", command=self.rebuild).grid(
            row=0, column=6, padx=6)

        self.pal_frame = tk.Frame(root, padx=8)
        self.pal_frame.pack(fill="x")
        self.grid_frame = tk.Frame(root, padx=8, pady=8)
        self.grid_frame.pack()

        bottom = tk.Frame(root, padx=8, pady=8)
        bottom.pack(fill="x")
        tk.Label(bottom, text="Kategorie").grid(row=0, column=0)
        self.cat_var = tk.StringVar(value="normal")
        tk.Entry(bottom, width=10, textvariable=self.cat_var).grid(
            row=0, column=1, padx=(2, 10))
        tk.Label(bottom, text="(Version wird automatisch vergeben)").grid(
            row=0, column=2, padx=(0, 10))
        tk.Button(bottom, text="Speichern", command=self.save).grid(
            row=0, column=3, padx=6)

        # Herkunft -> Kopfzeile der Instanz-Datei (siehe provenance_line)
        origin = tk.Frame(root, padx=8, pady=4)
        origin.pack(fill="x")
        tk.Label(origin, text="Herkunft").grid(row=0, column=0)
        self.kind_var = tk.StringVar(value="game")
        tk.Radiobutton(origin, text="aus dem Spiel", value="game",
                       variable=self.kind_var).grid(row=0, column=1)
        tk.Radiobutton(origin, text="selbst erstellt", value="self",
                       variable=self.kind_var).grid(row=0, column=2, padx=(0, 10))
        tk.Label(origin, text="Pack").grid(row=0, column=3)
        self.pack_var = tk.StringVar(value="")
        tk.Entry(origin, width=16, textvariable=self.pack_var).grid(
            row=0, column=4, padx=(2, 10))
        tk.Label(origin, text="Level").grid(row=0, column=5)
        self.level_var = tk.StringVar(value="")
        tk.Entry(origin, width=6, textvariable=self.level_var).grid(
            row=0, column=6, padx=(2, 10))

        self.status = tk.Label(root, text="", anchor="w", justify="left",
                               padx=8, pady=4)
        self.status.pack(fill="x")

        self.rebuild()

    # ---- UI-Aufbau ----
    def rebuild(self):
        self.endpoints = {c: [] for c in range(self.c_var.get())}
        self.active = 0
        for w in self.pal_frame.winfo_children():
            w.destroy()
        for w in self.grid_frame.winfo_children():
            w.destroy()
        self.cells = {}
        self.palette_btns = []
        for c in range(self.c_var.get()):
            name, hx, short = PALETTE[c]
            b = tk.Button(self.pal_frame, text=f"{short} {name}", bg=hx,
                          width=10, command=lambda i=c: self.pick(i))
            b.grid(row=0, column=c, padx=2, pady=4)
            self.palette_btns.append(b)
        for y in range(self.h_var.get()):
            for x in range(self.w_var.get()):
                b = tk.Button(self.grid_frame, text="", width=3, height=1,
                              bg="#FFFFFF",
                              command=lambda xx=x, yy=y: self.place(xx, yy))
                b.grid(row=y, column=x, padx=1, pady=1)
                b.bind("<Button-3>", lambda e, xx=x, yy=y: self.erase(xx, yy))
                self.cells[(x, y)] = b
        self.pick(0)
        self.refresh()

    def pick(self, c):
        self.active = c
        for i, b in enumerate(self.palette_btns):
            b.config(relief="sunken" if i == c else "raised")
        self.refresh()

    # ---- Endpunkt-Logik ----
    def _color_at(self, x, y):
        for c, pts in self.endpoints.items():
            if (x, y) in pts:
                return c
        return None

    def place(self, x, y):
        existing = self._color_at(x, y)
        if existing == self.active:
            self.endpoints[self.active].remove((x, y))
        elif existing is None and len(self.endpoints[self.active]) < 2:
            self.endpoints[self.active].append((x, y))
        self.render_cells()
        self.refresh()

    def erase(self, x, y):
        c = self._color_at(x, y)
        if c is not None:
            self.endpoints[c].remove((x, y))
        self.render_cells()
        self.refresh()

    def render_cells(self):
        for (x, y), b in self.cells.items():
            c = self._color_at(x, y)
            if c is None:
                b.config(bg="#FFFFFF", text="")
            else:
                b.config(bg=PALETTE[c][1], text=PALETTE[c][2])

    def refresh(self):
        parts = []
        for c in range(self.c_var.get()):
            parts.append(f"{PALETTE[c][2]}:{len(self.endpoints[c])}/2")
        ready = all(len(self.endpoints[c]) == 2
                    for c in range(self.c_var.get()))
        self.status.config(
            text=("Endpunkte " + "  ".join(parts) +
                  ("   [bereit zum Speichern]" if ready else
                   "   [jede Farbe braucht genau 2 Endpunkte]")))

    # ---- Speichern ----
    def save(self):
        n = self.c_var.get()
        w, h = self.w_var.get(), self.h_var.get()
        for c in range(n):
            if len(self.endpoints[c]) != 2:
                messagebox.showerror(
                    "Ungueltig",
                    f"Farbe {PALETTE[c][0]} hat {len(self.endpoints[c])} "
                    f"Endpunkte (genau 2 noetig).")
                return
        used_colors = PALETTE[:n]
        endpoints = {c: list(self.endpoints[c]) for c in range(n)}

        dup = find_duplicate(w, h, endpoints)
        if dup is not None:
            if not messagebox.askyesno(
                    "Duplikat",
                    f"Eine identische Instanz existiert bereits:\n{dup}\n"
                    "Trotzdem als neue Version speichern?"):
                return

        source = {"kind": self.kind_var.get(),
                  "pack": self.pack_var.get(), "level": self.level_var.get()}
        solvable = check_solvable(w, h, used_colors, endpoints)
        if solvable is False:
            hint = ("Spiel-Level sind immer loesbar - wahrscheinlich ein "
                    "Eingabefehler.\n" if source["kind"] == "game" else "")
            if not messagebox.askyesno(
                    "Nicht loesbar",
                    "Der SAT-Solver findet KEINE Loesung fuer diese Instanz.\n"
                    + hint + "Trotzdem speichern?"):
                return

        size = f"{w}x{h}"
        cat = (self.cat_var.get().strip() or "normal")
        folder = DATA / size / cat
        folder.mkdir(parents=True, exist_ok=True)
        # Version automatisch: naechste freie vN im Ziel-Ordner (nie ueberschreiben).
        ver = next_version(folder) + ".py"
        path = folder / ver

        src = render_instance_source(w, h, used_colors, endpoints, source)
        path.write_text(src, encoding="utf-8")
        rel = path.relative_to(ROOT)
        sv = ("loesbar" if solvable else
              "UNGEPRUEFT (Solver fehlt)" if solvable is None else "NICHT loesbar")
        note = ("\n\nSelbst erstellt: auf die Ausschlussliste in "
                "experiments/final_experiment/README.md (Section 4.1) setzen."
                if source["kind"] == "self" else "")
        messagebox.showinfo("Gespeichert",
                            f"Instanz gespeichert:\n{rel}\nSAT-Status: {sv}" + note)


def launch():
    root = tk.Tk()
    EditorApp(root)
    root.mainloop()


if __name__ == "__main__":
    launch()
