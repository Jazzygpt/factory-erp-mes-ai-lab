// Adds the help desk tables. Needs the database owner's sign-in, which the app itself never gets.
import { readFile } from 'node:fs/promises'
import pg from 'pg'
import { modelFile } from './objects.ts'

export async function setup(ownerUrl: string, appPassword: string, sample: boolean): Promise<void> {
  const sql = (name: string) => readFile(new URL(`../sql/${name}`, import.meta.url), 'utf8')
  const db = new pg.Client({ connectionString: ownerUrl })
  await db.connect()
  try {
    if (sample) {
      const real = await db.query("SELECT 1 FROM work_orders WHERE work_order_id NOT LIKE 'SAMPLE-%' LIMIT 1")
      if (real.rowCount) throw new Error('This database has real work orders. Sample data was not loaded.')
    }
    await db.query(await sql('005_helpdesk.sql'))
    await db.query(await readFile(modelFile('shared_objects.sql'), 'utf8'))
    await db.query(`ALTER ROLE helpdesk_app PASSWORD ${pg.escapeLiteral(appPassword)}`)
    if (sample) await db.query(await sql('sample_data.sql'))
  } finally {
    await db.end()
  }
}

if (import.meta.main) {
  const { OWNER_DATABASE_URL, HELPDESK_DB_PASSWORD, SAMPLE_DATA } = process.env
  if (!OWNER_DATABASE_URL || !HELPDESK_DB_PASSWORD) throw new Error('Set OWNER_DATABASE_URL and HELPDESK_DB_PASSWORD')
  await setup(OWNER_DATABASE_URL, HELPDESK_DB_PASSWORD, SAMPLE_DATA === 'yes')
  console.log(SAMPLE_DATA === 'yes' ? 'Help desk tables and sample data are ready' : 'Help desk tables are ready')
}
