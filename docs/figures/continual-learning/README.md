# Continual-learning figures

Generated diagrams (01–06) come from `scripts/render_cl_figures.py`. `drive-fig*` files are copies of selected Drive PNGs from **03 · IDP Agentic Harness / 01 · Figures**.

| Local file | Drive original | Used for |
|---|---|---|
| `01-system-context.png` | generated | Master guide: runtime vs learning plane |
| `02-governed-learning-loop.png` | generated | Evidence → label → candidate → gate |
| `03-document-sequence.png` | generated | Per-document path |
| `04-dataset-augmentation.png` | generated | Snapshot hashing |
| `05-release-lifecycle-and-demotion.png` | generated | Release state machine |
| `06-eval-harness-loop.png` | generated | Held-out evaluation |
| `drive-fig03-runtime-data-flow.png` | Harness Data Flow Diagram | Design reference |
| `drive-fig05-knowledge-matrix.png` | Knowledge Matrix Diagram | Design reference |
| `drive-fig06-two-learning-loops.png` | fig6 learning loops | Design reference |
| `drive-fig10-package-graph.png` | 10-package-graph-langgraph.png | LangGraph package graph |
| `drive-fig12-state-and-memory.png` | 12-state-and-memory.png | State/memory (Drive names AlloyDB; repo uses PostgreSQL 17) |
| `drive-fig14-walkthrough-governance.png` | 14-walkthrough-governance.png | Synthetic worked example |
| `drive-fig15-walkthrough-failure.png` | 15-walkthrough-failure-path.png | Synthetic failure path |

Do not treat Drive SVGs as runtime architecture. The implemented boxed diagram is in [learning-loop.md](../../learning-loop.md). Full Drive figure list: [drive-index.md](../../drive-index.md).
