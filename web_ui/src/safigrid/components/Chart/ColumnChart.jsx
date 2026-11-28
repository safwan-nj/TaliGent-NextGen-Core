import { useTheme } from '../../context/ThemeContext'

const ColumnChart = ({ data = [], xKey = 'label', yKey = 'value', height = 200, barColor, className = '' }) => {
  const { brandColor } = useTheme()
  const color = barColor || brandColor
  const maxVal = Math.max(...data.map(d => d[yKey]), 1)

  return (
    <div className={`flex items-end gap-2 ${className}`} style={{ height }}>
      {data.map((item, i) => {
        const barH = Math.max((item[yKey] / maxVal) * (height - 40), 4)
        return (
          <div key={i} className="flex flex-1 flex-col items-center gap-1 justify-end">
            <span className="font-brand text-[10px] font-black text-textFaint">
              {item[yKey]}
            </span>
            <div
              className="w-full rounded-md transition-all duration-300 hover:opacity-80"
              style={{
                height: barH,
                backgroundColor: color,
                opacity: 0.7 + (barH / (height - 40)) * 0.3,
              }}
            />
            <span className="font-brand text-[9px] font-bold uppercase text-textFaint truncate w-full text-center">
              {item[xKey]}
            </span>
          </div>
        )
      })}
    </div>
  )
}

export default ColumnChart
