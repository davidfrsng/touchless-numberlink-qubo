"""Entry point for the Flow-Free QUBO demo.

Starts a small local web server and opens the UI in your browser.

    python run.py

Then open http://127.0.0.1:5000 if it does not open automatically.
"""
import sys
import threading
import webbrowser
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "app"))

PORT = 5000
URL = f"http://127.0.0.1:{PORT}"


def _open():
    import time
    time.sleep(1.2)
    try:
        webbrowser.open(URL)
    except Exception:
        pass


def main():
    import server
    print("=" * 60)
    print("  Flow-Free QUBO demo")
    print(f"  Open:  {URL}")
    if not server.bridge.has_token():
        print("  Note:  no D-Wave token found -> Quantum Annealer runs only")
        print("         on the cached example instances.")
    print("=" * 60)
    threading.Thread(target=_open, daemon=True).start()
    server.app.run(host="127.0.0.1", port=PORT, debug=False, threaded=True)


if __name__ == "__main__":
    main()
