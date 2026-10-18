"""Datei-I/O fuer das finale Experiment (Abschnitt 15 der Spezifikation).

- JSONL: append-only, eine vollstaendige Zeile pro Record, flush + fsync.
  Grundlage fuer --resume.
- Alle anderen Dateien atomar (temp-Datei schreiben, dann umbenennen).
- progress.json: Heartbeat fuer das Dashboard (atomar).
- log.txt: vollstaendiges Log (stdout + Datei).
"""
import gzip
import hashlib
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path


class BugAbort(Exception):
    """Mathematisch unmoeglicher Zustand -> Code-Fehler. Stoppt alles und
    schreibt einen vollstaendigen Dump (Abschnitt 16)."""

    def __init__(self, message, dump=None):
        super().__init__(message)
        self.dump = dump or {}


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def json_default(o):
    try:
        import numpy as np
        if isinstance(o, np.integer):
            return int(o)
        if isinstance(o, np.floating):
            return float(o)
        if isinstance(o, np.bool_):
            return bool(o)
        if isinstance(o, np.ndarray):
            return o.tolist()
    except ImportError:
        pass
    if isinstance(o, (set, frozenset, tuple)):
        return list(o)
    if isinstance(o, Path):
        return str(o)
    raise TypeError(f"nicht serialisierbar: {type(o).__name__}")


def dumps(obj, indent=None):
    return json.dumps(obj, default=json_default, indent=indent)


def atomic_write_text(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".tmp{os.getpid()}")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    _replace(tmp, path)


def _replace(tmp, path, attempts=20):
    """os.replace mit Wiederholung: unter Windows kann ein anderer Prozess
    (Virenscanner, Indexer, Leser) die Zieldatei kurz sperren."""
    for k in range(attempts):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if k == attempts - 1:
                raise
            time.sleep(0.05 * (k + 1))


def atomic_write_json(path, obj):
    atomic_write_text(path, dumps(obj, indent=2))


def read_json(path, default=None):
    path = Path(path)
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def append_jsonl(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    line = dumps(obj)
    with open(path, "a", encoding="utf-8") as f:
        f.write(line + "\n")
        f.flush()
        os.fsync(f.fileno())


def read_jsonl(path):
    """Alle vollstaendigen Zeilen; eine abgeschnittene letzte Zeile (Absturz
    waehrend des Schreibens) wird uebersprungen."""
    path = Path(path)
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return out


def write_gz_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".tmp{os.getpid()}")
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        f.write(dumps(obj))
    _replace(tmp, path)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class Log:
    """print + Anhaengen an log.txt (mit Zeitstempel)."""

    def __init__(self, run_dir):
        self.path = Path(run_dir) / "log.txt"
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def __call__(self, msg=""):
        print(msg, flush=True)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}\n")


class Progress:
    """Zustand fuer progress.json (Dashboard). Wird nach jedem Run, jeder
    Phase und jedem Fehler atomar geschrieben."""

    MAX_EVENTS = 40

    def __init__(self, run_dir, mode):
        self.path = Path(run_dir) / "progress.json"
        old = read_json(self.path, {}) or {}
        self.state = {
            "run_dir": str(run_dir), "mode": mode, "status": "running",
            "started": old.get("started", now_iso()), "updated": now_iso(),
            "phase": None, "phase_started": None, "phases_done": old.get("phases_done", []),
            "current": {}, "counts": {}, "arms": old.get("arms", {}),
            "qpu": old.get("qpu", {}), "last": old.get("last", {}),
            "warnings": old.get("warnings", []), "errors": old.get("errors", []),
            "bug": None, "eta_s": None,
        }
        self._t_phase = time.time()
        self.write()

    def write(self):
        """Heartbeat schreiben. Ein Fehler hier (z.B. gesperrte Datei) darf
        niemals einen Run abbrechen -> nur melden."""
        self.state["updated"] = now_iso()
        try:
            atomic_write_json(self.path, self.state)
        except OSError as e:
            print(f"      [!] progress.json nicht geschrieben ({e}); Lauf geht weiter",
                  flush=True)

    def phase(self, name):
        self.state["phase"] = name
        self.state["phase_started"] = now_iso()
        self.state["current"] = {}
        self.state["counts"] = {}
        self.state["eta_s"] = None
        self._t_phase = time.time()
        self.write()

    def phase_done(self, name):
        if name not in self.state["phases_done"]:
            self.state["phases_done"].append(name)
        self.write()

    def counts(self, done, total):
        self.state["counts"] = {"done": done, "total": total}
        el = time.time() - self._t_phase
        self.state["eta_s"] = (el / done * (total - done)) if done else None
        self.write()

    def event(self, kind, msg):
        lst = self.state["warnings" if kind == "warning" else "errors"]
        lst.append({"time": now_iso(), "msg": str(msg)[:2000]})
        del lst[:-self.MAX_EVENTS]
        self.write()

    def update(self, **kw):
        self.state.update(kw)
        self.write()
