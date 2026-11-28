import { useTheme } from '../../context/ThemeContext'

const BarChart = ({ data = [], xKey = 'label', yKey = 'value', height = 200, barColor, className = '' }) => {
  const { brandColor } = useTheme()
  const color = barColor || brandColor
  const maxVal = Math.max(...data.map(d => d[yKey]), 1)
  const barHeight = 28

  return (
    <div className={`flex flex-col gap-2 ${className}`} style={{ minHeight: height }}>
      {data.map((item, i) => {
        const pct = Math.max((item[yKey] / maxVal) * 100, 2)
        return (
          <div key={i} className="flex items-center gap-2.5 flex-shrink-0">
            <span className="w-10 text-right font-brand text-[10px] font-bold text-textFaint truncate flex-shrink-0">
              {item[xKey]}
            </span>
            <div className="flex-1 relative" style={{ height: barHeight }}>
              <div className="absolute inset-0 rounded-md bg-black/[0.04] dark:bg-white/[0.04]" />
              <div
                className="h-full rounded-md transition-all duration-500 relative flex items-center justify-end px-2"
                style={{ width: `${pct}%`, backgroundColor: color, minWidth: 4 }}
              >
                <span className="font-brand text-[10px] font-black text-white drop-shadow-sm">
                  {item[yKey]}
                </span>
              </div>
            </div>
          </div>
        )
      })}
    </div>
  )
}

export default BarChart
