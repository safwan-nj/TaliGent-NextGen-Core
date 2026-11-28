const GlassContainer = ({ children, variant = 'light', className = '', style }) => {
  const variants = {
    light: 'glass-card',
    strong: 'glass-card-strong',
    dark: 'glass-card-dark',
    darker: 'glass-card-darker',
  }

  return (
    <div className={`${variants[variant] || variants.light} ${className}`} style={style}>
      {children}
    </div>
  )
}

export default GlassContainer
