import { useTheme } from '../../context/ThemeContext'

const PieChart = ({ data = [], valueKey = 'value', labelKey = 'label', size = 200, className = '' }) => {
  const { brandColor } = useTheme()
  const total = data.reduce((sum, d) => sum + d[valueKey], 0) || 1
  const palette = [brandColor, '#6366f1', '#14b8a6', '#f97316', '#eab308', '#8b5cf6', '#06b6d4', '#f43f5e']
  let cumulativePercent = 0

  const slices = data.map((d, i) => {
    const percent = d[valueKey] / total
    const startAngle = cumulativePercent * 360
    cumulativePercent += percent
    const endAngle = cumulativePercent * 360
    const largeArc = percent > 0.5 ? 1 : 0

    const startRad = ((startAngle - 90) * Math.PI) / 180
    const endRad = ((endAngle - 90) * Math.PI) / 180
    const r = size / 2

    const x1 = r + r * Math.cos(startRad)
    const y1 = r + r * Math.sin(startRad)
    const x2 = r + r * Math.cos(endRad)
    const y2 = r + r * Math.sin(endRad)

    const path = percent === 1
      ? `M${r},${r} L${r},0 A${r},${r} 0 1,1 ${r},${r * 2} A${r},${r} 0 1,1 ${r},0 Z`
      : `M${r},${r} L${x1},${y1} A${r},${r} 0 ${largeArc},1 ${x2},${y2} Z`

    return { path, color: palette[i % palette.length], label: d[labelKey], value: d[valueKey], percent }
  })

  return (
    <div className={`flex flex-col items-center gap-4 ${className}`}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`}>
        {slices.map((slice, i) => (
          <path key={i} d={slice.path} fill={slice.color} stroke="white" strokeWidth="2" />
        ))}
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

export default PieChart
