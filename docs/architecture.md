# Initial Architecture Boundary

The shared workflow is package-centric:

1. Intake registers a package and immutable source artifact.
2. A pinned execution context chooses graph, type, rules, and provider versions.
3. The graph classifies/splits/parses documents and calls type-defined extraction.
4. Values are validated and tied to source evidence.
5. Deterministic rules and one rollup calculate acceptance and exceptions.
6. The manifest links source, versions, attempts, costs, evidence, decisions, and delivery.

Graph state holds only the durable information needed to resume. Large source/parse/delivery artifacts live behind an artifact-store port. Business events and audit history remain separate from graph checkpoints. The local filesystem artifact store is create-only and verifies content hashes; a future Cloud Storage adapter can implement the same port.

The full boxed picture of runtime plus continual learning, including the eight element skills, LangGraph nodes, and the learning plane, is in [`learning-loop.md`](learning-loop.md#picture-of-the-whole-pipeline). The diagram below is the shorter M0/M1 local execution path.

## Local M0/M1 execution path

```mermaid
flowchart LR
    Client --> API[FastAPI intake]
    API -->|original bytes, SHA-256| Files[Local artifact store]
    API -->|one transaction| DB[(PostgreSQL business tables)]
    DB --> Outbox[Transactional outbox]
    Outbox --> Worker[Lease and fencing worker]
    Worker --> Graph[LangGraph package workflow]
    Graph --> Checkpoint[(LangGraph checkpoint tables)]
    Graph --> Review[Idempotent review case]
    Review --> Gate[Side-effect-free interrupt]
    Gate -->|typed decision| Outbox
    Graph --> Pack[Versioned domain pack]
    Graph --> Files
    Worker --> Events[Append-only execution events]
    Worker --> DB
```

The API registers package metadata and a `PACKAGE_SUBMITTED` outbox event in one transaction. The worker claims outbox records, acquires a generation-counted execution lease, verifies the pinned domain-pack digest, invokes the graph with `run_id` as its checkpoint thread, stores a manifest, then records completion with the lease fencing token. The outbox can be redelivered; terminal package records are treated as complete.

When a document needs review, a graph node creates an idempotent review case and writes the associated package events before the next node calls LangGraph `interrupt`. The worker releases its lease when the graph parks. A review decision is stored and queued separately; the worker acquires a new lease and resumes with `Command(resume=decision)` on the same thread. The interrupt node has no side effects, so LangGraph may safely re-enter it after a restart.

At intake, the execution context pins the graph version, hash of the graph artifact, LangGraph version, and state-schema version. The local registry serves only its current build. If a parked package requests a build the local runtime cannot prove compatible, the worker quarantines it as `BLOCKED_VERSION_SKEW`; it never resumes the thread on changed code.

Learning evidence has a separate append-only ledger. The M1 API captures correction, adjudication, and blind-audit records with consent and provenance but does not feed them into a running graph. Later learning-plane services transform eligible evidence into labels, datasets, candidates, and approved versioned artifacts.

For M1, the parser boundary is deliberately narrow: the worker accepts a saved canonical parse-artifact JSON through the `ParserGateway` interface. It does not claim to parse PDF or image uploads. A live parser adapter and media-specific security controls are a later milestone. The synthetic fixture graph has explicit extraction, JSON Schema validation, evidence verification, a single derivation retry for footer-sourced weight, document rules, rollup, and manifest nodes.

Shared code owns package/document/field/evidence identifiers, workflow state, storage, evaluation, and provider interfaces. Sector and document-type packs own schemas, rules, traps, prompts, and examples. A type snapshot is immutable during a run.

The first type pack is Trade Finance → Bill of Lading v1. Its rules must not leak into global workflow logic. The M1 graph is deterministic and does not call any model. Ollama is installed as an optional local comparison host; no external model, customer corpus, hosted parser, or cloud service is used in the first slice. PostgreSQL 17 stores business records, event history, outbox, and leases. LangGraph's checkpoint tables remain separate by responsibility. Local file artifacts live below the ignored `.data/` directory.

## Source diagrams

Consult the supplied versions of:

- fig1-system-architecture.svg
- fig2-endpoint-flows.svg
- fig3-trade-data-flow.svg
- fig4-harness-anatomy.svg
- fig6-learning-loops.svg
- fig7-memory-architecture.svg
- 11-google-cloud-deployment.svg
- 12-state-and-memory.svg
- 14-walkthrough-governance.svg

