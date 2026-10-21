# Instance creator

Interactive editor for new Flow Free instances: choose grid size and number of
colours, place the endpoints by clicking, and save the instance in the format
of `data/` (`data/WxH/<category>/<version>.py`). On saving, the SAT solver can
check feasibility. The UI logic is in `src/instance_creator/`.

```bash
python experiments/instance_creator/run.py
```
