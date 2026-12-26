import type { FastifyInstance } from 'fastify'
import { afterEach, beforeEach, expect, test } from 'vitest'
import type { Draft, Investigation, Order, SharedObject, Support } from '../shared/types.ts'
import { buildApp } from '../server/app.ts'
import type { Db } from '../server/db.ts'
import { freshDb } from './setup-db.ts'

let db: Db
let app: FastifyInstance
beforeEach(async () => { db = await freshDb(); app = buildApp(db) })
afterEach(async () => { await app.close(); await db.end() })

const get = async <T>(url: string) => (await app.inject(url)).json<T>()
const post = async (url: string, payload: object) => { const r = await app.inject({ method: 'POST', url, payload }); return { status: r.statusCode, body: r.json() } }

test('orders match the sample factory', async () => {
  const orders = await get<Order[]>('/api/orders')
  const problems = Object.fromEntries(orders.map((o) => [o.id, o.problems.map((p) => p.code)]))
  expect(problems).toEqual({
    'SAMPLE-WO-101': [], 'SAMPLE-WO-102': ['MACHINE_STOPPED', 'MATERIAL_LATE', 'ERP_BEHIND'], 'SAMPLE-WO-103': ['HIGH_REJECTS'], 'SAMPLE-WO-104': [],
  })
  const first = orders.find((o) => o.id === 'SAMPLE-WO-101')!
  expect([first.good, first.partsPerHour, first.hoursLeft]).toEqual([1000, 75, 2.7])
})

test('a repeated question stops needing a person once a guide is published', async () => {
  const question = { text: 'how can I record the scrap' }
  expect((await post('/api/questions', question)).body.outcome).toBe('NEEDS_PERSON')
  const before = await get<Support>('/api/support')
  expect(before.groups[0]).toMatchObject({ title: 'How do I record scrap?', asked: 4 })
  await post(`/api/question-groups/${before.groups[0]!.id}/guide`, { name: 'Jazz', guide: 'Press Scrap on the machine screen.' })
  expect((await post('/api/questions', question)).body).toMatchObject({ outcome: 'GUIDE', text: 'Press Scrap on the machine screen.' })
})

test('questions are answered from live data', async () => {
  expect((await post('/api/questions', { text: 'Has the material arrived for 102?' })).body.text).toContain('300 of 500 x Steel blank 2 mm still to come')
  expect((await post('/api/questions', { text: 'why is the machine stopped on 102' })).body.text).toContain('PRESS-02 is not running')
  expect((await post('/api/questions', { text: 'Where is my order?' })).body.outcome).toBe('NEEDS_PERSON')
})

test('a draft with an invented number is refused, and a correct one is saved', async () => {
  const pack = (await post('/api/fact-packs', { kind: 'SUPPLIER', po: 'SAMPLE-PO-501' })).body
  const bad = await post('/api/drafts', { factPackId: pack.id, body: 'We need 300 blanks or we will charge 9999 pounds.' })
  expect(bad).toMatchObject({ status: 409, body: { error: expect.stringContaining('9999') } })
  expect((await post('/api/drafts', { factPackId: pack.id, body: 'We are waiting for 300 blanks.' })).status).toBe(200)
  expect((await get<Draft[]>('/api/drafts')).map((d) => d.writtenBy)).toEqual(['CLAUDE'])
})

test('drafts written by rules pass the same number check', async () => {
  for (const request of [{ kind: 'HANDOVER' }, { kind: 'SUPPLIER', po: 'SAMPLE-PO-501' }, { kind: 'SUPPLIER', po: 'SAMPLE-PO-502' }])
    expect((await post('/api/drafts/by-rules', request)).status).toBe(200)
  const handover = (await get<Draft[]>('/api/drafts')).find((d) => d.kind === 'HANDOVER')!
  expect(handover.body).toContain('WELD-01: 182 good, 18 rejected, 1 stop (25 min).')
})

test('approval needs a name, happens once, and keeps the original text', async () => {
  const { id } = (await post('/api/drafts/by-rules', { kind: 'HANDOVER' })).body
  expect((await post(`/api/drafts/${id}/decision`, { approve: true, name: ' ' })).status).toBe(400)
  expect((await post(`/api/drafts/${id}/decision`, { approve: true, name: 'Jazz', finalBody: 'Edited' })).status).toBe(200)
  expect((await post(`/api/drafts/${id}/decision`, { approve: false, name: 'Jazz' })).status).toBe(409)
  const draft = (await get<Draft[]>('/api/drafts'))[0]!
  expect(draft).toMatchObject({ status: 'APPROVED', finalBody: 'Edited', decidedBy: 'Jazz' })
  expect(draft.body).toContain('Shift handover')
})

test('the database refuses what the app should never do', async () => {
  await expect(db.query("UPDATE work_orders SET target_quantity = 1")).rejects.toThrow(/permission denied/)
  await expect(db.query('DELETE FROM machine_samples')).rejects.toThrow(/permission denied/)
  await expect(db.query('DELETE FROM helpdesk.drafts')).rejects.toThrow(/permission denied/)
  const { id } = (await post('/api/drafts/by-rules', { kind: 'HANDOVER' })).body
  await expect(db.query("UPDATE helpdesk.drafts SET body = 'changed' WHERE id = $1", [id])).rejects.toThrow(/cannot be changed/)
})

test('the help desk reads the same shared list as the AI tools', async () => {
  const model = await get<{ objects: Record<string, unknown> }>('/api/objects')
  expect(Object.keys(model.objects)).toEqual(expect.arrayContaining(['work_order', 'batch', 'serial', 'machine', 'stock', 'investigation', 'proposal']))
  const order = await get<SharedObject>('/api/objects/work_order/SAMPLE-WO-102')
  expect(order.record).toMatchObject({ target_quantity: 800, batch_quantity: 310 })
  expect(order.linksTo).toEqual([{ link: 'has_batch', type: 'batch', id: 'SAMPLE-B-2' }, { link: 'runs_on', type: 'machine', id: 'PRESS-02' }])
  expect(order.linkedFrom).toEqual([{ link: 'about', type: 'investigation', id: '1' }])
  expect((await app.inject('/api/objects/work_order/NOPE')).statusCode).toBe(409)
  expect((await app.inject('/api/objects/pg_user/x')).statusCode).toBe(409)
})

test('only a named person decides a proposal, and only once', async () => {
  expect((await post('/api/proposals/1/decision', { approve: true, name: '' })).status).toBe(400)
  expect((await post('/api/proposals/1/decision', { approve: true, name: 'Jazz' })).status).toBe(200)
  expect((await post('/api/proposals/1/decision', { approve: false, name: 'Jazz' })).status).toBe(409)
  expect((await get<Investigation[]>('/api/investigations'))[0]!.proposal).toMatchObject({ status: 'APPROVED', decidedBy: 'Jazz' })
  await expect(db.query("INSERT INTO shared.investigations (about_type, about_id, suggested_cause, reasoning, evidence, suggested_by) VALUES ('work_order','x','x','x','{}','CLAUDE')")).rejects.toThrow(/permission denied/)
  await expect(db.query("UPDATE shared.proposals SET action = 'changed'")).rejects.toThrow(/permission denied/)
})

test('approving a proposal changes nothing in the MES', async () => {
  const all = async () => (await db.query('SELECT (SELECT json_agg(b ORDER BY batch_id) FROM erp_production_batches b) AS b, (SELECT json_agg(w ORDER BY work_order_id) FROM work_orders w) AS w')).rows
  const before = await all()
  await post('/api/proposals/1/decision', { approve: true, name: 'Jazz' })
  expect(await all()).toEqual(before)
})
