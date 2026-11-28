import { useState, useMemo, useRef } from 'react'
import { FiSettings, FiDownload } from 'react-icons/fi'
import BarChart from './BarChart'
import ColumnChart from './ColumnChart'
import LineChart from './LineChart'
import AreaChart from './AreaChart'
import PieChart from './PieChart'
import DonutChart from './DonutChart'
import { CodeBlock } from '../CodeBlock'
import Button from '../Form/Button'
import Toggle from '../Form/Toggle'
import { useTheme } from '../../context/ThemeContext'

const SAMPLE_DATA = [
  { label: 'Jan', value: 45 },
  { label: 'Feb', value: 52 },
  { label: 'Mar', value: 38 },
  { label: 'Apr', value: 65 },
  { label: 'May', value: 59 },
  { label: 'Jun', value: 80 },
  { label: 'Jul', value: 72 },
]

const PIE_SAMPLE_DATA = [
  { label: 'Active', value: 65 },
  { label: 'Pending', value: 20 },
  { label: 'Inactive', value: 15 },
]

const CHART_TYPES = [
  { id: 'bar', label: 'Bar', icon: '▂' },
  { id: 'column', label: 'Column', icon: '▁' },
  { id: 'line', label: 'Line', icon: '╱' },
  { id: 'area', label: 'Area', icon: '◐' },
  { id: 'pie', label: 'Pie', icon: '○' },
  { id: 'donut', label: 'Donut', icon: '◎' },
]

const ribbonTabs = [
  { key: 'general', icon: FiSettings, label: 'General' },
  { key: 'data', icon: FiDownload, label: 'Data' },
]

function hexToRgba(hex, alpha) {
  const h = hex.replace('#', '')
  const r = parseInt(h.slice(0, 2), 16)
  const g = parseInt(h.slice(2, 4), 16)
  const b = parseInt(h.slice(4, 6), 16)
  return `rgba(${r},${g},${b},${alpha})`
}

function generateCode(type, data, height, color = '#e50075') {
  const dataStr = JSON.stringify(data, null, 2)
    .replace(/"([^"]+)":/g, '$1:')
    .replace(/"/g, "'")

  if (type === 'pie') {
    return `import { PieChart } from './components/Chart'

export function MyChart() {
  const data = ${dataStr}

  return (
    <PieChart
      data={data}
      valueKey="value"
      labelKey="label"
      size={200}
    />
  )
}`
  }

  if (type === 'donut') {
    return `import { DonutChart } from './components/Chart'

export function MyChart() {
  const data = ${dataStr}

  return (
    <DonutChart
      data={data}
      valueKey="value"
      labelKey="label"
      size={${Math.min(height * 1.2, 280)}}
    />
  )
}`
  }

  const chartName = type.charAt(0).toUpperCase() + type.slice(1) + 'Chart'
  const extraProps = type === 'bar' || type === 'column' ? 'barColor' : 'lineColor'
  const fillLine = type === 'area' ? `\n      fillColor="${hexToRgba(color, 0.30)}"` : ''

  return `import { ${chartName} } from './components/Chart'

export function MyChart() {
  const data = ${dataStr}

  return (
    <${chartName}
      data={data}
      xKey="label"
      yKey="value"
      height={${height}}
      ${extraProps}="${color}"${fillLine}
    />
  )
}`
}

