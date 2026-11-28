const Breadcrumb = ({ items = [], className = '' }) => {
  return (
    <nav className={`flex items-center gap-2 ${className}`}>
      {items.map((item, i) => (
        <span key={i} className="flex items-center gap-2">
          {i > 0 && (
            <span className="font-brand text-xs text-textFaint">/</span>
          )}
          {item.href ? (
            <a
              href={item.href}
              className={`font-brand text-xs font-bold uppercase tracking-wider transition-colors ${
                i === items.length - 1
                  ? 'text-brand'
                  : 'text-textSoft hover:text-textMain'
              }`}
            >
              {item.label}
            </a>
          ) : (
            <span
              className={`font-brand text-xs font-bold uppercase tracking-wider ${
                i === items.length - 1 ? 'text-brand' : 'text-textSoft'
              }`}
            >
              {item.label}
            </span>
          )}
        </span>
      ))}
    </nav>
  )
}

export default Breadcrumb
