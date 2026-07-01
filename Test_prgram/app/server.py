"""Flask server for the Flow-Free QUBO demo.

Serves a single-page UI and streams the solve workflow via Server-Sent Events.
All heavy lifting is delegated to the existing flowfree-qubo `src/` modules
through bridge.py.
"""
import json
import time
from pathlib import Path

from flask import Flask, Response, request, jsonify, send_from_directory

import bridge
import instances
import cache

HERE = Path(__file__).resolve().parent
APPROOT = HERE.parent

app = Flask(__name__, static_folder=str(APPROOT / "static"),
            template_folder=str(APPROOT / "templates"))

_ANIM = None


def _overrides_from(args):
    """Read user setting overrides; missing = use tuned default."""
    keys = {"num_runs": int, "sa_reads": int, "sa_sweeps": int,
            "qa_reads": int, "cs": float, "A": float, "B": float, "M": float,
            "anneal_us": int}
    out = {}
    for k, cast in keys.items():
        v = args.get(k)
        if v not in (None, "", "default"):
            try:
                out[k] = cast(v)
            except ValueError:
                pass
    return out


@app.route("/")
def index():
    return send_from_directory(str(APPROOT / "templates"), "index.html")


@app.route("/api/state")
def state():
    return jsonify({
        "has_token": bridge.has_token(),
        "examples": instances.list_examples(),
        "user_instances": instances.list_user_instances(),
        "defaults": bridge.TUNED,
        "cache": {f"{e['id']}|{enc}": cache.has_cache(e["id"], enc)
                  for e in instances.EXAMPLES
                  for enc in ("edge", "cell")},
    })


@app.route("/api/set_token", methods=["POST"])
def set_token():
    """Accept a user-entered D-Wave token (kept in RAM for this session only)."""
    try:
        tok = (request.get_json(force=True) or {}).get("token", "")
        ok = bridge.set_session_token(tok)
        return jsonify({"ok": ok, "has_token": bridge.has_token()})
    except Exception as e:
        return jsonify({"ok": False, "has_token": bridge.has_token(),
                        "error": str(e)})


@app.route("/api/create", methods=["POST"])
def create():
    try:
        return jsonify(instances.create_instance(request.get_json(force=True)))
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)})


@app.route("/api/animation")
def animation():
    global _ANIM
    if _ANIM is None:
        from sat_solver import solve_sat
        inst = bridge.load_instance(str(instances._abs("data/4x4/normal/v1.py")))
        out = solve_sat(inst)
        sol = out[0] if isinstance(out, tuple) else out
        cells = [{"x": x, "y": y, "color": int(c)} for (x, y), c in sol.items()]
        _ANIM = instances.order_paths("data/4x4/normal/v1.py", cells)
    return jsonify(_ANIM)


def _sse(gen):
    for e in gen:
        yield f"data: {json.dumps(e)}\n\n"


def _replay(events):
    for e in events:
        st = e.get("stage")
        time.sleep(0.5 if st in ("preprocessing", "qubo", "embedding")
                   else 0.25 if st == "run" else 0.05)
        yield e


@app.route("/api/solve_stream")
def solve_stream():
    path = request.args.get("path")
    solver = request.args.get("solver", "sa")
    encoding = request.args.get("encoding", "edge")
    use_filter = request.args.get("filter", "true") == "true"
    instance_id = request.args.get("instance_id", "")
    cycle_mode = request.args.get("cycles", "penalty")
    _seed = request.args.get("seed")
    try:
        seed = int(_seed) if _seed not in (None, "", "default") else None
    except ValueError:
        seed = None
    overrides = _overrides_from(request.args)

    # QA without a token -> only the cached example runs (default settings).
    # The cache only holds the default penalty (CEGAR) runs, so it is not used
    # for the cycles=none mode.
    if solver == "qa" and not bridge.has_token():
        cached = (cache.load_cache(instance_id, encoding)
                  if (not overrides and use_filter and cycle_mode == "penalty")
                  else None)
        if cached:
            events = cached + [{"stage": "cached_note"}]
            return Response(_sse(_replay(events)),
                            mimetype="text/event-stream")
        return Response(_sse(iter([
            {"stage": "error",
             "reason": "Live QA needs a D-Wave token. Cached QA is only "
                       "available for the example instances at default "
                       "settings."}])), mimetype="text/event-stream")

    gen = bridge.solve_events(instances._abs(path), solver, encoding,
                              use_filter, overrides, cycle_mode, seed)
    return Response(_sse(gen), mimetype="text/event-stream")


if __name__ == "__main__":
    app.run(debug=False, threaded=True, port=5000)
