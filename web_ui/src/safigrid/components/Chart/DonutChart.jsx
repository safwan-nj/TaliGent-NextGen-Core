import { useTheme } from '../../context/ThemeContext'

const DonutChart = ({ data = [], valueKey = 'value', labelKey = 'label', size = 200, thickness = 30, className = '' }) => {
  const { brandColor } = useTheme()
  const total = data.reduce((sum, d) => sum + d[valueKey], 0) || 1
  const palette = [brandColor, '#6366f1', '#14b8a6', '#f97316', '#eab308', '#8b5cf6', '#06b6d4', '#f43f5e']
  const cx = size / 2
  const cy = size / 2
  const outerR = size / 2
  const innerR = outerR - thickness
  let cumulativePercent = 0

  function describeArc(cX, cY, r, startAngle, endAngle) {
    const startRad = ((startAngle - 90) * Math.PI) / 180
    const endRad = ((endAngle - 90) * Math.PI) / 180
    const x1 = cX + r * Math.cos(startRad)
    const y1 = cY + r * Math.sin(startRad)
    const x2 = cX + r * Math.cos(endRad)
    const y2 = cY + r * Math.sin(endRad)
    const largeArc = endAngle - startAngle > 180 ? 1 : 0
    return `M ${x1} ${y1} A ${r} ${r} 0 ${largeArc} 1 ${x2} ${y2}`
  }

  const slices = data.map((item, i) => {
    const percent = item[valueKey] / total
    const startAngle = cumulativePercent * 360
    cumulativePercent += percent
    const endAngle = cumulativePercent * 360
    const largeArc = percent > 0.5 ? 1 : 0

    const sRadOuter = ((startAngle - 90) * Math.PI) / 180
    const eRadOuter = ((endAngle - 90) * Math.PI) / 180
    const sRadInner = ((startAngle - 90) * Math.PI) / 180
    const eRadInner = ((endAngle - 90) * Math.PI) / 180

    const outerX1 = cx + outerR * Math.cos(sRadOuter)
    const outerY1 = cy + outerR * Math.sin(sRadOuter)
    const outerX2 = cx + outerR * Math.cos(eRadOuter)
    const outerY2 = cy + outerR * Math.sin(eRadOuter)
    const innerX1 = cx + innerR * Math.cos(sRadInner)
    const innerY1 = cy + innerR * Math.sin(sRadInner)
    const innerX2 = cx + innerR * Math.cos(eRadInner)
    const innerY2 = cy + innerR * Math.sin(eRadInner)

    const pathD = percent === 1
      ? `${describeArc(cx, cy, outerR, 0, 360)} ${describeArc(cx, cy, innerR, 360, 0)} Z`
      : `M ${outerX1} ${outerY1} A ${outerR} ${outerR} 0 ${largeArc},1 ${outerX2} ${outerY2} L ${innerX2} ${innerY2} A ${innerR} ${innerR} 0 ${largeArc},0 ${innerX1} ${innerY1} Z`

    return { path: pathD, color: palette[i % palette.length], label: item[labelKey], value: item[valueKey], percent }
  })

  return (
    <div className={`flex flex-col items-center gap-4 ${className}`}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`}>
        {slices.map((slice, i) => (
          <path key={i} d={slice.path} fill={slice.color} stroke="rgba(255,255,255,0.15)" strokeWidth="1" />
        ))}
        <text x="50%" y="45%" textAnchor="middle" dominantBaseline="middle" className="fill-textMain font-brand text-[14px] font-black">{total}</text>
        <text x="50%" y="57%" textAnchor="middle" dominantBaseline="middle" className="fill-textFaint font-brand text-[9px] font-bold">Total</text>
      </svg>
      <div className="flex flex-wrap gap-3">
        {slices.map((slice, i) => (
          <div key={i} className="flex items-center gap-1.5">
            <div className="h-3 w-3 rounded-full" style={{ backgroundColor: slice.color }} />
            <span className="font-brand text-[11px] font-bold text-textSoft">
              {slice.label} ({(slice.percent * 100).toFixed(0)}%)
            </span>
          </div>
        ))}
      </div>
    </div>
  )
}

export default DonutChart
