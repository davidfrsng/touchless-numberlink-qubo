# Flow-Free QUBO — Interactive Demo

A small web app to try the Flow-Free solvers from this thesis: build a puzzle,
or pick an example, and solve it with **Simulated Annealing**, the **Quantum
Annealer** (D-Wave), or a classical **SAT solver** — and watch the whole
pipeline (preprocessing → QUBO → embedding → sampling → verification) run live.

It reuses the project's own modules in `../src` (no logic is re-implemented).

## Setup

You need **Python 3.10+**. From this folder:

```bash
pip install -r requirements.txt
python run.py
```

Then open <http://127.0.0.1:5000> (it should open automatically).

## Using it

1. **Pick an instance** under *Instances* — either an example (4×4, 5×5, 7×7,
   10×10) or one you build yourself in the *Instance editor* (top-left explains
   how). A self-made puzzle is only accepted if it is a real, solvable Flow-Free
   instance (checked with the SAT solver Glucose3).
2. **Choose a solver** and, optionally, settings (encoding, preprocessing on/off,
   number of runs, reads, sweeps, chain strength). If you change nothing, the
   **tuned default parameters** from the thesis are used.
3. Press **Solve** and watch the workflow stream in; the solved puzzle and a full
   metrics table appear at the bottom.

## Quantum Annealer (token)

- **With** a valid `DWAVE_API_TOKEN` (in `../.env`), QA runs live on the QPU.
- **Without** a token, QA still works **for the example instances at default
  settings** by replaying a pre-computed run (shown with a "cached" note).
  Custom instances/settings then disable QA — use SA or SAT instead.
- The **10×10** example is too large to embed on the QPU; QA reports this
  honestly (this is exactly the embedding limit discussed in the thesis). Use
  SA or SAT for it.

To (re)generate the cached QA results, run once on a machine with a token:

```bash
python generate_qa_cache.py
```

## What you see

- **Top-left:** how to use the editor. **Top-right:** a 4×4 puzzle solving itself
  on a loop.
- **Workflow:** every stage as it happens (preprocessing reduction, QUBO size,
  embedding qubits/chain length, each sampling run with CEGAR iterations).
- **Result:** the solved board drawn in Flow-Free style plus all stored metrics
  (success rate, best energy, ARPD, p_gs, TTS, chain-break, qubits, …).
