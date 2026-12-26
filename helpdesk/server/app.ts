import { existsSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import fastifyStatic from '@fastify/static'
import Fastify, { type FastifyInstance } from 'fastify'
import { z } from 'zod'
import type { Db } from './db.ts'
import { collectFacts, decide, listDrafts, Refused, saveDraft, writeByRules } from './drafts.ts'
import { decideProposal, listInvestigations } from './investigations.ts'
import { getObject, MODEL } from './objects.ts'
import { listOrders } from './orders.ts'
import { ask, publishGuide, support } from './questions.ts'
import { supplierOrders } from './suppliers.ts'

const name = z.string().trim().min(1, 'Type your name first').max(60)
const id = z.object({ id: z.coerce.number().int().positive() })
const factRequest = z.object({ kind: z.enum(['HANDOVER', 'SUPPLIER']), po: z.string().max(100).optional() })

export function buildApp(db: Db, logger = false): FastifyInstance {
  const app = Fastify({ logger, bodyLimit: 64 * 1024 })

  app.setErrorHandler((error, request, reply) => {
    if (error instanceof z.ZodError) return reply.code(400).send({ error: error.issues[0]?.message ?? 'Invalid request' })
    if (error instanceof Refused) return reply.code(409).send({ error: error.message })
    const status = (error as { statusCode?: number }).statusCode
    if (status && status < 500) return reply.code(status).send({ error: (error as Error).message })
    request.log.error(error)
    return reply.code(500).send({ error: 'Something went wrong. Check the server log' })
  })

  app.get('/api/health', async () => { await db.query('SELECT 1'); return { ok: true } })
  app.get('/api/orders', () => listOrders(db))
  app.get('/api/supplier-orders', () => supplierOrders(db))
  app.get('/api/support', () => support(db))
  app.get('/api/drafts', () => listDrafts(db))

  // The shared list. The AI tools of the lab read the same definition and the same views.
  app.get('/api/objects', async () => MODEL)
  app.get('/api/objects/:type/:id', (r) => {
    const q = z.object({ type: z.string().max(40), id: z.string().max(100) }).parse(r.params)
    return getObject(db, q.type, q.id)
  })
  app.get('/api/investigations', () => listInvestigations(db))
  app.post('/api/proposals/:id/decision', async (r) => {
    const q = z.object({ approve: z.boolean(), name }).parse(r.body)
    await decideProposal(db, id.parse(r.params).id, q.approve, q.name)
    return { ok: true }
  })

  app.post('/api/questions', (r) => ask(db, z.object({ text: z.string().trim().min(3, 'Type a question').max(300) }).parse(r.body).text))

  // Claude uses these two: collect the facts, then hand in a draft written from them.
  app.post('/api/fact-packs', (r) => { const q = factRequest.parse(r.body); return collectFacts(db, q.kind, q.po) })
  app.post('/api/drafts', async (r) => {
    const q = z.object({ factPackId: z.uuid(), body: z.string().trim().min(1).max(6000) }).parse(r.body)
    return { id: await saveDraft(db, q.factPackId, 'CLAUDE', q.body) }
  })
  app.post('/api/drafts/by-rules', async (r) => {
    const q = factRequest.parse(r.body)
    const pack = await collectFacts(db, q.kind, q.po)
    return { id: await saveDraft(db, pack.id, 'RULES', writeByRules(pack)) }
  })
  app.post('/api/drafts/:id/decision', async (r) => {
    const q = z.object({ approve: z.boolean(), name, finalBody: z.string().trim().min(1, 'The text is empty').max(6000).optional() }).parse(r.body)
    await decide(db, id.parse(r.params).id, q.approve, q.name, q.finalBody)
    return { ok: true }
  })
  app.post('/api/question-groups/:id/guide', async (r) => {
    const q = z.object({ name, guide: z.string().trim().min(10, 'Write at least one full sentence').max(3000) }).parse(r.body)
    await publishGuide(db, id.parse(r.params).id, q.guide, q.name)
    return { ok: true }
  })

  const screens = fileURLToPath(new URL('../dist', import.meta.url))
  if (existsSync(screens)) app.register(fastifyStatic, { root: screens })
  return app
}
