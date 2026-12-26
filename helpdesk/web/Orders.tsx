import type { Order } from '../shared/types.ts'
import { useData } from './api.ts'
import { Linked } from './Linked.tsx'

const tone = (o: Order) => (o.finished ? 'done' : o.problems.length ? 'problem' : 'good')
const label = (o: Order) => (o.finished ? 'Finished' : o.problems.length ? `${o.problems.length} to check` : 'On track')

export function Orders() {
  const { data, error } = useData<Order[]>('orders')
  return (
    <section>
      <h2>Work orders</h2>
      {error && <p role="alert" className="error">{error}</p>}
      {!data && !error && <p>Loading orders</p>}
      {data?.length === 0 && <p>There are no work orders in the MES.</p>}
      {data?.map((o) => (
        <article key={o.id} className={`order ${tone(o)}`}>
          <div className="order-top">
            <div><h3>{o.id}</h3><p className="quiet">{o.product}, {o.machine}</p></div>
            <span className="state">{label(o)}</span>
          </div>
          <progress max={100} value={o.percentDone} aria-label={`${o.id} progress`}>{o.percentDone}%</progress>
          <p className="headline">{o.headline}</p>
          {o.problems.length > 0 && (
            <ul className="problems">{o.problems.map((p) => <li key={p.text}><strong>{p.text}</strong> {p.action}</li>)}</ul>
          )}
          <Linked type="work_order" id={o.id} />
        </article>
      ))}
    </section>
  )
}
