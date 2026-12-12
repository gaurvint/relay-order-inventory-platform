# Relay — Order & Inventory Integration Platform

A working portfolio project connecting order entry, transactional stock reservations, and a separate simulated billing system.

**Stack:** React + TypeScript + Vite, FastAPI, SQLAlchemy, PostgreSQL, Docker Compose. SQLite is also supported for lightweight local development. All monetary values are stored as integer paise.

## Run locally

You need Python 3.13+ and Node.js 22.12+ (Node 24 LTS recommended).

From the project root:

~~~powershell
python scripts/dev.py --setup
~~~

This installs dependencies, seeds demo data, and starts the web app, orders API, billing API and worker.

- Web app: http://127.0.0.1:5173
- Interactive API docs: http://127.0.0.1:8000/docs
- Logs: data/logs/
- Stop: Ctrl+C in the launcher terminal. Data is preserved.
- Subsequent starts: python scripts/dev.py

The default is SQLite. To use **real PostgreSQL without Docker**:

~~~powershell
python scripts/dev.py --setup --database postgres
~~~

An optional npm development utility starts PostgreSQL 17 on 127.0.0.1:55432, with separate orders and billing databases. It stores data under data/postgres/. No system service or OS user is created. Later, omit --setup. If you already started devtools/postgres.mjs, use --external-postgres.

| Account | Email | Password | Permissions |
| --- | --- | --- | --- |
| Administrator | admin@relay.example | DemoAdmin123! | All features, catalogue/stock changes, retries and fault lab |
| Staff | staff@relay.example | DemoStaff123! | Read workspace data; create customers/orders; fulfil invoiced orders |

These credentials are deliberately public **local demo accounts**. They are created only by the explicit seed command. The app does not create users automatically on startup.

## Run with Docker Compose

Requires Docker Desktop/Engine with Compose.

~~~sh
docker compose up --build -d
docker compose exec api python -m app.seed
~~~

Open http://127.0.0.1:8080. API docs are at http://127.0.0.1:8000/docs.
The stack includes independent PostgreSQL databases, orders API, billing API, a background worker, and an nginx-served frontend.

~~~sh
docker compose logs -f worker
docker compose down
~~~

Stopping containers preserves database volumes. No volume deletion is needed for normal development.

## What works

- Admin/staff JWT authentication with Argon2 password hashing and server-side permissions.
- Product catalogue, opening stock, stock adjustments and low-stock thresholds.
- Customer contact creation and listing.
- Multi-item orders with immutable price/name snapshots.
- Atomic stock reservation and order creation.
- A persistent transactional outbox, saved in the same transaction as the order.
- A separate billing service and database.
- Invoice idempotency using a persisted unique key plus request fingerprint.
- Automatic retries with exponential backoff, terminal failures, and administrator recovery.
- Atomic worker claims, expiring leases and stale-result protection.
- Order fulfilment that dispatches reserved stock.
- Audit history, live dashboard, search/filtering and responsive layouts.
- A billing fault lab for failures before creation and failures after invoice commit.

### Stock lifecycle

"On hand" includes reserved stock. Available = on hand − reserved.

1. Confirming an order reserves units without changing on-hand quantity.
2. Invoicing leaves that reservation intact.
3. Fulfilling the invoiced order reduces both on-hand and reserved quantity exactly once.
4. Administrators cannot adjust on-hand quantity below the existing reservation.

The project intentionally has no cancellation/refund workflow yet.

## Demonstrate the difficult case

1. Sign in as the administrator.
2. Open Integrations.
3. In Reliability Lab, choose "Save invoice, then lose response" and click "Arm scenario".
4. Create a new order.
5. The billing service commits an invoice but returns a simulated HTTP 503.
6. The job becomes "Retry scheduled". Its order still awaits acknowledgement.
7. After the configured delay, the worker sends the same stable invoice key.
8. Billing returns the existing invoice. The job becomes "Synced".
9. The automated lost-response test checks that billing contains exactly one invoice.

"Process next job" checks for a due job; it does not override retry timing. "Retry" makes a retrying/failed job due immediately while preserving its invoice key. A normal worker runs continuously, so manual processing is optional.

## Architecture

~~~mermaid
flowchart TD
  UI["React workspace"] --> API["Orders API"]
  API --> DB["Orders database: stock, orders, outbox"]
  DB --> Worker["Billing worker"]
  Worker --> Billing["Billing API"]
  Billing --> Invoices["Separate invoice database"]
  Worker --> DB
~~~

| File | Responsibility |
| --- | --- |
| backend/app/main.py | Authenticated HTTP endpoints and workspace data |
| backend/app/services.py | Order transactions, stock protection and fulfilment |
| backend/app/worker.py | Claiming jobs, HTTP delivery, backoff and recovery |
| backend/app/billing.py | Separate invoice API, deduplication and fault simulation |
| backend/app/models.py | Tables, foreign keys, unique constraints and stock invariants |
| backend/app/security.py | Password hashing, JWT verification and role checks |
| backend/app/seed.py | Repeatable demo users, catalogue, customers and sample orders |
| frontend/src/App.tsx | Workspace screens, forms and live refresh |
| scripts/dev.py | Cross-platform local process launcher |

