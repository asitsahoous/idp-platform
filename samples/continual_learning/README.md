# Continual learning loop corpus

Held-out evaluation for the three runtime learning loops:

| Loop | What it learns | Runtime effect |
|---|---|---|
| Document type | Consensus heading markers | Classifier recognizes new / variant types |
| Type × element cell | Label regexes scoped to one type | Fields extract on that type's layout |
| Platform element | Generic mechanics (`Ship Name`) | Same field works on other types |

Training is split into **waves** so accuracy and cost move over time instead of jumping in a single promote.

Cost uses `fully_loaded_cost_per_accepted_page` with the explicit tariff in `idp_platform.learning.loop.COST_TARIFF`. Missed types cost a 4-minute document review; missed fields on a known type cost 1.25 minutes and a small local-model fallback; auto-accepted pages carry compute + overhead only.

```
uv run python scripts/run_continual_learning_eval.py
```
