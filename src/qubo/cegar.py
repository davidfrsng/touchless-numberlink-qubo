"""CEGAR-Zyklus-Werkzeuge (encoding-bewusst), geteilt von qa_solver und
sa_solver. Aus den Sample-Loops gemeldete Zyklus-Zellen werden in
zusammenhaengende Komponenten zerlegt; pro Komponente werden die
Variablen-IDs bestimmt, deren gleichzeitiges 1-Sein den Zyklus darstellt
(Input fuer add_cycle_penalty / No-Good).
"""


def cycle_components(inst, cycles):
    """Zerlegt die von find_cycles gemeldeten Zyklus-Zellen [(x,y,c), ...]
    in zusammenhaengende Komponenten gleicher Farbe (Gitter-Nachbarschaft).
    Jede Komponente ist ein eigener Zyklus/Disconnect und bekommt ein
    eigenes No-Good."""
    remaining = set(cycles)
    components = []
    while remaining:
        x0, y0, c = remaining.pop()
        comp = [(x0, y0, c)]
        stack = [(x0, y0)]
        while stack:
            cx, cy = stack.pop()
            for (nx, ny) in inst.neighbors(cx, cy):
                if (nx, ny, c) in remaining:
                    remaining.discard((nx, ny, c))
                    comp.append((nx, ny, c))
                    stack.append((nx, ny))
        components.append(comp)
    return components


def cycle_no_good_vars(inst, encoding, comp, sample, var_of):
    """Variablen-IDs, deren gleichzeitiges 1-Sein genau diesen Zyklus
    darstellt - per No-Good (add_cycle_penalty) zu verbieten.
      cell: die (Zelle,Farbe)-Variablen der Zyklus-Zellen.
      edge: die im Sample aktiven (Kante,Farbe)-Variablen entlang des
            Zyklus (jede Gitterkante zwischen zwei Zyklus-Zellen einmal)."""
    if encoding == "cell":
        return [inst.variable_index(x, y, c) for (x, y, c) in comp]
    WIDTH = inst.WIDTH
    c = comp[0][2]
    comp_cells = {(x, y) for (x, y, _c) in comp}
    vids = []
    for (x, y, _c) in comp:
        a_idx = y * WIDTH + x
        for (nx, ny) in inst.neighbors(x, y):
            if (nx, ny) not in comp_cells:
                continue
            b_idx = ny * WIDTH + nx
            if b_idx <= a_idx:
                continue  # jede Kante nur einmal
            vid = var_of.get((a_idx, b_idx, c))
            if vid is not None and sample.get(vid, 0) == 1:
                vids.append(vid)
    return vids
