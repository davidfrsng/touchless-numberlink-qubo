"""Listet die EMBEDDBAREN Instanzen aus dem neuesten instance_audit_<enc>-Lauf,
sortiert nach eingebetteten physischen Qubits (Default) oder max_chain.

Reine Anzeige aus der audit.json - 0 QPU, kein Solver, kein Token. Embeddbar =
max_chain ist gesetzt (nicht-embeddbare Instanzen haben max_chain=None und
werden weggelassen). Die Werte stammen aus dem OFFLINE-Embedding des Audits
(Zephyr m=6, best-of-Seeds); beim echten QA-Lauf wird pro Instanz neu
eingebettet, die Zahlen koennen daher leicht abweichen.

Importierbar:
  list_embeddable(encoding="edge", run=None, sort="qubits", desc=False)
    -> sortierte Liste der Audit-Zeilen (dicts)

Standalone:
  python src/list_embeddings.py [--encoding=edge|cell] [--sort=qubits|chain]
                                [--desc] [--run=<audit_dir oder audit.json>]
"""
import sys
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _latest_audit_json(encoding):
    """Neueste audit.json aus results/instance_audit_<enc>/<ts>/."""
    base = ROOT / "results" / f"instance_audit_{encoding}"
    runs = sorted(base.glob("*/audit.json"))
    if not runs:
        raise FileNotFoundError(
            f"Kein Audit gefunden in {base}. Zuerst "
            f"experiments/analyses/instance_audit_{encoding}/run.py fahren.")
    return runs[-1]


def list_embeddable(encoding="edge", run=None, sort="qubits", desc=False):
    """Embeddbare Instanzen (max_chain gesetzt) aus dem Audit, sortiert."""
    if run is None:
        path = _latest_audit_json(encoding)
    else:
        run = Path(run)
        path = run if run.is_file() else run / "audit.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    rows = [r for r in data["instances"] if r.get("max_chain") is not None]
    if sort == "chain":
        key = lambda r: (r["max_chain"], r["phys_qubits"])
    else:
        key = lambda r: (r["phys_qubits"], r["max_chain"])
    rows.sort(key=key, reverse=desc)
    return rows, path


def qa_success_map(encoding):
    """Bester bisher gemessener QA-Erfolg je Instanz (Anteil gueltiger Runs),
    zusammengetragen aus den Experiment-Laeufen fuer DIESES Encoding:
    results/sa_vs_qa/* (encoding aus metadata) und results/cell_vs_edge_qa/*
    (beide Encodings je Instanz). Rueckgabe {instanz: max_success_rate}.
    Instanzen ohne Eintrag wurden mit QA noch nie gefahren."""
    best = {}

    def _add(name, sr):
        if isinstance(sr, (int, float)):
            best[name] = max(best.get(name, 0.0), sr)

    for f in (ROOT / "results" / "sa_vs_qa").glob("*/summary.json"):
        d = json.loads(f.read_text(encoding="utf-8"))
        if d.get("metadata", {}).get("encoding") != encoding:
            continue
        for name, r in d.get("results", {}).items():
            _add(name, r.get("qa", {}).get("aggregate", {}).get("success_rate"))

    for f in (ROOT / "results" / "cell_vs_edge_qa").glob("*/summary.json"):
        d = json.loads(f.read_text(encoding="utf-8"))
        for name, r in d.get("results", {}).items():
            _add(name, r.get(encoding, {}).get("aggregate", {}).get("success_rate"))

    return best


def _fmt_solved(name, smap):
    if name not in smap:
        return "-"          # nie mit QA gefahren
    return f"{smap[name] * 100:.0f}%"


def print_audit_edge(rows, path, encoding):
    smap = qa_success_map(encoding)
    print(f"Embeddbare {encoding}-Instanzen aus {path.parent.name}: {len(rows)}")
    hdr = (f"{'#':>3}  {'Instanz':11} {'Groesse':7} {'Farben':>6} "
           f"{'bqm_vars':>8} {'qubits':>6} {'max_chain':>9} {'mean_chain':>10} "
           f"{'QA geloest':>10}")
    print(hdr)
    print("-" * len(hdr))
    for i, r in enumerate(rows, 1):
        print(f"{i:>3}  {r['instance']:11} {r['size']:7} {r['num_colors']:>6} "
              f"{r['bqm_vars']:>8} {r['phys_qubits']:>6} {r['max_chain']:>9} "
              f"{r['mean_chain']:>10.2f} {_fmt_solved(r['instance'], smap):>10}")
    if rows:
        qs = [r["phys_qubits"] for r in rows]
        cs = [r["max_chain"] for r in rows]
        run = [r for r in rows if r["instance"] in smap]
        solved = [r for r in run if smap[r["instance"]] > 0]
        print("-" * len(hdr))
        print(f"qubits {min(qs)}..{max(qs)}   max_chain {min(cs)}..{max(cs)}")
        print(f"QA gefahren: {len(run)}/{len(rows)}   davon geloest (>0%): "
              f"{len(solved)}   ('-' = nie mit QA gefahren)")


def main(argv):
    encoding = "edge"
    sort = "qubits"
    desc = False
    run = None
    for a in argv:
        if a.startswith("--encoding="):
            encoding = a.split("=", 1)[1]
        elif a.startswith("--sort="):
            sort = a.split("=", 1)[1]
        elif a == "--desc":
            desc = True
        elif a.startswith("--run="):
            run = a.split("=", 1)[1]
        else:
            print(f"Unbekanntes Argument: {a}")
            print(__doc__)
            return 2
    rows, path = list_embeddable(encoding, run, sort, desc)
    print_audit_edge(rows, path, encoding)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
