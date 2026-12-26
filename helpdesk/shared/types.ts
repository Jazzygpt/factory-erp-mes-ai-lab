// Shapes shared by the server and the screens.
export type Problem = { code: 'MACHINE_STOPPED' | 'NO_SIGNAL' | 'MATERIAL_LATE' | 'HIGH_REJECTS' | 'OVER_TARGET' | 'ERP_BEHIND'; text: string; action: string }

export type Order = {
  id: string; product: string; machine: string; finished: boolean
  target: number; good: number; rejected: number; remaining: number; percentDone: number; rejectPercent: number
  postedToErp: number
  machineStatus: string | null; minutesSinceSignal: number | null
  partsPerHour: number | null; hoursLeft: number | null
  problems: Problem[]; headline: string
}

export type SupplierOrder = {
  po: string; supplier: string; item: string; orderId: string | null
  ordered: number; received: number; missing: number; due: string; daysLate: number
}

export type Draft = {
  id: number; kind: 'HANDOVER' | 'SUPPLIER'; ref: string; writtenBy: 'RULES' | 'CLAUDE'
  body: string; finalBody: string | null; status: 'WAITING' | 'APPROVED' | 'REJECTED'
  createdAt: string; decidedBy: string | null; decidedAt: string | null; facts: unknown
}

export type Answer = {
  outcome: 'LIVE_DATA' | 'GUIDE' | 'NEEDS_PERSON'; topic: string; text: string
  evidence: { label: string; value: string }[]; orderId: string | null
}

export type QuestionGroup = { id: number; title: string; asked: number; lastAsked: string | null; guide: string | null; guideBy: string | null }
export type Support = { asked: number; withoutPerson: number; needPerson: number; groups: QuestionGroup[] }

export type ObjectLink = { link: string; type: string; id: string }
export type SharedObject = {
  type: string; id: string; record: Record<string, unknown>
  about: { meaning: string; comes_from: string; state: string }
  linksTo: ObjectLink[]; linkedFrom: ObjectLink[]
}

export type Investigation = {
  id: string; aboutType: string; aboutId: string; suggestedCause: string; reasoning: string; suggestedBy: 'CLAUDE' | 'SAMPLE'
  createdAt: string; evidence: unknown
  proposal: { id: string; action: string; status: 'WAITING' | 'APPROVED' | 'REJECTED'; decidedBy: string | null; decidedAt: string | null }
}
