"""Geteilte Experiment-Runner-Helfer fuer qa_solver/run.py und
sa_solver/run.py: CLI-Parsing, Typ-Coercion von --KEY=VALUE-Overrides,
Lib-Versions-Abfrage und Instanz-Kurzform-Aufloesung.

Die Profil-/Versions-Konfiguration (PROFILES, DEFAULT_INSTANCE_VERSION)
bleibt bewusst experiment-lokal; resolve_instance_arg bekommt die jeweilige
Versions-Map als Argument, damit beide Experimente ihre eigene behalten.
"""
import glob
import json
from importlib.metadata import version, PackageNotFoundError
from pathlib import Path


def lib_version(pkg):
    try:
        return version(pkg)
    except PackageNotFoundError:
        return None


def coerce(orig, value):
    if isinstance(orig, bool):
        return value.lower() in ("true", "1", "yes")
    if isinstance(orig, int) and not isinstance(orig, bool):
        return int(value)
    if isinstance(orig, float):
        return float(value)
    return value


def parse_cli(argv):
    """Parsen: --no-filter (bool), --KEY=VALUE (overrides), Rest positional."""
    use_filter = True
    overrides = {}
    positional = []
    for a in argv:
        if a == "--no-filter":
            use_filter = False
        elif a.startswith("--") and "=" in a:
            k, v = a[2:].split("=", 1)
            overrides[k] = v
        else:
            positional.append(a)
    return use_filter, overrides, positional


def latest_best_penalty(root, encoding):
    """Beste Penalty (A,B,M) aus dem NEUESTEN penalty_tuning_<encoding>-Lauf in
    results/. Gibt (penalty_dict, source_path) oder (None, None). Das
    Penalty-Tuning (penalty_tuning_cell|edge) schreibt seine best_penalty.json
    timestamped nach results/ - hier wird automatisch die juengste gelesen."""
    pattern = str(Path(root) / "results" / f"penalty_tuning_{encoding}" /
                  "*" / "best_penalty.json")
    for sp in sorted(glob.glob(pattern), reverse=True):
        try:
            data = json.loads(Path(sp).read_text(encoding="utf-8"))
        except Exception:
            continue
        best = data.get("best_penalty", data)
        if "A" in best and "B" in best:
            return best, sp
    return None, None


def resolve_instance_arg(arg, version_map, root):
    """Wenn arg eine Kurzform 'WxH' ist, expandiere zu
    data/WxH/normal/<version_map[WxH]>.py. Sonst unveraendert."""
    if arg in version_map:
        v = version_map[arg]
        return str(Path(root) / "data" / arg / "normal" / f"{v}.py")
    return arg


# Benchmark-Satz: die kleinen, QA-loesbaren Groessen - ALLE 4x4, 5x5 und 5x6
# (Kategorie normal). Groessere Gitter sind fuer pure forward QA groesstenteils
# embedding-tot (max_chain >> 6 -> 0% Erfolg), liefern also kaum Signal und
# kosten am meisten Wall-Zeit. Die hohe Obergrenze (99) heisst effektiv "ALLE
# vorhandenen dieser Groesse". Zusaetzlich werden im cell_vs_edge_qa-Experiment
# die 5 leichtesten 6x6 (kleinste max_chain) explizit angehaengt (s. run.py).
# Gemeinsam fuer cell_vs_edge UND hybrid_reverse_solver (identische Puzzles).
CURATED_SIZE_QUOTA = {
    "4x4": 99, "5x5": 99, "5x6": 99,
}


def curated_benchmark_instances(root, quota=None, hardness_json=None):
    """[(name, path)] des kuratierten Benchmark-Satzes (Kategorie normal,
    SAT-loesbar), nach SAT-Haerte aufsteigend sortiert. Pro Groesse werden
    quota[size] Instanzen GLEICHMAESSIG ueber die SAT-Haerte verteilt gewaehlt
    (leicht..hart), nicht nur die leichtesten. Encoding-unabhaengige Auswahl
    (die ORDNUNG je Experiment kommt aus dessen eigener Haerte-Achse).
    Gibt [] zurueck, falls das Haerte-Ranking fehlt."""
    quota = quota or CURATED_SIZE_QUOTA
    hp = Path(hardness_json) if hardness_json else (
        Path(root) / "results" / "cell_vs_edge_qa" / "instance_hardness.json")
    if not hp.exists():
        return []
    d = json.loads(hp.read_text(encoding="utf-8"))
    by_size = {}
    for e in d.get("instances", []):
        if e.get("category") != "normal" or not e.get("sat_solvable"):
            continue
        by_size.setdefault(f"{e['grid_width']}x{e['grid_height']}", []).append(e)

    chosen = []
    for size, k in quota.items():
        grp = sorted(by_size.get(size, []),
                     key=lambda e: e.get("hardness_rank", 1e9))
        if not grp:
            continue
        k = min(k, len(grp))
        if k >= len(grp):
            sel = grp
        elif k == 1:
            sel = [grp[0]]
        else:
            # gleichmaessig verteilte Indizes inkl. erstem + letztem (leicht..hart)
            idx = sorted({round(i * (len(grp) - 1) / (k - 1)) for i in range(k)})
            # Auffuellen, falls Rundung Indizes kollidieren liess
            j = 0
            while len(idx) < k and j < len(grp):
                if j not in idx:
                    idx.append(j)
                j += 1
            sel = [grp[i] for i in sorted(idx)[:k]]
        chosen.extend(sel)
    # Tie-Break: viele Instanzen teilen sich dieselbe (ganzzahlige, fuer SAT
    # triviale -> conflicts=0) SAT-Effort. Damit die Reihenfolge nicht willkuerlich
    # ist, sekundaer nach der gefilterten Variablenzahl (encoding-unabhaengig,
    # deutlich feiner: 41/48 distinkt) sortieren, dann Name.
    chosen.sort(key=lambda e: (e.get("hardness_rank", 1e9),
                               e.get("n_variables_after_filter") or 0,
                               e["name"]))
    return [(e["name"], e["path"]) for e in chosen]
