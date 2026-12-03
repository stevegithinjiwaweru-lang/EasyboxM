import type { PropsWithChildren } from 'react'

export function Card({ children, className = '' }: PropsWithChildren<{ className?: string }>) {
  return <div className={`rounded-2xl border border-[#E8E5EC] bg-white shadow-[0_5px_20px_rgba(33,19,61,.045)] ${className}`}>{children}</div>
}
