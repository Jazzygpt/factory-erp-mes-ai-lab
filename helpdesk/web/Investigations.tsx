import { useState } from 'react'
import type { Investigation } from '../shared/types.ts'
import { api, useAction, useData } from './api.ts'
import { Linked } from './Linked.tsx'

const when = (iso: string) => new Date(iso).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })
const sentence = (code: string) => { const s = code.replaceAll('_', ' ').toLowerCase(); return s[0]!.toUpperCase() + s.slice(1) }
const WRITER = { CLAUDE: 'Suggested by Claude', SAMPLE: 'Invented example' }

export function Investigations() {
  const { data, error, reload } = useData<Investigation[]>('investigations', 5)
  return (
    <section>
      <h2>Investigations</h2>
      <p className="measure">These are suggested causes, not confirmed ones. Approving records your decision. It does not post to ERP or change stock.</p>
      {error && <p role="alert" className="error">{error}</p>}
      {data?.length === 0 && <p>Nothing has been investigated yet.</p>}
      {data?.map((i) => <Card key={i.id} item={i} reload={reload} />)}
    </section>
  )
}

function Card({ item: i, reload }: { item: Investigation; reload: () => Promise<void> }) {
  const [name, setName] = useState('')
  const { busy, error, run } = useAction()
  const p = i.proposal
  const decide = (approve: boolean) => run(async () => { await api(`proposals/${p.id}/decision`, { approve, name }); await reload() })
  const state = p.status === 'WAITING' ? 'Waiting for a person' : `${sentence(p.status)} by ${p.decidedBy}, ${when(p.decidedAt!)}`
  return (
    <article className={p.status === 'WAITING' ? 'problem' : 'done'}>
      <div className="order-top"><div><h3>{i.aboutId}</h3><p className="quiet">{WRITER[i.suggestedBy]}, {when(i.createdAt)}</p></div><span className="state">{state}</span></div>
      <p className="headline">Suggested cause: {sentence(i.suggestedCause)}</p>
      <p>{i.reasoning}</p>
      <p className="action"><strong>Proposed action:</strong> {p.action}</p>
      {p.status === 'WAITING' && (
        <>
          <label htmlFor={`who-${i.id}`}>Your name</label>
          <div className="row">
            <input id={`who-${i.id}`} value={name} onChange={(e) => setName(e.target.value)} maxLength={60} />
            <button disabled={busy} onClick={() => decide(true)}>Approve</button>
            <button disabled={busy} className="second" onClick={() => decide(false)}>Reject</button>
          </div>
        </>
      )}
      {error && <p role="alert" className="error">{error}</p>}
      <details><summary>Facts used</summary><pre className="facts">{JSON.stringify(i.evidence, null, 2)}</pre></details>
      <Linked type="investigation" id={i.id} />
    </article>
  )
}
