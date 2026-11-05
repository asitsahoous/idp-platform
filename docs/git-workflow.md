# Git Workflow

## Branch tree

```text
main
├── codex/m0-durability
│   └── codex/m0-state-contracts
│       └── codex/m1-fixture-safety
└── codex/m1-evidence
```

`main` is the shared, reviewed integration line. A child branch means that its
work requires every parent change. A sibling branch means that it can be
reviewed and integrated independently.

For the current build, M0 durability is the parent of state-contract work,
and fixture safety is a child because it relies on the pinned graph/state
contract. The independently useful M1 evaluation work was merged into the
fixture-safety branch, retaining its history and keeping the final integration
line self-contained.

## Worktree rule

Each active branch has its own directory, virtual environment, database, and
artifact root. Do not share `.data`, `IDP_DATABASE_URL`, or artifact paths
between worktrees: durable checkpoints and test fixtures must never leak
across branches.

```sh
git worktree list
git worktree add -b codex/<milestone>-<scope> ../idp-platform-<scope> <parent-branch>
```

## Ownership rule

One branch owns graph topology, state schema, worker code, persistence, and
ordered SQL migrations at a time. Those files have high merge risk and their
contracts must evolve in sequence.

Parallel branches may own non-overlapping work such as fixture evaluation,
documentation, static infrastructure, or a new domain pack once its shared
interfaces are stable.

## Approval-only Git operations

The assistant may inspect repository state, edit files, run local checks, and
prepare a reviewable diff. It must not commit, push, merge, rebase, cherry-pick,
create or delete branches/worktrees, or change remotes unless the user explicitly
approves that specific Git operation in the current task. Approval for one
operation does not authorize another. Never infer approval from a request to
implement, test, or prepare a change.

Before requesting approval, finish the requested local work and report the exact
branch, files, checks, and Git operation proposed. Leave all changes uncommitted
by default. No operation may bypass normal review or milestone acceptance.

No branch is evidence that a milestone passed. M0 acceptance and local backup
and restore procedures must be reviewed before integration is proposed.
