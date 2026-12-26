import { useEffect, useState } from 'react'
import { Ask } from './Ask.tsx'
import { Drafts } from './Drafts.tsx'
import { Investigations } from './Investigations.tsx'
import { Orders } from './Orders.tsx'
import { SupportScreen } from './Support.tsx'

const TABS = { orders: 'Orders', ask: 'Ask', handover: 'Handover', suppliers: 'Suppliers', investigations: 'Investigations', support: 'Repeated questions' } as const
type Tab = keyof typeof TABS
const current = (): Tab => { const h = location.hash.slice(1); return h in TABS ? (h as Tab) : 'orders' }

export function App() {
  const [tab, setTab] = useState<Tab>(current)
  useEffect(() => {
    const change = () => setTab(current())
    addEventListener('hashchange', change)
    return () => removeEventListener('hashchange', change)
  }, [])
  return (
    <>
      <header>
        <h1>Factory help desk</h1>
        <nav aria-label="Screens">
          {(Object.keys(TABS) as Tab[]).map((t) => <a key={t} href={`#${t}`} aria-current={t === tab ? 'page' : undefined}>{TABS[t]}</a>)}
        </nav>
      </header>
      <main>
        {tab === 'orders' && <Orders />}
        {tab === 'ask' && <Ask />}
        {tab === 'handover' && <Drafts key="h" kind="HANDOVER" />}
        {tab === 'suppliers' && <Drafts key="s" kind="SUPPLIER" />}
        {tab === 'investigations' && <Investigations />}
        {tab === 'support' && <SupportScreen />}
      </main>
    </>
  )
}
