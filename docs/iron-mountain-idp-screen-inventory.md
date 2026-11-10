# Screen inventory — Iron Mountain IDP Studio

| ID | Name | Hash | Primary CTA | Data |
|---|---|---|---|---|
| S0 | Shell / no token | `/playground` | Use token / Mint | `GET /v1/playground/capabilities` |
| P1 | Process hub | `#/process` | Run intake | `GET /v1/playground/runs`, `GET /v1/playground/contract` |
| L0 | Playground hub | `#/playground` | Open Parse/Classify/Split/Extract | contract.quick_samples |
| L1 | Parse workspace | `#/playground/parse` | Try sample / Run | quick-run or intake |
| L2 | Classify workspace | `#/playground/classify` | Try sample / Run | same |
| L3 | Split workspace | `#/playground/split` | Try sample / Run | mixed_lc / split PDF |
| L4 | Extract workspace | `#/playground/extract` | Try sample / Run | commercial_invoice |
| J1 | Jobs list | `#/jobs` | Open | `GET /v1/playground/runs` |
| J2 | Run canvas | `#/jobs/{id}?lens=` | Copy run id / API | `GET /v1/playground/runs/{id}` |
| T1 | Types list | `#/types` | Open | `GET /v1/playground/registry` |
| T2 | Type detail | `#/types/{id}` | Run sample if any | `GET /v1/playground/registry/{id}` |
| K1 | Packets list | `#/packets` | Open | `GET /v1/playground/packets` |
| K2 | Packet detail | `#/packets/{id}` | Open child job | packet APIs |
| R1 | Review queue | `#/review` | Open | runs filtered REVIEW_STATES |
| E1 | Evaluate | `#/evaluate` | — | `GET /v1/playground/evaluations` |
| G1 | Govern | `#/govern` | Candidates / Patterns | promotion + releases |
| I1 | Integrate | `#/integrate` | Intake / fixture snippets | static recipes + MCP 6.2 ref |
| J3 | Run provenance | `#/jobs/{id}` | Govern link | Epic 05 chain + pins |
| J4 | Run router | `#/jobs/{id}` | Govern gates | Epic 02 tier table |
| E2 | Evaluate scores | `#/evaluate` | — | four-score tiles + baselines |
| G2 | Govern flywheel | `#/govern` | Ledger / Patterns | Epic 11 consent + releases |
| K3 | Packets hub | `#/packets` | mixed_lc CTA | packet KPIs + Journey C |
| X1 | Roadmap drawer | Process, Review, … | Drive links only | parked epics 04, 07–10 |

Drive traceability: [drive-ux-screen-traceability.md](drive-ux-screen-traceability.md).

## J2 canvas wire

```
Jobs / {short} / {type}     [Copy run id] [API Integration]
[ Parse | Classify | Split | Extract ]
┌ docs ┬ page+boxes ┬ Configuration | Result | Timeline | API ┐
```

## API modal

Title API Integration. Chip = lens or sample. Languages cURL | Python | JavaScript. Steps Submit, Poll. Host `window.location.origin`. Bearer `<token>`.
