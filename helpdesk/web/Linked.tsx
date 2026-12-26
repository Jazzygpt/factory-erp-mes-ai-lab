import { useState } from 'react'
import type { ObjectLink, SharedObject } from '../shared/types.ts'
import { useData } from './api.ts'

const words = (s: string) => s.replaceAll('_', ' ')

/** Everything the shared list links to this record. It is loaded only when opened. */
export function Linked({ type, id }: { type: string; id: string }) {
  const [open, setOpen] = useState(false)
  return (
    <details onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary>Linked records</summary>
      {open && <Links type={type} id={id} />}
    </details>
  )
}

function Links({ type, id }: { type: string; id: string }) {
  const { data, error } = useData<SharedObject>(`objects/${type}/${encodeURIComponent(id)}`, 60)
  if (error) return <p role="alert" className="error">{error}</p>
  if (!data) return <p>Loading</p>
  const line = (l: ObjectLink, text: string) => <li key={`${text}${l.type}${l.id}`}><strong>{l.id}</strong> <span className="quiet">{text}</span></li>
  return (
    <ul className="links">
      {data.linksTo.map((l) => line(l, `${words(l.type)} (${words(l.link)})`))}
      {data.linkedFrom.map((l) => line(l, `${words(l.type)} (${words(l.link)})`))}
    </ul>
  )
}
