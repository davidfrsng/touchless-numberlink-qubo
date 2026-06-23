"""Pre-compute QA runs for the embeddable example instances (default settings)
and store them so the demo can show QA without a live D-Wave token.

Run this ONCE on a machine that has a valid DWAVE_API_TOKEN (.env):

    python generate_qa_cache.py

It writes app/cache/qa_<id>_<encoding>.json for 4x4, 5x5 and 7x7.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "app"))

import bridge        # noqa: E402
import instances     # noqa: E402
import cache         # noqa: E402

ENCODINGS = ["edge", "cell"]


def main():
    if not bridge.has_token():
        print("[X] No DWAVE_API_TOKEN found. Cannot generate the QA cache.")
        sys.exit(1)
    for ex in instances.EXAMPLES:
        if not ex["qa_embeddable"]:
            print(f"[skip] {ex['id']} not embeddable on the QPU.")
            continue
        for enc in ENCODINGS:
            print(f"[run ] QA {ex['id']} ({enc}) ...")
            events = list(bridge.solve_events(
                instances._abs(ex["path"]), "qa", enc, True, None))
            if any(e.get("stage") == "error" for e in events):
                err = next(e for e in events if e.get("stage") == "error")
                print(f"       skipped: {err.get('reason')}")
                continue
            cache.save_cache(ex["id"], enc, events)
            print(f"       cached -> {cache._file(ex['id'], enc).name}")
    print("Done.")


if __name__ == "__main__":
    main()
