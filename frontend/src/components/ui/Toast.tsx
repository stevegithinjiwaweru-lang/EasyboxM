import { CheckCircle2, XCircle } from 'lucide-react'

export function Toast({ message, type = 'success', onClose }: { message: string; type?: 'success' | 'error'; onClose: () => void }) {
  if (!message) return null
  const Icon = type === 'success' ? CheckCircle2 : XCircle
  return <div className={`fixed bottom-5 right-5 z-[60] flex max-w-sm items-start gap-3 rounded-xl border px-4 py-3 shadow-lg ${type === 'success' ? 'border-emerald-200 bg-emerald-50 text-emerald-900' : 'border-rose-200 bg-rose-50 text-rose-900'}`} role="status"><Icon className="mt-0.5 h-5 w-5 shrink-0" /><p className="flex-1 text-sm font-medium">{message}</p><button type="button" onClick={onClose} className="text-xs font-bold opacity-60 hover:opacity-100">Close</button></div>
}
