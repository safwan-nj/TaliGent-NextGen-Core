const Alert = ({ type = 'info', message, description, dismissible, onDismiss, className = '' }) => {
  const icons = { success: '✓', error: '✕', warning: '!', info: 'i' }
  const styles = {
    success: 'bg-emerald-50 border-emerald-200 text-emerald-800',
    error: 'bg-red-50 border-red-200 text-red-800',
    warning: 'bg-amber-50 border-amber-200 text-amber-800',
    info: 'bg-blue-50 border-blue-200 text-blue-800',
  }
  const iconStyles = {
    success: 'bg-emerald-500', error: 'bg-red-500',
    warning: 'bg-amber-500', info: 'bg-blue-500',
  }

  return (
    <div className={`flex items-start gap-3 rounded-glassSm border px-4 py-3 ${styles[type] || styles.info} ${className}`}>
      <span className={`mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-[10px] font-black text-white ${iconStyles[type]}`}>
        {icons[type]}
      </span>
      <div className="flex-1">
        <p className="font-brand text-sm font-black">{message}</p>
        {description && <p className="mt-0.5 font-brand text-xs opacity-80">{description}</p>}
      </div>
      {dismissible && <button onClick={onDismiss} className="text-current opacity-50 hover:opacity-100">✕</button>}
    </div>
  )
}

export default Alert
