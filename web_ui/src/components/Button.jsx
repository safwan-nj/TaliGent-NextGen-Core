const variants = {
  primary: 'btn-primary',
  ghost: 'btn-ghost',
  teal: 'btn-teal',
  'ghost-glass': 'inline-flex items-center justify-center rounded-glassSm bg-white/20 dark:bg-white/10 px-5 py-3 text-sm font-black text-textMain dark:text-white shadow-sm transition-all duration-200 hover:bg-white/40 dark:hover:bg-white/20 active:scale-[0.97] backdrop-blur-sm',
  danger: 'inline-flex items-center justify-center rounded-glassSm bg-red-500 px-5 py-3 text-sm font-black text-white shadow-sm transition-all duration-200 hover:bg-red-600 active:scale-[0.97]',
  outline: 'inline-flex items-center justify-center rounded-glassSm border-2 border-brand px-5 py-3 text-sm font-black text-brand transition-all duration-200 hover:bg-brand hover:text-white active:scale-[0.97]',
  brand: 'inline-flex items-center justify-center rounded-glassSm bg-brand px-5 py-3 text-sm font-black text-white shadow-sm transition-all duration-200 hover:bg-brandDark active:scale-[0.97] active:bg-brandDarker',
  'brand-light': 'inline-flex items-center justify-center rounded-glassSm bg-brandBg text-brand px-5 py-3 text-sm font-black shadow-sm transition-all duration-200 hover:bg-brand/10 active:scale-[0.97]',
  subtle: 'inline-flex items-center justify-center rounded-glassSm bg-white/40 dark:bg-white/10 px-5 py-3 text-sm font-black text-textMain dark:text-white transition-all duration-200 hover:bg-white/60 dark:hover:bg-white/20 active:scale-[0.97] backdrop-blur-sm border border-borderLight/50',
}

const sizes = {
  sm: 'px-3 py-1.5 text-xs',
  md: 'px-5 py-3 text-sm',
  lg: 'px-7 py-4 text-base',
}

const Button = ({ children, variant = 'primary', size = 'md', className = '', disabled, onClick, ...props }) => {
  return (
    <button
      onClick={onClick}
      disabled={disabled}
      className={`${variants[variant] || variants.primary} ${sizes[size]} ${disabled ? 'opacity-40 cursor-not-allowed' : 'cursor-pointer'} ${className}`}
      {...props}
    >
      {children}
    </button>
  )
}

export default Button
