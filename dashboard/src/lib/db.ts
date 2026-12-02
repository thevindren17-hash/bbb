import { Pool } from "pg";

// Cloud SQL connection pool. Connects to a Cloud SQL Auth Proxy process
// listening on localhost (started by docker-entrypoint.sh in containers,
// or run manually alongside `npm run dev` for local testing), rather than
// using @google-cloud/cloud-sql-connector in-process. That connector
// library's custom socket (a `stream` callback, not plain host:port) got
// silently broken once Next.js's server bundler touched it - true with
// `output: "standalone"`'s file tracing AND with the full node_modules
// tree, across both dev and every Docker variant tried. Talking to a
// separate proxy process over a completely ordinary TCP connection
// sidesteps that class of bug entirely - pg (already proven solid) is the
// only thing left to trust.

let pool: Pool | null | undefined;

export async function getPool(): Promise<Pool | null> {
  if (pool !== undefined) return pool;

  const dbUser = process.env.DB_USER ?? "app_user";
  const dbPassword = process.env.DB_PASSWORD;
  const dbName = process.env.DB_NAME ?? "smg_hr";
  const dbHost = process.env.DB_HOST ?? "127.0.0.1";
  const dbPort = Number(process.env.DB_PROXY_PORT ?? "5432");

  if (!dbPassword) {
    pool = null;
    return pool;
  }

  try {
    pool = new Pool({ host: dbHost, port: dbPort, user: dbUser, password: dbPassword, database: dbName, max: 5 });
  } catch (err) {
    console.error("Failed to create Cloud SQL connection pool:", err);
    pool = null;
  }
  return pool;
}
