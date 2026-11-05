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

## Integration rule

1. Commit small, coherent changes on the owning branch.
2. Compile and run the approved acceptance checks in that worktree.
3. Push the branch to the private remote.
4. Review the branch against its parent, then merge in dependency order.
5. Merge into `main` only after the milestone exit criteria are met.

No branch is evidence that a milestone passed. For example, the current M0
branches are intentionally not merged into `main` until crash, takeover,
checkpoint-recovery, and review-race acceptance checks have passed.
