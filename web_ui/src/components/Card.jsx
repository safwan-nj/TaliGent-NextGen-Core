const Card = ({
  variant = 'default',
  title,
  subtitle,
  children,
  icon,
  badge,
  footer,
  hoverable = false,
  className = '',
  ...props
}) => {
  const isGlass = variant === 'glass'
  const isGlassStrong = variant === 'glass-strong'
  const isGlassDark = variant === 'glass-dark'
  const isBrand = variant === 'brand'
  const isGradient = variant === 'gradient'
  const isInteractive = variant === 'interactive'

  const variantClass = isGlass
    ? 'glass-card'
    : isGlassStrong
      ? 'glass-card-strong'
      : isGlassDark
        ? 'glass-card-dark'
        : isBrand
          ? 'rounded-glass border border-brand/30 shadow-lg bg-gradient-to-br from-brand/10 via-brand/5 to-transparent transition-all duration-300 hover:-translate-y-1 hover:shadow-xl hover:border-brand/60'
          : isGradient
            ? 'rounded-glass border border-white/60 shadow-glass bg-gradient-to-br from-brand/10 via-brandBg-dark to-brand/5'
            : isInteractive
              ? 'rounded-glass border border-white/60 dark:border-white/[0.08] shadow-glass backdrop-blur-xl bg-gradient-to-br from-white/70 to-white/40 dark:from-slate-800/70 dark:to-slate-800/40 hover:shadow-panel-hover hover:-translate-y-0.5 transition-all duration-300'
              : 'rounded-glass border border-white/60 shadow-panel bg-white/80 backdrop-blur-xl'

  return (
    <div className={`${variantClass} ${hoverable && !isInteractive && !isGlass && !isGlassStrong && !isGlassDark && !isBrand && !isGradient ? 'hover:shadow-panel-hover hover:-translate-y-0.5 transition-all duration-300' : ''} ${className}`} {...props}>
      {(title || icon || badge) && (
        <div className="flex items-start justify-between px-5 pt-5">
          <div className="flex items-start gap-3">
            {icon && <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-brand/10 text-brand">{icon}</div>}
            <div>
              {title && <h3 className="font-brand text-base font-black text-textMain">{title}</h3>}
              {subtitle && <p className="font-brand text-xs text-textSoft">{subtitle}</p>}
            </div>
          </div>
          {badge && (
            <span className={`rounded-full px-2.5 py-0.5 text-[10px] font-black uppercase tracking-wide ${badge === 'new' ? 'bg-brand/15 text-brand' : badge === 'hot' ? 'bg-red-100 dark:bg-red-900/30 text-red-500' : 'bg-slate-100 dark:bg-slate-700 text-textSoft'}`}>{badge}</span>
          )}
        </div>
      )}
      {children && <div className="px-5 py-4">{children}</div>}
      {footer && <div className="border-t border-borderLight/50 px-5 py-3">{footer}</div>}
    </div>
  )
}

export default Card
