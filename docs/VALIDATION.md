# Validation record

Validated locally on 12 December 2026.

| Check | Result |
| --- | --- |
| Python backend suite using SQLite | 25 passed |
| Backend suite with PostgreSQL-backed application fixtures | 25 passed |
| Backend coverage from SQLite run | 87% statement coverage |
| Ruff checks for app, tests and launcher scripts | Passed |
| TypeScript checking and Vite production build | Passed |
| Real HTTP lost-acknowledgement smoke test | Passed: two attempts, one invoice, same order on request replay, successful fulfilment |
| Browser sign-in, order form and confirmed order | Passed |
| Browser billing synchronisation | Newly created order reached Synced with invoice reference |
| Responsive 390px layout and mobile navigation | Checked; document scroll width equals viewport content width |
| Browser console during final UI check | No error entries |
| Compose YAML structure | Parsed and checked |
| Docker image build / container startup | Not run: Docker is not installed in this environment |

Runtime used Python 3.13.5, Node.js 24.14.1, and PostgreSQL 17.12. The full native PostgreSQL application was started with the local launcher and a separate optional development PostgreSQL runner.

The backend test runner currently emits a dependency deprecation warning about Starlette's httpx-based TestClient. It does not fail the suite. A Python environment snapshot is saved in backend/requirements-lock.txt; JavaScript dependencies use committed package-lock.json files.

The live smoke test and browser check create clearly labelled demo orders. They are ordinary persisted operations, not fabricated dashboard counters. No throughput or latency benchmark has been claimed.

## Reproduce

From the project root, after dependencies are installed:

~~~powershell
# SQLite test suite
.\.venv\Scripts\python.exe -m pytest -q -c backend/pyproject.toml backend/tests

# Use backend/ as the working directory for the PostgreSQL command:
# ..\.venv\Scripts\python.exe -m pytest -q --postgres-url postgresql+psycopg://relay:relay-local-only@127.0.0.1:55432/relay_test

# Exercise the running local services over HTTP:
.\.venv\Scripts\python.exe scripts/smoke.py

# Build the frontend from frontend/:
# npm run build
~~~

For the canonical test instructions and dependency setup, see README.md.
