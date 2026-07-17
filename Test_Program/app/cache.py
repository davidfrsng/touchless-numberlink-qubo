"""Cached QA results for the example instances.

Live QA needs a D-Wave token. So the demo ships pre-computed QA runs for the
embeddable example instances (4x4, 5x5, 7x7) at the default tuned settings.
Without a token, QA is only offered on those cached examples; the stored event
stream is replayed so the full workflow animation still plays.

Run `generate_qa_cache.py` once (with a token) to populate this folder.
"""
import json
from pathlib import Path

CACHE_DIR = Path(__file__).resolve().parent / "cache"
CACHE_DIR.mkdir(exist_ok=True)


def _file(instance_id, encoding):
    return CACHE_DIR / f"qa_{instance_id}_{encoding}.json"


def has_cache(instance_id, encoding):
    return _file(instance_id, encoding).exists()


def load_cache(instance_id, encoding):
    try:
        return json.loads(_file(instance_id, encoding).read_text(
            encoding="utf-8"))
    except Exception:
        return None


def save_cache(instance_id, encoding, events):
    _file(instance_id, encoding).write_text(
        json.dumps(events, indent=1), encoding="utf-8")