const ChartBuilder = () => {
  const { brandColor } = useTheme()
  const [activeTab, setActiveTab] = useState('preview')
  const [ribbonTab, setRibbonTab] = useState('general')
  const [chartType, setChartType] = useState('bar')
  const [chartHeight, setChartHeight] = useState(200)
  const [showBackground, setShowBackground] = useState(true)
  const [data, setData] = useState(() => JSON.parse(JSON.stringify(SAMPLE_DATA)))
  const [rawJson, setRawJson] = useState(() => JSON.stringify(SAMPLE_DATA, null, 2))
  const [jsonError, setJsonError] = useState(null)
  const fileRef = useRef(null)

  const isCircular = chartType === 'pie' || chartType === 'donut'

  const handleJsonChange = (val) => {
    setRawJson(val)
    try {
      const parsed = JSON.parse(val)
      if (!Array.isArray(parsed) || parsed.length === 0) {
        setJsonError('Must be a non-empty array')
        return
      }
      if (!parsed[0].label || parsed[0].value === undefined) {
        setJsonError('Each item must have "label" and "value" fields')
        return
      }
      setJsonError(null)
      setData(parsed)
    } catch {
      setJsonError('Invalid JSON')
    }
  }

  const loadSample = () => {
    const sample = isCircular ? PIE_SAMPLE_DATA : SAMPLE_DATA
    setRawJson(JSON.stringify(sample, null, 2))
    setData(JSON.parse(JSON.stringify(sample)))
    setJsonError(null)
  }

  const loadPieSample = () => {
    setRawJson(JSON.stringify(PIE_SAMPLE_DATA, null, 2))
    setData(JSON.parse(JSON.stringify(PIE_SAMPLE_DATA)))
    setJsonError(null)
    setChartType('pie')
  }

  const handleFileUpload = (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    const reader = new FileReader()
    reader.onload = (ev) => {
      const text = ev.target?.result
      if (typeof text === 'string') handleJsonChange(text)
    }
    reader.readAsText(file)
  }

  const generatedCode = useMemo(() => generateCode(chartType, data, chartHeight, brandColor), [chartType, data, chartHeight, brandColor])

  return (
    <div className="flex flex-col gap-5">
      {/* Preview / Code toggle (top) */}
      <div className="flex gap-1 rounded-glassSm bg-slate-50/90 dark:bg-white/[0.03] border border-slate-200/80 dark:border-white/[0.08] p-1 w-fit">
        <button onClick={() => setActiveTab('preview')}
          className={`rounded-[14px] px-5 py-2.5 font-brand text-xs font-black uppercase tracking-wider transition-all duration-200 ${activeTab === 'preview' ? 'bg-white text-brand shadow-sm' : 'text-textSoft hover:text-textMain'}`}>
          Preview
        </button>
        <button onClick={() => setActiveTab('code')}
          className={`rounded-[14px] px-5 py-2.5 font-brand text-xs font-black uppercase tracking-wider transition-all duration-200 ${activeTab === 'code' ? 'bg-white text-brand shadow-sm' : 'text-textSoft hover:text-textMain'}`}>
          Code
        </button>
      </div>

      {activeTab === 'preview' ? (
        <>
          {/* Ribbon */}
          <div className="rounded-xl border border-borderLight bg-surface/40 dark:bg-white/[0.03]">
            <div className="flex border-b border-borderLight/50">
              {ribbonTabs.map(tab => (
                <button key={tab.key} onClick={() => setRibbonTab(tab.key)}
                  className={`flex items-center gap-1.5 px-4 py-2.5 text-[10px] font-black uppercase tracking-wider transition-all ${
                    ribbonTab === tab.key
                      ? 'bg-white dark:bg-white/[0.08] text-brand shadow-sm'
                      : 'text-textFaint hover:text-textSoft hover:bg-surfaceSoft/50'
                  }`}>
                  <tab.icon size={12} /> {tab.label}
                </button>
              ))}
            </div>
            <div className="p-3">
              {ribbonTab === 'general' && (
                <div className="flex flex-wrap items-center gap-6">
                  {/* Chart Type */}
                  <div className="flex items-center gap-1.5">
                    <span className="font-brand text-[10px] font-black uppercase tracking-wider text-textFaint">Type:</span>
                    {CHART_TYPES.map(type => (
                      <button key={type.id} onClick={() => setChartType(type.id)}
                        className={`flex items-center gap-1 rounded-md px-2.5 py-1.5 text-[10px] font-black uppercase tracking-wider transition-all ${
                          chartType === type.id
                            ? 'bg-brand text-white shadow-sm'
                            : 'bg-surfaceSoft dark:bg-white/[0.06] text-textFaint hover:text-textSoft'
                        }`}>
                        <span className="text-xs">{type.icon}</span> {type.label}
                      </button>
                    ))}
                  </div>

                  {/* Background */}
                  <Toggle label="Background" checked={showBackground} onChange={setShowBackground} size="sm" variant="glass" />

                  {/* Height */}
                  <div className="flex items-center gap-3">
                    <span className="font-brand text-[10px] font-black uppercase tracking-wider text-textFaint">Height:</span>
                    <input type="range" min="120" max="400" step="10" value={chartHeight} onChange={e => setChartHeight(Number(e.target.value))}
                      className="w-24 accent-brand" />
                    <span className="font-brand text-xs font-black text-textSoft min-w-[30px]">{chartHeight}px</span>
                  </div>
                </div>
              )}
              {ribbonTab === 'data' && (
                <div className="flex flex-wrap items-start gap-6">
                  <div className="flex flex-wrap gap-1.5">
                    <span className="font-brand text-[10px] font-black uppercase tracking-wider text-textFaint block w-full mb-1">Data Source</span>
                    <Button variant="subtle" size="sm" onClick={loadSample}>Load Sample</Button>
                    <Button variant="subtle" size="sm" onClick={loadPieSample}>Pie Sample</Button>
                    <label className="inline-flex cursor-pointer">
                      <Button variant="brand" size="sm" as="span">📂 Upload JSON</Button>
                      <input type="file" accept=".json" onChange={handleFileUpload} className="hidden" />
                    </label>
                  </div>
                  <div className="min-w-[300px] flex-1">
                    <textarea value={rawJson} onChange={e => handleJsonChange(e.target.value)}
                      className={`w-full h-28 rounded-lg border p-2 font-mono text-[10px] outline-none transition-colors resize-y ${
                        jsonError ? 'border-red-400 bg-red-50 dark:bg-red-900/20' : 'border-borderLight bg-surface/60 dark:bg-white/[0.04]'
                      }`} />
                    {jsonError && <p className="mt-1 text-xs text-red-500">{jsonError}</p>}
                  </div>
                </div>
              )}
            </div>
          </div>

          {/* Live Preview */}
          <div className="rounded-glassSm bg-white/60 dark:bg-white/[0.06] backdrop-blur-xl border border-white/80 dark:border-white/[0.08] pt-5 px-5 pb-7">
            <h3 className="mb-4 font-brand text-xs font-black uppercase tracking-wider text-textSoft">
              {CHART_TYPES.find(t => t.id === chartType)?.label} Chart Preview
            </h3>
            {showBackground ? (
              <div className="rounded-glass border border-slate-200/80 dark:border-white/[0.08] shadow-panel bg-slate-50/90 dark:bg-white/[0.04] backdrop-blur-xl p-5">
                {chartType === 'pie' ? (
                  <PieChart data={data} size={Math.min(chartHeight * 1.2, 280)} />
                ) : chartType === 'donut' ? (
                  <DonutChart data={data} size={Math.min(chartHeight * 1.2, 280)} />
                ) : chartType === 'bar' ? (
                  <BarChart data={data} height={chartHeight} />
                ) : chartType === 'column' ? (
                  <ColumnChart data={data} height={chartHeight} />
                ) : chartType === 'area' ? (
                  <AreaChart data={data} height={chartHeight} />
                ) : (
                  <LineChart data={data} height={chartHeight} />
                )}
              </div>
            ) : (
              <div>
                {chartType === 'pie' ? (
                  <PieChart data={data} size={Math.min(chartHeight * 1.2, 280)} />
                ) : chartType === 'donut' ? (
                  <DonutChart data={data} size={Math.min(chartHeight * 1.2, 280)} />
                ) : chartType === 'bar' ? (
                  <BarChart data={data} height={chartHeight} />
                ) : chartType === 'column' ? (
                  <ColumnChart data={data} height={chartHeight} />
                ) : chartType === 'area' ? (
                  <AreaChart data={data} height={chartHeight} />
                ) : (
                  <LineChart data={data} height={chartHeight} />
                )}
              </div>
            )}
          </div>
        </>
      ) : (
        <div className="animate-fade-in">
          <h3 className="mb-4 font-brand text-xs font-black uppercase tracking-wider text-textSoft">Generated Code</h3>
          <CodeBlock code={generatedCode} />
        </div>
      )}
    </div>
  )
}

export default ChartBuilder
