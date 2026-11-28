import { useState, useEffect, useCallback } from 'react'

let toastId = 0
const listeners = new Set()
let toasts = []

const emit = () => listeners.forEach(fn => fn([...toasts]))

export const toast = (message, options = {}) => {
  const id = ++toastId
  const { type = 'info', duration = 4000 } = options
  toasts = [...toasts, { id, message, type, duration }]
  emit()
  if (duration > 0) {
    setTimeout(() => {
      toasts = toasts.filter(t => t.id !== id)
      emit()
    }, duration)
  }
  return id
}

toast.success = (msg, opts) => toast(msg, { ...opts, type: 'success' })
toast.error = (msg, opts) => toast(msg, { ...opts, type: 'error' })
toast.warning = (msg, opts) => toast(msg, { ...opts, type: 'warning' })
toast.info = (msg, opts) => toast(msg, { ...opts, type: 'info' })

const ToastContainer = () => {
  const [items, setItems] = useState([])

  useEffect(() => {
    listeners.add(setItems)
    return () => listeners.delete(setItems)
  }, [])

  const remove = useCallback((id) => {
    toasts = toasts.filter(t => t.id !== id)
    emit()
  }, [])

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
    <div className="fixed top-4 right-4 z-[100] flex flex-col gap-2 max-w-sm">
      {items.map((t) => (
        <div key={t.id}
          className={`flex items-start gap-3 rounded-glassSm border px-4 py-3 shadow-glass animate-slide-in ${styles[t.type] || styles.info}`}>
          <span className={`mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-[10px] font-black text-white ${iconStyles[t.type]}`}>
            {icons[t.type]}
          </span>
          <span className="flex-1 font-brand text-sm font-bold">{t.message}</span>
          <button onClick={() => remove(t.id)} className="text-current opacity-50 hover:opacity-100">✕</button>
        </div>
      ))}
    </div>
  )
}

export default ToastContainer
