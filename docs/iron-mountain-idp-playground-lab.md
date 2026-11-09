# Iron Mountain IDP Playground — processor lab

**Surface:** testing lab for Parse, Classify, Split, Extract.  
**Product:** [`iron-mountain-idp-studio-product.md`](iron-mountain-idp-studio-product.md)  
**Samples:** [`iron-mountain-idp-samples-map.md`](iron-mountain-idp-samples-map.md)

The lab is not a second engine. Every Try sample / Run calls `POST /v1/playground/quick-run` or `POST /v1/intake` with a new Idempotency-Key.

## Hub (`#/playground`)

Four equal workspaces. Copy: “Test one processor. The same run is a Job.”

| Workspace | Route | Try sample (default) | After Run |
|---|---|---|---|
| Parse | `#/playground/parse` | `parse_simple_invoice` | canvas `lens=parse` |
| Classify | `#/playground/classify` | `parse_simple_invoice` (inspect disposition) | `lens=classify` |
| Split | `#/playground/split` | `mixed_lc` | `lens=split` |
| Extract | `#/playground/extract` | `commercial_invoice` | `lens=extract` |

Each card: Try sample, Open workspace, API.

## Workspace chrome (before a run)

```
Playground / Parse
[Try sample] [Run] [API Integration] [Open in Jobs]

┌ Dropzone / last file ┬ Configuration (read-only policy) ┐
│                      ├ Result (empty until run)          │
└──────────────────────┴──────────────────────────────────┘
```

- **Try sample** does not ask for a file.
- **Run** uses the chosen file on the dropzone (`POST /v1/intake`) with this workspace’s lens on the resulting job.
- **Open in Jobs** goes to `#/jobs` filtered conceptually by this processor (search/filter).
- After a run, the **shared canvas** loads; the switcher can inspect other stages of the same run without re-executing.

## Session (sessionStorage)

Keys: `idp-token`, `idp-last-intake`, `idp-session-run`, `idp-session-sample`, `idp-session-lens`, `idp-session-file`. Never store `tenant_id` or `reviewer_id` as asserted identity.

New submit: new UUID idempotency key. Switching lens: hash only.

## Configuration per processor (read-only)

- **Parse:** accepted media, max bytes, sandboxed parser, source SHA-256 once known.
- **Classify:** `marker-rules/2`, MIN_EVIDENCE=2, 69 types, modeled vs recognized. Optional advisory candidate subset for `stage-execution` (does not accept).
- **Split:** original 1-based pages; fan-out when ≥2 extractable segments.
- **Extract:** pinned `sector/type/version`; field list; Deterministic / Structured / Vision as policy pills, not radios.

## Handoff to product

Every lab run appears in **Jobs**. Fan-out parents appear in **Packets**. UNKNOWN types appear in **Review**. Classify/Extract **Open types** → `#/types/{id}`.
