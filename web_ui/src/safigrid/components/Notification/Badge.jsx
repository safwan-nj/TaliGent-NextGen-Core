const Badge = ({ children, variant = 'default', className = '' }) => {
  const variants = {
    default: 'bg-surfaceSoft text-brand',
    success: 'bg-emerald-50 text-emerald-700',
    error: 'bg-red-50 text-red-700',
    warning: 'bg-amber-50 text-amber-700',
    info: 'bg-blue-50 text-blue-700',
    brand: 'bg-brand text-white',
  }

  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 font-brand text-[10px] font-black uppercase tracking-wider ${variants[variant] || variants.default} ${className}`}>
      {children}
    </span>
  )
}

export default Badge
