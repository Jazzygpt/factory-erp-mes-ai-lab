import { readFileSync } from 'node:fs'
import type { ObjectLink, SharedObject } from '../shared/types.ts'
import type { Db } from './db.ts'
import { Refused } from './drafts.ts'

type Model = { about: string; rules: string[]; objects: Record<string, SharedObject['about']>; links: { from: string; link: string; to: string; meaning: string }[] }

/** The model folder sits beside the helpdesk folder in the repository, and at /model in the container. */
export const modelFile = (name: string) => new URL(`../../model/${name}`, import.meta.url)
export const MODEL: Model = JSON.parse(readFileSync(modelFile('objects.json'), 'utf8'))

/** One object and everything it links to. The type must be on the shared list, so it is safe to use as a view name. */
export async function getObject(db: Db, type: string, id: string): Promise<SharedObject> {
  if (!Object.hasOwn(MODEL.objects, type)) throw new Refused('Unknown kind of object')
  const { rows } = await db.query<{ record: Record<string, unknown> }>(`SELECT to_jsonb(v) AS record FROM shared.${type} v WHERE id = $1`, [id])
  if (!rows[0]) throw new Refused(`There is no ${type.replace('_', ' ')} ${id}`)
  const links = (mine: 'from' | 'to', other: 'from' | 'to') => db.query<ObjectLink>(
    `SELECT link, ${other}_type AS type, ${other}_id AS id FROM shared.link WHERE ${mine}_type = $1 AND ${mine}_id = $2 ORDER BY link, id LIMIT 200`, [type, id])
  const [to, from] = [await links('from', 'to'), await links('to', 'from')]
  return { type, id, record: rows[0].record, about: MODEL.objects[type]!, linksTo: to.rows, linkedFrom: from.rows }
}
