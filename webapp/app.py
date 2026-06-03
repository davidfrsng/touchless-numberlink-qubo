"""Flask-Webapp für Flow-Free-QUBO-Analysen.

Bietet eine UI für alle 7 Analyse-Experimente und einen Instanz-Editor.

Aufruf:
  python app.py
  → http://127.0.0.1:5000

Daten:
  webapp/data/instances/ — User-Instanzen (.py-Module wie data/...)
  webapp/data/runs/      — Outputs pro Lauf (Bilder, Logs)
"""
import os
import sys
import json
import time
import shutil
import subprocess
import re
from pathlib import Path
from flask import (Flask, render_template, request, jsonify,
                   send_from_directory, abort)

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parent
EXPERIMENTS = PROJECT / "experiments"
INSTANCES_DIR = PROJECT / "data"
DATA_DIR = ROOT / "data"
USER_INSTANCES = DATA_DIR / "instances"
RUNS_DIR = DATA_DIR / "runs"
USER_INSTANCES.mkdir(parents=True, exist_ok=True)
RUNS_DIR.mkdir(parents=True, exist_ok=True)

app = Flask(__name__)


# === Analyse-Definitionen ===
# script: relativer Pfad ab experiments/
# args: [(name, type, default, label)]   type: text|int|float|instance|file
ANALYSES = {
    "proof_no_multi_below_4x4": {
        "title": "Beweis: keine Mehrfach-Lösungen unter 4×4",
        "script": "analyses/proof_no_multi_below_4x4/proof_no_multi_below_4x4.py",
        "args": [],
        "description": "Erschöpfende Enumeration aller Instanzen mit "
                       "max(W,H) ≤ 4 (außer 4×4) und 1 ≤ C ≤ ⌊W·H/2⌋. "
                       "Zeigt, dass keine davon mehr als eine Lösung "
                       "besitzt. Lange Laufzeit.",
    },
    "landscape_analysis": {
        "title": "Energielandschafts-Analyse (QA vs. SA)",
        "script": "analyses/landscape_analysis/landscape_analysis.py",
        "args": [
            ("instance", "instance", "data/4x4/normal/v1", "Instanz"),
            ("num_minima", "int", 25, "Anzahl Minima"),
            ("num_orderings", "int", 15, "Pfad-Orderings"),
        ],
        "description": "Heuristik für QA-Tunneling-Vorteil (schmale-hohe "
                       "Barrieren) vs. SA-Eignung (breite-flache).",
    },
    "qubo_builder": {
        "title": "QUBO-Builder mit Visualisierung",
        "script": "analyses/qubo_builder/qubo_builder.py",
        "args": [
            ("instance", "instance", "data/4x4/normal/v1", "Instanz"),
            ("A", "float", 50.0, "A (Coverage-Penalty)"),
            ("B", "float", 20.0, "B (Grad-Penalty)"),
            ("M", "float", 300.0, "M (Rosenberg-Penalty)"),
        ],
        "description": "Q-Matrix-Heatmap + Coupling-Graph für eine Instanz.",
    },
    "solution_verifier": {
        "title": "Solution-Verifier (Regelprüfung)",
        "script": "analyses/solution_verifier/solution_verifier.py",
        "args": [
            ("instance", "instance", "data/4x4/normal/v1", "Instanz"),
            ("solution", "file", "", "Lösungs-JSON-Pfad"),
        ],
        "description": "Prüft eine konkrete Lösung gegen die Spielregeln "
                       "(Coverage, Endpunkte, Grad, Konnektivität).",
    },
    "instance_classifier": {
        "title": "Instance-Classifier (Lösbarkeit)",
        "script": "analyses/instance_classifier/instance_classifier.py",
        "args": [
            ("instance", "instance", "data/4x4/normal/v1", "Instanz"),
        ],
        "description": "Brute-Force-Klassifikation: 0 / 1 / N Lösungen. "
                       "Skaliert exponentiell — Vorsicht bei großen Gittern.",
    },
    "sa_solver": {
        "title": "SA-Solver (Simulated Annealing)",
        "script": "analyses/sa_solver/sa_solver_experiment.py",
        "args": [
            ("instance", "instance", "data/4x4/normal/v1", "Instanz"),
            ("num_reads", "int", 5000, "Reads"),
            ("num_sweeps", "int", 5000, "Sweeps"),
        ],
        "description": "Pures Simulated Annealing über src/sa/sa_solver_easy "
                       "mit automatischer Verifikation.",
    },
    "sat_solver": {
        "title": "SAT-Solver (Glucose3 + CEGAR)",
        "script": "analyses/sat_solver/sat_solver_experiment.py",
        "args": [
            ("instance", "instance", "data/4x4/normal/v1", "Instanz"),
        ],
        "description": "Klassische SAT-Baseline mit CEGAR-Zyklus-Elimination.",
    },
    "qa_solver": {
        "title": "QA-Solver (D-Wave, in Vorbereitung)",
        "script": "analyses/qa_solver/qa_solver_experiment.py",
        "args": [
            ("instance", "instance", "data/4x4/normal/v1", "Instanz"),
        ],
        "description": "D-Wave-QPU-Lauf — Stub bis API-Token konfiguriert.",
    },
}


