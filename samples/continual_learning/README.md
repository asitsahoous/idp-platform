# Continual learning loop corpus

Synthetic parse-text documents used to measure whether **document-type** and **document-element** learning actually raise held-out accuracy.

Layouts are shared across `train` and `heldout`; only values change. Headings are deliberately outside the pinned classifier markers and field regex aliases, so iteration 0 is a weak baseline.

Run:

```
uv run python scripts/run_continual_learning_eval.py
```
