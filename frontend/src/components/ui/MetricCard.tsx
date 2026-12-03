import type { ComponentType, ReactNode } from 'react'
import { ArrowUpRight } from 'lucide-react'
import { Card } from './Card'

export function MetricCard({ label, value, caption, icon: Icon, tone = 'pink', trend }: {
  label: string
  value: ReactNode
  caption?: string
  icon: ComponentType<{ className?: string }>
  tone?: 'pink' | 'purple' | 'blue' | 'green' | 'amber' | 'red'
  trend?: string
}) {
  const tones = {
    pink: 'bg-pink-50 text-[#EC008C]', purple: 'bg-violet-50 text-violet-700', blue: 'bg-sky-50 text-sky-700',
    green: 'bg-emerald-50 text-emerald-700', amber: 'bg-amber-50 text-amber-700', red: 'bg-rose-50 text-rose-700',
  }
  return <Card className="group relative overflow-hidden p-5 transition duration-200 hover:-translate-y-0.5 hover:shadow-[0_14px_34px_rgba(33,19,61,0.10)]">
    <div className="flex items-start justify-between gap-4"><div className="min-w-0"><p className="text-xs font-bold uppercase tracking-[0.12em] text-slate-500">{label}</p><p className="mt-3 text-3xl font-black tracking-tight text-[#21133D]">{value}</p>{caption && <p className="mt-2 text-xs text-slate-500">{caption}</p>}</div><span className={`grid h-11 w-11 shrink-0 place-items-center rounded-2xl ${tones[tone]}`}><Icon className="h-5 w-5" /></span></div>
    {trend && <span className="mt-4 inline-flex items-center gap-1 text-xs font-bold text-emerald-700"><ArrowUpRight className="h-3.5 w-3.5" />{trend}</span>}
  </Card>
}