# === Instanz-Discovery ===
def list_instances():
    """Sammelt alle .py-Instanzen aus data/ und webapp/data/instances/."""
    out = {"builtin": [], "user": []}

    for p in sorted(INSTANCES_DIR.rglob("*.py")):
        if "__pycache__" in p.parts or "alle_instanzen" in p.parts:
            continue
        rel = p.relative_to(PROJECT).as_posix().replace(".py", "")
        out["builtin"].append(rel)

    for p in sorted(USER_INSTANCES.rglob("*.py")):
        if "__pycache__" in p.parts:
            continue
        rel = p.relative_to(USER_INSTANCES).as_posix().replace(".py", "")
        out["user"].append(rel)

    return out


def resolve_instance_path(label):
    """Übersetzt 'data/4x4/normal/v1' oder 'user:foo' in absoluten Pfad."""
    if label.startswith("user:"):
        return (USER_INSTANCES / (label[5:] + ".py")).resolve()
    return (PROJECT / (label + ".py")).resolve()


# === Routes ===
@app.route("/")
def index():
    return render_template("index.html", analyses=ANALYSES)


@app.route("/api/instances")
def api_instances():
    return jsonify(list_instances())


@app.route("/api/run/<name>", methods=["POST"])
def api_run(name):
    if name not in ANALYSES:
        abort(404)
    spec = ANALYSES[name]
    payload = request.get_json(force=True) or {}

    args_cli = []
    for arg in spec["args"]:
        arg_name, arg_type, default = arg[0], arg[1], arg[2]
        val = payload.get(arg_name, default)
        if val == "" or val is None:
            continue
        if arg_type == "instance":
            args_cli.append(str(resolve_instance_path(val)))
        else:
            args_cli.append(str(val))

    script_path = (EXPERIMENTS / spec["script"]).resolve()
    if not script_path.exists():
        return jsonify({"ok": False, "error": f"Skript nicht gefunden: {script_path}"}), 500

    run_id = f"{name}_{int(time.time()*1000)}"
    run_dir = RUNS_DIR / run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    env = os.environ.copy()
    env["MPLBACKEND"] = "Agg"
    env["PYTHONIOENCODING"] = "utf-8"

    cmd = [sys.executable, str(script_path)] + args_cli
    t0 = time.time()
    try:
        proc = subprocess.run(
            cmd, cwd=str(script_path.parent), env=env,
            capture_output=True, text=True, timeout=600,
            encoding="utf-8", errors="replace",
        )
        stdout = proc.stdout
        stderr = proc.stderr
        returncode = proc.returncode
    except subprocess.TimeoutExpired as e:
        stdout = (e.stdout or "")
        stderr = (e.stderr or "") + "\n[TIMEOUT nach 600s]"
        returncode = -1
    elapsed = time.time() - t0

    # Bild aus Output extrahieren (Skripte schreiben "Gespeichert: <path>")
    images = []
    for m in re.finditer(r"Gespeichert(?:\s+als)?:\s*(.+)", stdout):
        path = Path(m.group(1).strip())
        if path.exists():
            dst = run_dir / path.name
            shutil.copy(path, dst)
            images.append(f"/runs/{run_id}/{path.name}")

    log_path = run_dir / "log.txt"
    log_path.write_text(
        f"$ {' '.join(cmd)}\n\n--- STDOUT ---\n{stdout}\n"
        f"--- STDERR ---\n{stderr}\n",
        encoding="utf-8",
    )

    return jsonify({
        "ok": returncode == 0,
        "returncode": returncode,
        "elapsed": elapsed,
        "stdout": stdout,
        "stderr": stderr,
        "images": images,
        "run_id": run_id,
    })


