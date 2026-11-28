const FormGroup = ({ label, description, children, className = '' }) => {
  return (
    <div className={`flex flex-col gap-3 rounded-[22px] bg-white/85 dark:bg-white/[0.08] backdrop-blur-2xl border border-white/90 dark:border-white/[0.1] shadow-glassLg px-4 py-4 ${className}`}>
      {label && (
        <div>
          <span className="font-brand text-sm font-black text-textMain">{label}</span>
          {description && (
            <p className="mt-0.5 font-brand text-xs text-textFaint">{description}</p>
          )}
        </div>
      )}
      <div className="flex flex-col gap-3">{children}</div>
    </div>
  )
}

export default FormGroup
