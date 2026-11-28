import { useTheme } from '../../context/ThemeContext'

const LineChart = ({ data = [], xKey = 'label', yKey = 'value', height = 200, lineColor, fillColor, className = '' }) => {
  const { brandColor } = useTheme()
  const stroke = lineColor || brandColor
  const fill = fillColor || (stroke + '18')
  const maxVal = Math.max(...data.map(d => d[yKey]), 1)
  const minVal = Math.min(...data.map(d => d[yKey]), 0)
  const range = maxVal - minVal || 1
  const width = Math.max(data.length * 60, 300)
  const pad = 20

  const points = data.map((d, i) => {
    const x = pad + (i / (data.length - 1)) * (width - pad * 2)
    const y = (height - pad * 2) - ((d[yKey] - minVal) / range) * (height - pad * 2) + pad
    return `${x},${y}`
  })

  const linePath = points.length > 1 ? `M${points.join(' L')}` : ''

  let areaPath = ''
  if (linePath && data.length > 1) {
    const lastX = pad + ((data.length - 1) / (data.length - 1)) * (width - pad * 2)
    const firstX = pad
    areaPath = `${linePath} L${lastX},${height - pad} L${firstX},${height - pad} Z`
  }

  const yTicks = [minVal, (minVal + maxVal) / 2, maxVal]

  return (
    <div className={className}>
      <svg viewBox={`0 0 ${width} ${height}`} className="w-full" style={{ height }}>
        {yTicks.map((tick, i) => {
          const y = (height - pad * 2) - ((tick - minVal) / range) * (height - pad * 2) + pad
          return (
            <g key={i}>
              <line x1={pad} y1={y} x2={width - pad} y2={y} stroke="#e2e8f0" strokeWidth="1" strokeDasharray="4 4" />
              <text x={pad - 6} y={y + 3} textAnchor="end" fill="#94a3b8" fontSize="9" fontFamily="SFProDisplay-Regular, system-ui, sans-serif">
                {Math.round(tick)}
              </text>
            </g>
          )
        })}

        {areaPath && (
          <path d={areaPath} fill={fill} />
        )}
        {linePath && (
          <path d={linePath} fill="none" stroke={stroke} strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
        )}
        {data.map((d, i) => {
          const x = pad + (i / (data.length - 1)) * (width - pad * 2)
          const y = (height - pad * 2) - ((d[yKey] - minVal) / range) * (height - pad * 2) + pad
          return (
            <g key={i}>
              <circle cx={x} cy={y} r="4" fill={stroke} stroke="white" strokeWidth="2" />
              <text x={x} y={height - 4} textAnchor="middle" fill="#94a3b8" fontSize="9" fontWeight="700" fontFamily="SFProDisplay-Regular, system-ui, sans-serif">
                {d[xKey]}
              </text>
            </g>
          )
        })}
      </svg>
    </div>
  )
}

export default LineChart
