const Select = ({ label, options = [], error, className = '', placeholder = 'Select...', ...props }) => {
  return (
    <div className="flex flex-col gap-1.5">
      {label && (
        <label className="font-brand text-xs font-black uppercase tracking-wider text-textSoft">
          {label}
        </label>
      )}
      <select
        className={`input-field font-brand appearance-none bg-[url('data:image/svg+xml;charset=utf-8,%3Csvg%20xmlns%3D%22http%3A%2F%2Fwww.w3.org%2F2000%2Fsvg%22%20width%3D%2212%22%20height%3D%2212%22%20viewBox%3D%220%200%2024%2024%22%20fill%3D%22none%22%20stroke%3D%22%2394a3b8%22%20stroke-width%3D%222.5%22%20stroke-linecap%3D%22round%22%20stroke-linejoin%3D%22round%22%3E%3Cpath%20d%3D%22m6%209%206%206%206-6%22%2F%3E%3C%2Fsvg%3E')] bg-[length:14px] bg-[right_12px_center] bg-no-repeat pr-9 transition-all duration-200 focus:border-brand focus:ring-2 focus:ring-brand/20 outline-none ${error ? 'border-red-400' : ''} ${className}`}
        {...props}
      >
        <option value="">{placeholder}</option>
        {options.map((opt) => (
          <option key={opt.value} value={opt.value}>
            {opt.label}
          </option>
        ))}
      </select>
      {error && (
        <span className="font-brand text-[11px] font-bold text-red-500">{error}</span>
      )}
    </div>
  )
}

export default Select
