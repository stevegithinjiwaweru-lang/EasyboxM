import { ChevronLeft, ChevronRight } from 'lucide-react'
import { Button } from './Button'

export function Pagination({ page, pageSize, total, onPageChange }: { page: number; pageSize: number; total: number; onPageChange: (page: number) => void }) {
  const pages = Math.max(1, Math.ceil(total / pageSize))
  if (total <= pageSize) return null
  return <div className="flex items-center justify-between gap-3 py-4"><p className="text-xs text-slate-500">Page {page} of {pages} · {total} records</p><div className="flex gap-2"><Button variant="secondary" onClick={() => onPageChange(page - 1)} disabled={page <= 1} aria-label="Previous page" className="h-9 px-3"><ChevronLeft className="h-4 w-4" /></Button><Button variant="secondary" onClick={() => onPageChange(page + 1)} disabled={page >= pages} aria-label="Next page" className="h-9 px-3"><ChevronRight className="h-4 w-4" /></Button></div></div>
}
