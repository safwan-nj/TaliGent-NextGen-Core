import { useState } from 'react'

const Input = ({ label, error, type = 'text', className = '', ...props }) => {
  return (
    <div className="flex flex-col gap-1.5">
      {label && (
        <label className="font-brand text-xs font-black uppercase tracking-wider text-textSoft">
          {label}
        </label>
      )}
      <input
        type={type}
        className={`input-field font-brand transition-all duration-200 focus:border-brand focus:ring-2 focus:ring-brand/20 outline-none ${error ? 'border-red-400 focus:border-red-500 focus:ring-red-500/20' : ''} ${className}`}
        {...props}
      />
      {error && (
        <span className="font-brand text-[11px] font-bold text-red-500">{error}</span>
      )}
    </div>
  )
}

export default Input
