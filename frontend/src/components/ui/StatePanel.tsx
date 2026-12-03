import { AlertCircle, LoaderCircle, PackageOpen, RefreshCw } from 'lucide-react'
import { Button } from './Button'

export function LoadingPanel({ message = 'Loading…' }: { message?: string }) {
  return <div className="grid min-h-48 place-items-center rounded-xl border border-gray-200 bg-white" role="status"><div className="text-center text-sm text-slate-500"><LoaderCircle className="mx-auto mb-3 h-6 w-6 animate-spin text-[#EC008C]" />{message}</div></div>
}

export function ErrorPanel({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return <div className="rounded-xl border border-rose-200 bg-rose-50 p-5 text-sm text-rose-800" role="alert"><div className="flex items-start gap-3"><AlertCircle className="mt-0.5 h-5 w-5 shrink-0" /><div className="flex-1"><p className="font-semibold">Unable to load data</p><p className="mt-1">{message}</p></div>{onRetry && <Button variant="secondary" onClick={onRetry} className="h-9 shrink-0"><RefreshCw className="mr-2 h-4 w-4" />Retry</Button>}</div></div>
}

export function EmptyPanel({ title = 'Nothing found', message = 'There are no records to display.' }: { title?: string; message?: string }) {
  return <div className="grid min-h-56 place-items-center rounded-xl border border-dashed border-slate-200 bg-white px-6 text-center"><div><PackageOpen className="mx-auto h-8 w-8 text-slate-300" /><p className="mt-3 font-semibold text-slate-800">{title}</p><p className="mt-1 text-sm text-slate-500">{message}</p></div></div>
}
