type EasyboxLogoProps = {
  inverse?: boolean
  compact?: boolean
  className?: string
}

export function EasyboxLogo({ inverse = false, compact = false, className = '' }: EasyboxLogoProps) {
  return (
    <div className={`flex items-center ${className}`}>
      <img
        src="/brand/easybox-logo.png"
        alt="Easybox Logistics"
        className={`${compact ? 'h-10 w-10' : 'h-12 w-12'} shrink-0 rounded-lg object-contain ${inverse ? 'ring-1 ring-white/20' : 'ring-1 ring-[#E8E5EC]'}`}
      />
    </div>
  )
}
