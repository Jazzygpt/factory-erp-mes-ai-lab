import type { Order, Problem } from '../shared/types.ts'
import type { Db } from './db.ts'
import { supplierOrders } from './suppliers.ts'

const NO_SIGNAL_MINUTES = 15
const HIGH_REJECT_PERCENT = 5
const RATE_HOURS = 4

export type OrderFacts = {
  id: string; product: string; machine: string; dbStatus: string; target: number; good: number; rejected: number; postedToErp: number
  machineStatus: string | null; minutesSinceSignal: number | null; partsPerHour: number | null
  lateMaterial: { po: string; item: string; missing: number; daysLate: number }[]
}

const round1 = (n: number) => Math.round(n * 10) / 10
export const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? '' : 's'}`

/** Turns raw counts into a status a person can act on. No database and no AI, so it is easy to test. */
export function judge(f: OrderFacts): Order {
  const finished = f.dbStatus === 'COMPLETED'
  const remaining = Math.max(0, f.target - f.good)
  const made = f.good + f.rejected
  const rejectPercent = made ? round1((f.rejected / made) * 100) : 0
  const problems: Problem[] = []

  if (!finished) {
    const quiet = f.minutesSinceSignal === null || f.minutesSinceSignal > NO_SIGNAL_MINUTES
    if (quiet) {
      problems.push({
        code: 'NO_SIGNAL',
        text: f.minutesSinceSignal === null ? `No signal has been received from ${f.machine}.` : `${f.machine} last sent a signal ${plural(f.minutesSinceSignal, 'minute')} ago.`,
        action: 'Check the machine and its connection. These counts may be old.',
      })
    } else if (f.machineStatus !== 'RUNNING') {
      problems.push({ code: 'MACHINE_STOPPED', text: `${f.machine} is not running (${f.machineStatus ?? 'state unknown'}).`, action: 'Find out why it stopped.' })
    }
    for (const m of f.lateMaterial)
      problems.push({ code: 'MATERIAL_LATE', text: `${m.missing} x ${m.item} on ${m.po} ${m.missing === 1 ? 'is' : 'are'} ${plural(m.daysLate, 'day')} late.`, action: 'Chase the supplier.' })
    if (f.good > f.target) problems.push({ code: 'OVER_TARGET', text: `${f.good - f.target} more good parts than ordered.`, action: 'Check whether the machine should have moved to another order.' })
  }
  if (rejectPercent >= HIGH_REJECT_PERCENT) problems.push({ code: 'HIGH_REJECTS', text: `${rejectPercent}% of parts are rejected.`, action: 'Ask quality to check the last parts made.' })
  if (f.postedToErp < f.good * 0.9) problems.push({ code: 'ERP_BEHIND', text: `ERP shows ${f.postedToErp} of ${f.good} good parts.`, action: 'Post the missing batches, or find out why they were not posted.' })

  const running = !finished && f.machineStatus === 'RUNNING' && !problems.some((p) => p.code === 'NO_SIGNAL')
  const hoursLeft = running && remaining > 0 && f.partsPerHour ? round1(remaining / f.partsPerHour) : null

  let headline: string
  if (finished) headline = `Finished: ${f.good} good parts.`
  else if (remaining === 0) headline = `Target reached: ${f.good} of ${f.target}.`
  else if (hoursLeft !== null) headline = `${f.good} of ${f.target} made. About ${hoursLeft} running hours left at the current pace.`
  else headline = `${f.good} of ${f.target} made. No finish time, because the machine is not running.`

  return {
    id: f.id, product: f.product, machine: f.machine, finished, target: f.target, good: f.good, rejected: f.rejected, remaining,
    percentDone: Math.min(100, Math.floor((f.good / f.target) * 100)), rejectPercent, postedToErp: f.postedToErp,
    machineStatus: f.machineStatus, minutesSinceSignal: f.minutesSinceSignal,
    partsPerHour: f.partsPerHour === null ? null : Math.round(f.partsPerHour), hoursLeft, problems, headline,
  }
}

/** Reads the shared list (model/objects.json) and judges every order. Orders with problems come first. */
export async function listOrders(db: Db): Promise<Order[]> {
  const { rows } = await db.query<Omit<OrderFacts, 'lateMaterial'>>(
    `WITH steps AS (
       -- Counters can reset, so only count upward steps.
       SELECT machine_id, sample_time, greatest(good_parts - lag(good_parts) OVER (PARTITION BY machine_id ORDER BY sample_time), 0) AS made
       FROM machine_samples WHERE sample_time > now() - make_interval(hours => $1)
     ), pace AS (
       SELECT machine_id, sum(made)::float8 / nullif(extract(epoch FROM max(sample_time) - min(sample_time)) / 3600, 0) AS per_hour
       FROM steps GROUP BY machine_id HAVING max(sample_time) - min(sample_time) >= interval '30 minutes'
     )
     SELECT w.id, w.product, w.machine_id AS machine, w.status AS "dbStatus", w.target_quantity AS target,
            w.good_quantity AS good, w.rejected_quantity AS rejected, w.erp_manufactured_baseline + w.posted_quantity AS "postedToErp",
            m.status AS "machineStatus", floor(extract(epoch FROM now() - m.last_signal_at) / 60)::int AS "minutesSinceSignal",
            pace.per_hour AS "partsPerHour"
     FROM shared.work_order w
     LEFT JOIN shared.machine m ON m.active_work_order_id = w.id
     LEFT JOIN pace ON pace.machine_id = m.id
     ORDER BY w.created_at DESC`, [RATE_HOURS])
  const late = (await supplierOrders(db)).filter((s) => s.daysLate > 0)
  return rows
    .map((r) => judge({ ...r, lateMaterial: late.filter((s) => s.orderId === r.id) }))
    .sort((a, b) => Number(a.finished) - Number(b.finished) || b.problems.length - a.problems.length)
}
