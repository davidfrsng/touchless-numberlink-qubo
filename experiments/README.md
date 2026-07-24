# experiments/ — runnable experiments and tools

One folder per experiment, each with its own `README.md` and a `run.py`:

```bash
python experiments/<name>/run.py [instance]
```

Parameters are hard-coded (tuned, frozen) for reproducibility; results are saved
incrementally to `results/<name>/<timestamp>/`. Experiments marked *needs token*
in the top-level `README.md` require a D-Wave token in `.env`; all others run
offline (SAT, SA, and every analysis). See the top-level `README.md` for the full
experiment catalogue.
