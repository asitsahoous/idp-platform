# Model and Reasoning Allocation

This repository follows the user-supplied model-routing policy for future implementation work. Route by the highest-risk aspect of the task; if work spans tiers, use the highest tier for the whole task or split it into independently reviewable pieces.

| Work type | Model and reasoning | Examples |
|---|---|---|
| Core architecture and design | GPT-6.1 Sol with very high effort | State model, ownership boundaries, durable state semantics, schema and contract decisions, recovery design |
| Implementation | GPT-6.1 Terra with high effort | Runtime code, persistence, APIs, providers, migrations, infrastructure, security-sensitive behavior |
| Bounded leaf work | GPT-6 Luna with low effort | Repetitive manifests, fixture metadata, boilerplate, small isolated documentation edits |

The allocation follows the risk of the change. Choose Sol for decisions that establish or alter the platform's architecture and core contracts. Choose Terra to implement an established design, including safety-critical implementation. Choose Luna only where scope and expected behavior are already bounded and changes cannot alter architecture, contracts, persistence, permissions, or promotion safety. Escalate uncertain or cross-cutting work to Sol. Record material decisions in `BUILD_LOG.md` regardless of allocation.
