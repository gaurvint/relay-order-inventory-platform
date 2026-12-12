// Optional local PostgreSQL runner. Docker Compose is the standard setup.
import EmbeddedPostgres from "embedded-postgres";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const databaseDir = path.join(root, "data", "postgres");
const pg = new EmbeddedPostgres({
  databaseDir, user: "relay", password: "relay-local-only", port: 55432,
  persistent: true, createPostgresUser: false,
  initdbFlags: ["--encoding=UTF8", "--locale=C"],
  postgresFlags: ["-h", "127.0.0.1"],
  onLog: message => { if (String(message).includes("ready to accept")) console.log("PostgreSQL ready on 127.0.0.1:55432"); },
  onError: message => console.error(String(message)),
});
let stopping = false;
async function stop() {
  if (stopping) return;
  stopping = true;
  await pg.stop();
  process.exit(0);
}
process.on("SIGINT", () => void stop());
process.on("SIGTERM", () => void stop());
process.stdin.on("data", data => { if (String(data).trim() === "stop") void stop(); });
process.stdin.resume();
if (!fs.existsSync(path.join(databaseDir, "PG_VERSION"))) await pg.initialise();
await pg.start();
const client = pg.getPgClient();
await client.connect();
for (const name of ["relay_orders", "relay_billing", "relay_test"]) {
  const { rows } = await client.query("SELECT 1 FROM pg_database WHERE datname = $1", [name]);
  if (!rows.length) await client.query('CREATE DATABASE "' + name + '"');
}
await client.end();
console.log("Local databases ready: relay_orders, relay_billing, relay_test.");
console.log("Leave this terminal running. Ctrl+C stops PostgreSQL and preserves data.");
setInterval(() => {}, 60_000);