@app.route("/runs/<run_id>/<filename>")
def serve_run_file(run_id, filename):
    return send_from_directory(RUNS_DIR / run_id, filename)


@app.route("/api/instances/save", methods=["POST"])
def api_save_instance():
    """Speichert eine User-Instanz als .py-Modul.
    Payload: {name, width, height, num_colors, endpoints: [[[x,y],[x,y]], ...]}
    """
    data = request.get_json(force=True)
    name = re.sub(r"[^a-zA-Z0-9_-]", "_", data["name"])
    if not name:
        return jsonify({"ok": False, "error": "Ungültiger Name"}), 400

    W = int(data["width"])
    H = int(data["height"])
    C = int(data["num_colors"])
    endpoints = data["endpoints"]

    if len(endpoints) != C:
        return jsonify({"ok": False,
                        "error": f"{C} Farben erwartet, "
                                 f"{len(endpoints)} Endpunkt-Paare"}), 400
    for i, pair in enumerate(endpoints):
        if len(pair) != 2:
            return jsonify({"ok": False,
                            "error": f"Farbe {i+1}: 2 Endpunkte nötig"}), 400

    palette = [
        "#F54242", "#4287F5", "#42F54E", "#F5C842", "#A142F5",
        "#42F5E8", "#F542C8", "#F58A42", "#42F58A", "#F5F542",
    ]

    py = []
    py.append(f"# User-Instanz '{name}' — generiert via Webapp")
    py.append(f"WIDTH      = {W}")
    py.append(f"HEIGHT     = {H}")
    py.append(f"NUM_COLORS = {C}")
    py.append("")
    py.append("COLOR_NAMES = {")
    for c in range(C):
        py.append(f"    {c}: \"{c+1}\",")
    py.append("}")
    py.append("")
    py.append("COLOR_HEX = {")
    for c in range(C):
        py.append(f"    {c}: \"{palette[c % len(palette)]}\",")
    py.append("}")
    py.append("")
    py.append("ENDPOINTS = {")
    for c, pair in enumerate(endpoints):
        a, b = pair
        py.append(f"    {c}: [({int(a[0])}, {int(a[1])}), "
                  f"({int(b[0])}, {int(b[1])})],")
    py.append("}")
    py.append("")
    py.append("""

def cell_index(x, y):
    return y * WIDTH + x


def variable_index(x, y, c):
    return cell_index(x, y) * NUM_COLORS + c


def neighbors(x, y):
    result = []
    for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
        nx, ny = x + dx, y + dy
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
""".strip())

    out_path = USER_INSTANCES / f"{name}.py"
    out_path.write_text("\n".join(py) + "\n", encoding="utf-8")

    return jsonify({"ok": True, "label": f"user:{name}",
                    "path": str(out_path)})


@app.route("/api/instances/<path:label>")
def api_instance_detail(label):
    """Liefert Metadaten einer Instanz (zum Anzeigen im Editor)."""
    try:
        path = resolve_instance_path(label)
        if not path.exists():
            abort(404)
        import importlib.util
        spec = importlib.util.spec_from_file_location("inst", str(path))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return jsonify({
            "ok": True,
            "width": mod.WIDTH,
            "height": mod.HEIGHT,
            "num_colors": mod.NUM_COLORS,
            "endpoints": [
                [list(p) for p in mod.ENDPOINTS[c]]
                for c in range(mod.NUM_COLORS)
            ],
            "color_hex": [mod.COLOR_HEX[c] for c in range(mod.NUM_COLORS)],
        })
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500


if __name__ == "__main__":
    app.run(debug=True, port=5000)
