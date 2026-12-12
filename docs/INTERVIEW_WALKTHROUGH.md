# How to present Relay in an interview

## A 45-second explanation

"Relay connects order management, inventory and billing. The React interface calls a FastAPI backend backed by PostgreSQL. When an order is confirmed, the application reserves stock and saves a pending billing job in one database transaction. A separate worker delivers that job to a simulated billing service. That service stores an idempotency key so that retries return the original invoice. I can demonstrate a lost response after invoice creation and show that recovery creates only one invoice."

Use this after you understand and can demonstrate each claim. Explain which parts you changed and validated yourself.

## Walk through one order

1. Staff chooses a customer and product quantities.
2. The browser generates a request key and preserves it if a response is lost.
3. The API authenticates the user, validates the request, checks replay history, and looks up the customer.
4. Conditional stock updates reserve each product only if enough units remain available.
5. The order snapshots product names/prices and calculates the total on the server.
6. The API saves the order, its items, a billing job and an audit event atomically.
7. The worker claims a due job using a time-limited lease and random token.
8. It sends a billing HTTP request using the job ID as the invoice key.
9. Billing either creates an invoice or returns the previous invoice for that exact request.
10. The worker updates the job and order together. Staff can now fulfil the order.

## Questions worth preparing

| Question | Answer |
| --- | --- |
| Why not call billing inside the stock transaction? | It would hold stock locks while waiting on a network service and create a distributed commit problem. The outbox separates the local commit from delivery. |
| What if the app crashes after saving the order? | The billing job was saved in the same transaction. A worker can find it after restart. |
| What if two customers buy the last units? | Conditional stock updates are checked by the database, and only a successful update reserves stock. The concurrency test verifies that one conflicting order is rejected. |
| What if the billing response disappears? | The worker retries with the same key. Billing returns the persisted invoice. |
| What if the key is reused with different items? | A stored payload hash detects the mismatch and returns HTTP 409. |
| What if the worker crashes while processing? | The processing lease expires. Another worker may reclaim it. |
| What if the old worker returns after takeover? | Its lease token no longer matches, so its result is ignored. The invoice key still prevents duplicate billing. |
| Is this exactly-once delivery? | No. Delivery is at least once; the billing operation is idempotent. |
| Why store prices in order items? | An old order must retain the price agreed at purchase time. |
| Why use integer paise? | Integer arithmetic avoids floating-point rounding errors in monetary totals. |
| Why keep reserved stock separate? | On-hand units can still be in the warehouse while committed to orders. Available stock excludes those reservations. |
| What can staff do? | Create customers/orders, read workspace information, and fulfil invoiced orders. Catalogue changes, inventory adjustments and manual retries require admin permission. |
| Why keep billing separate? | To simulate a genuine system boundary with independent persistence and partial failures. |

## Demo script

1. Open Overview and explain that metrics come from persisted records.
2. Create an order and show reserved stock increasing.
3. Open Integrations and show the successful invoice.
4. Arm the "lost response" scenario and create a second order.
5. Inspect the retrying job and its latest error.
6. Wait for automatic recovery, or use Retry to make the job due.
7. Show that the same invoice ID is returned and lifetime attempts increased.
8. Fulfil the order and show both on-hand and reserved counts decrease.
9. Sign in as staff and explain server-side restrictions.
10. Show the concurrency and lost-response tests.

## Resume bullets

- Built an order and inventory platform using React, FastAPI and PostgreSQL, with role-based access, transactional stock reservation, and integration with a separate simulated billing API.
- Implemented a transactional outbox, persistent idempotency keys, leased background jobs, exponential retries and audit history to recover failed billing synchronisations without duplicate invoices.

Do not invent throughput, latency, user counts or percentage improvements. If you benchmark later, record the environment, workload, methodology and result.