### Why duplicate invoices do not happen

The application uses **at-least-once delivery**, not a claim of exactly-once network transport.

- Each order has a caller-supplied request key scoped to its creator. Repeating the same request returns the existing order; changing the body with that key returns HTTP 409.
- Every billing job has a durable ID reused as its invoice idempotency key on every attempt, including manual retries.
- Billing stores that key under a database uniqueness constraint. It also compares a hash of the request payload.
- The billing service commits before acknowledging success. If the acknowledgement is lost, a replay returns the existing invoice.

### Why stock does not oversell

Reservation is a conditional database update, not a read-then-write check:

~~~sql
UPDATE products
SET stock_reserved = stock_reserved + :quantity
WHERE id = :product_id
  AND stock_on_hand - stock_reserved >= :quantity;
~~~

A zero affected-row count rejects the order. Every line, the order, the outbox entry and its audit record share one commit. If any line fails, all reservations roll back. Product updates run in deterministic ID order to reduce deadlock risk.

### Worker recovery

Claims use a conditional update and a random lease token. HTTP happens **after the claim commits**, outside the inventory transaction. Only the worker still holding that token can record its result. After a crash, the lease expires and a later worker may reclaim the job. A crash on the final attempt exposes the job as failed for manual recovery.

Retryable errors: connection/timeouts, HTTP 408, HTTP 429, and server errors. Other HTTP client errors become terminal failures. Defaults: five attempts per retry cycle, delays starting at five seconds and capped at five minutes. Lifetime attempts remain visible after manual retries.

## Tests

From backend/, with the virtual environment Python:

~~~powershell
..\.venv\Scripts\python.exe -m pytest -q
..\.venv\Scripts\python.exe -m ruff check app tests
~~~

On macOS/Linux, use ../.venv/bin/python.

To run the same suite against local PostgreSQL:

~~~powershell
..\.venv\Scripts\python.exe -m pytest -q --postgres-url postgresql+psycopg://relay:relay-local-only@127.0.0.1:55432/relay_test
~~~

Each PostgreSQL test creates two uniquely named schemas and removes only those schemas afterwards. It does not clear the application's tables. The test database user needs permission to create schemas.

The tests cover concurrent reservations, all-or-nothing rollback, duplicate requests, changed idempotency payloads, permissions, stock adjustments, fulfilment, successful billing, lost acknowledgements, network failure, retry exhaustion, manual recovery, worker leases, stale worker results and persisted dashboard totals.

Frontend verification:

~~~sh
cd frontend
npm ci
npm run build
~~~

The GitHub Actions workflow runs backend tests on SQLite and PostgreSQL and builds the frontend.

## Manual development

Install Python requirements from backend/requirements-dev.txt and run npm ci in frontend/. Start these in separate terminals:

~~~sh
# All Python commands below run from backend/ with the virtual environment active.
python -m app.seed
uvicorn app.billing:app --host 127.0.0.1 --port 8001
uvicorn app.main:app --host 127.0.0.1 --port 8000
python -m app.worker

# From frontend/:
npm run dev
~~~

Copy .env.example to .env in the root if you want to change settings. The launcher explicitly selects its database URLs. Manual commands read .env and default to backend/data/ when using relative SQLite paths.

## Configuration

| Variable | Purpose |
| --- | --- |
| DATABASE_URL | Orders database URL |
| BILLING_DATABASE_URL | Separate billing database URL |
| BILLING_URL | Worker-to-billing service URL |
| JWT_SECRET | Signing key for short-lived access tokens |
| BILLING_SERVICE_KEY | Internal billing authentication key |
| DEMO_MODE | Enables fault simulation; seeding requires true |
| RETRY_BASE_SECONDS | Initial retry delay |
| MAX_ATTEMPTS | Attempts before terminal failure |
| LEASE_SECONDS | Crash-recovery lease duration |
| CORS_ORIGINS | Comma-separated allowed frontend origins |

This is a locally runnable portfolio application, not a production deployment. Before exposing it externally, add user provisioning/password recovery, login rate limiting, managed secrets and TLS, database migrations/backups, pagination beyond the current bounded lists, monitoring, and reconciliation/cancellation workflows. Set DEMO_MODE=false and provide strong non-demo secrets. The Compose database passwords are local development values.

External HTTP proxy environment variables are deliberately ignored for the internal billing connection. Browser authentication uses sessionStorage and one-hour bearer tokens. UI role visibility is backed by server-side checks. There is no real payment processing; the billing service is a simulator.

## Technical references

- [FastAPI security](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/)
- [SQLAlchemy transactions](https://docs.sqlalchemy.org/en/20/orm/session_transaction.html)
- [PostgreSQL constraints](https://www.postgresql.org/docs/current/ddl-constraints.html)
- [Vite](https://vite.dev/guide/)
- [Optional embedded PostgreSQL development utility](https://github.com/leinelissen/embedded-postgres)
