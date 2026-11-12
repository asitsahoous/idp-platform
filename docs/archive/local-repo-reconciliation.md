# Local repo reconciliation (Codex, Cursor, GitHub)

## Source of truth

| System | Role |
|--------|------|
| **GitHub `main`** | Canonical code for `asitsahoous/idp-platform` |
| **Mac clone** | Your working copy — must fast-forward to `origin/main` |
| **Cursor Cloud Agent** | Clones the same repo; always tracks `main` |
| **`codex/*` branches** | Historical milestone branches; do not develop on them |

Codex often used worktrees under paths like  
`.../Codex/.../outputs/idp-platform-evaluation-runner`. Those folders are
valid git clones only if they still point at this remote. If in doubt, prefer
one primary folder (for example `~/Projects/idp-platform`).

## One-command sync on the Mac

From the repository root:

```bash
chmod +x scripts/align-local-with-github.sh   # first time only
./scripts/align-local-with-github.sh
```

The script will:

1. `git fetch origin`
2. Report behind/ahead vs `origin/main`
3. Stash uncommitted changes if needed
4. Create a `rescue/local-only-*` branch if you have unpushed commits
5. Fast-forward `main` to `origin/main`
6. Run `uv sync` when `uv` is installed

## Verify without changing anything

```bash
git fetch origin
git status -sb
git rev-parse --short HEAD
git rev-parse --short origin/main
git rev-list --left-right --count HEAD...origin/main
```

You want `0  0` behind/ahead and the same short SHA for `HEAD` and
`origin/main`.

## Fresh clone (cleanest)

If the Codex output folder is confusing or has a broken remote:

```bash
git clone https://github.com/asitsahoous/idp-platform.git ~/Projects/idp-platform
cd ~/Projects/idp-platform
uv sync
uv run python scripts/run_m0_acceptance.py
```

Open `~/Projects/idp-platform` in Cursor and archive the old Codex output path.

## After reconciliation

- Read `CURSOR_HANDOFF.md` for invariants and verification baselines.
- Cloud Agent VMs can use `.cursor/cloud-install.sh` and
  `.cursor/cloud-start.sh` after pulling `main`.
