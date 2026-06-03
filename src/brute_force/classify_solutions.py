"""Klassifiziert Instanzen nach Anzahl Lösungen.

Aufruf: python classify_solutions.py {W}x{H}_{C}colors

Liest    alle_instanzen/{config}/solutions.json
Schreibt alle_instanzen/{config}/classification.json

Druckt: keine Lösung, eindeutig, mehrere Lösungen — mit Verteilung der
Lösungsanzahlen für die Mehrfach-Lösungs-Klasse.
"""
import sys
import json
from collections import Counter
from pathlib import Path


def main():
    if len(sys.argv) != 2:
        print("Aufruf: python classify_solutions.py {W}x{H}_{C}colors")
        sys.exit(1)

    config = sys.argv[1]
    base_dir = (Path(__file__).resolve().parent.parent.parent
                / "data" / "alle_instanzen" / config)
    if not base_dir.exists():
        print(f"Ordner {base_dir} existiert nicht.")
        sys.exit(1)

    sol_path = base_dir / "solutions.json"
    if not sol_path.exists():
        print(f"{sol_path} fehlt — bitte zuerst bruteforce_solve.py.")
        sys.exit(1)

    with open(sol_path) as f:
        data = json.load(f)

    no_sol_ids = []
    unique_ids = []
    multiple = []  # [{id, count}]

    for sol in data["solutions"]:
        cnt = sol["count"]
        if cnt == 0:
            no_sol_ids.append(sol["id"])
        elif cnt == 1:
            unique_ids.append(sol["id"])
        else:
            multiple.append({"id": sol["id"], "count": cnt})

    total = len(data["solutions"])
    print(f"Klassifikation für {config} ({total} Instanzen):")
    print(f"  Keine Lösung:     {len(no_sol_ids):>7}  "
          f"({100 * len(no_sol_ids) / total:.1f}%)")
    print(f"  Eindeutig:        {len(unique_ids):>7}  "
          f"({100 * len(unique_ids) / total:.1f}%)")
    print(f"  Mehrere Lösungen: {len(multiple):>7}  "
          f"({100 * len(multiple) / total:.1f}%)")

    if multiple:
        dist = Counter(m["count"] for m in multiple)
        print("\nVerteilung Anzahl Lösungen (>1):")
        for k in sorted(dist):
            print(f"  {k:>3} Lösungen: {dist[k]} Instanzen")

    out = {
        "config": config,
        "width": data["width"],
        "height": data["height"],
        "num_colors": data["num_colors"],
        "total": total,
        "no_solution_ids": no_sol_ids,
        "unique_ids": unique_ids,
        "multiple_ids": multiple,
    }
    out_path = base_dir / "classification.json"
    with open(out_path, "w") as f:
        json.dump(out, f, indent=2)
    print(f"\nGespeichert: {out_path}")


if __name__ == "__main__":
    main()
