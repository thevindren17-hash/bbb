import { Connector, IpAddressTypes } from "@google-cloud/cloud-sql-connector";
import { Pool } from "pg";

// Cloud SQL connection pool, using the Cloud SQL Node.js Connector so the
// dashboard never needs a manually-managed proxy process or a public IP -
// same approach as db_client.py on the Python side. Replaces
// lib/supabase/server.ts and lib/supabase/admin.ts.

let pool: Pool | null | undefined;
let connector: Connector | undefined;

async function buildPool(): Promise<Pool | null> {
  const instanceConnectionName = process.env.INSTANCE_CONNECTION_NAME;
  const dbUser = process.env.DB_USER ?? "app_user";
  const dbPassword = process.env.DB_PASSWORD;
  const dbName = process.env.DB_NAME ?? "smg_hr";

  if (!instanceConnectionName || !dbPassword) return null;

  connector = new Connector();

  // PUBLIC for ad-hoc local/Cloud Shell dev (set DB_IP_TYPE=PUBLIC and
  // temporarily re-enable the instance's public IP). PRIVATE in production
  // (Cloud Run, via the VPC connector) - the default.
  const ipType =
    process.env.DB_IP_TYPE === "PUBLIC" ? IpAddressTypes.PUBLIC : IpAddressTypes.PRIVATE;

  const clientOpts = await connector.getOptions({
    instanceConnectionName,
    ipType,
  });

  return new Pool({
    ...clientOpts,
    user: dbUser,
    password: dbPassword,
    database: dbName,
    max: 5,
  });
}

// Returns a shared pg Pool backed by the Cloud SQL Connector, or null if
// DB env vars aren't configured.
export async function getPool(): Promise<Pool | null> {
  if (pool !== undefined) return pool;
  try {
    pool = await buildPool();
  } catch (err) {
    console.error("Failed to create Cloud SQL connection pool:", err);
    pool = null;
  }
  return pool;
}
