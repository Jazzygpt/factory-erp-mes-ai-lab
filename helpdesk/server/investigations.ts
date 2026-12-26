import type { Investigation } from '../shared/types.ts'
import type { Db } from './db.ts'
import { Refused } from './drafts.ts'

/** Suggestions the AI saved, waiting ones first. */
export async function listInvestigations(db: Db): Promise<Investigation[]> {
  const { rows } = await db.query<Investigation>(
    `SELECT i.id, i.about_type AS "aboutType", i.about_id AS "aboutId", i.suggested_cause AS "suggestedCause", i.reasoning,
            i.suggested_by AS "suggestedBy", i.created_at AS "createdAt", i.evidence,
            jsonb_build_object('id', p.id, 'action', p.action, 'status', p.status, 'decidedBy', p.decided_by, 'decidedAt', p.decided_at) AS proposal
     FROM shared.investigation i JOIN shared.proposal p ON p.investigation_id = i.id
     ORDER BY p.status <> 'WAITING', i.created_at DESC, i.id::bigint DESC LIMIT 50`)
  return rows
}

/** Records a person's decision and nothing else: it does not post to ERP, change stock or start a machine. */
export async function decideProposal(db: Db, id: number, approve: boolean, name: string): Promise<void> {
  const { rowCount } = await db.query(
    `UPDATE shared.proposals SET status = $2, decided_by = $3, decided_at = now() WHERE proposal_id = $1 AND status = 'WAITING'`,
    [id, approve ? 'APPROVED' : 'REJECTED', name])
  if (!rowCount) throw new Refused('This proposal has already been decided')
}
