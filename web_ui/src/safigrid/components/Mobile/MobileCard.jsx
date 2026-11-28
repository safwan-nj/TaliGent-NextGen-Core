const MobileCard = ({ icon, title, subtitle, children, onClick, className = '' }) => {
  return (
    <div
      onClick={onClick}
      className={`rounded-[22px] bg-white px-4 py-3 shadow-glass transition-all duration-200 hover:shadow-panelHover ${
        onClick ? 'cursor-pointer active:scale-[0.98]' : ''
      } ${className}`}
    >
      <div className="flex items-center gap-3">
        {icon && (
          <div className="flex h-10 w-10 items-center justify-center rounded-[14px] bg-surfaceSoft">
            {icon}
          </div>
        )}
        <div className="flex-1">
          {title && (
            <h3 className="font-brand text-sm font-black text-textMain">{title}</h3>
          )}
          {subtitle && (
            <p className="font-brand text-xs text-textFaint">{subtitle}</p>
          )}
        </div>
        {onClick && (
          <span className="font-brand text-xs font-black text-brand">›</span>
        )}
      </div>
      {children && <div className="mt-3">{children}</div>}
    </div>
  )
}

export default MobileCard
