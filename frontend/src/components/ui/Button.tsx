import type { ButtonHTMLAttributes, PropsWithChildren } from 'react'

type ButtonProps = PropsWithChildren<ButtonHTMLAttributes<HTMLButtonElement>> & {
  variant?: 'primary' | 'secondary' | 'ghost'
}

export function Button({ variant = 'primary', className = '', children, ...props }: ButtonProps) {
  const variants = {
    primary: 'bg-[#EC008C] text-white shadow-[0_8px_18px_rgba(236,0,140,.18)] hover:bg-[#C80078] hover:shadow-[0_10px_22px_rgba(236,0,140,.24)]',
    secondary: 'border border-[#E8E5EC] bg-white text-[#21133D] hover:border-[#EC008C]/40 hover:bg-pink-50',
    ghost: 'text-slate-600 hover:bg-slate-100 hover:text-[#21133D]',
  }
  return (
    <button
      className={`inline-flex h-10 items-center justify-center rounded-xl px-4 text-sm font-bold transition-all focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#EC008C] disabled:cursor-not-allowed disabled:opacity-50 ${variants[variant]} ${className}`}
      {...props}
    >
      {children}
    </button>
  )
}
