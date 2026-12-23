import { Pool } from "pg";

let pool: Pool | null = null;

export function getPool(): Pool {
  if (pool) return pool;
  const connectionString =
    process.env.DATABASE_URL ?? "postgres://starfound:starfound@localhost:5432/starfound";
  pool = new Pool({ connectionString, max: 10 });
  return pool;
}

export async function closePool(): Promise<void> {
  if (pool) {
    await pool.end();
    pool = null;
  }
}

/** True when DATABASE_URL is set or a local postgres is expected. */
export function isDbConfigured(): boolean {
  return Boolean(process.env.DATABASE_URL);
}
