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
