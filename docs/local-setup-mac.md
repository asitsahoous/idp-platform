# Local setup on macOS

## One command (recommended)

From the repo root, after `git pull`:

```bash
brew install uv postgresql@17
brew services start postgresql@17
export PATH="/opt/homebrew/opt/postgresql@17/bin:$PATH"

./scripts/setup_mac_local.sh    # first time only
./scripts/run_studio_mac.sh     # API + worker, same DB
```

Open **http://127.0.0.1:8000/playground** (root `/` redirects there).

## You must set a token in the UI

The playground does not work until a Bearer JWT is stored:

```bash
IDP_ENV=test IDP_OIDC_TEST_MODE=true \
  IDP_OIDC_HS256_TEST_KEY="acceptance-test-key-which-is-at-least-32-bytes" \
  uv run idp dev-token
```

Copy the printed string → paste in the playground → **Use token** → run intake or quick-run.

## Common failures

| Symptom | Fix |
|--------|-----|
| `psql: command not found` | `brew install postgresql@17` and add `postgresql@17` to `PATH` (see above). |
| `connection refused` | `brew services start postgresql@17` |
| Upload stays pending forever | Worker not running. Use `./scripts/run_studio_mac.sh` (includes worker) or second terminal: `export IDP_DATABASE_URL=postgresql:///idp && uv run idp worker` |
| API and worker disagree | **Same** `IDP_DATABASE_URL` in both terminals. Default is `postgresql:///idp` (not `postgres`). |
| `401` / intake blocked | Mint `dev-token` and click **Use token** in the UI. |
| PDF `422` Docling | Try `samples/` or `fixtures/` first; some personal PDFs fail the sandbox parser. |
| Port 8000 in use | `lsof -i :8000` and stop the other process, or `IDP_BIND_PORT=8001 ./scripts/run_studio_mac.sh` |

## Two-terminal mode (optional)

Terminal 1:

```bash
./scripts/demo_studio_local.sh
```

Terminal 2 (same database URL as printed by terminal 1):

```bash
export IDP_DATABASE_URL=postgresql:///idp
uv run idp worker --poll-interval 2
```

## Verify install

```bash
uv sync
export IDP_ACCEPTANCE_MAINTENANCE_URL=postgresql:///postgres
uv run python scripts/verify_build_complete.py --full
```

`IDP_ACCEPTANCE_MAINTENANCE_URL` must be a role that can `CREATEDB` (on Homebrew Mac, your macOS user on database `postgres` is typical).
