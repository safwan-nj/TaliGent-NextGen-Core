import { BarChart, ColumnChart, LineChart, AreaChart, PieChart, DonutChart, ChartBuilder, GlassContainer, ComponentShowcase } from '../components'

const chartData = [
  { label: 'Jan', value: 45 }, { label: 'Feb', value: 52 },
  { label: 'Mar', value: 38 }, { label: 'Apr', value: 65 },
  { label: 'May', value: 59 }, { label: 'Jun', value: 80 },
]
const pieData = [
  { label: 'Active', value: 65 }, { label: 'Pending', value: 20 }, { label: 'Inactive', value: 15 },
]

const codeCharts = `import { BarChart, ColumnChart, LineChart, AreaChart, PieChart, DonutChart } from './components/Chart'

const chartData = [
  { label: 'Jan', value: 45 }, { label: 'Feb', value: 52 },
  { label: 'Mar', value: 38 }, { label: 'Apr', value: 65 },
  { label: 'May', value: 59 }, { label: 'Jun', value: 80 },
]
const pieData = [
  { label: 'Active', value: 65 }, { label: 'Pending', value: 20 }, { label: 'Inactive', value: 15 },
]

const ChartsShowcase = () => {
  return (
    <div className="grid gap-6 md:grid-cols-3">
      <div className="glass-card-strong p-5">
        <h3 className="mb-4 font-brand text-xs font-black uppercase tracking-wider text-textSoft">Bar Chart</h3>
        <BarChart data={chartData} height={200} />
      </div>
      <div className="glass-card-strong p-5">
        <h3 className="mb-4 font-brand text-xs font-black uppercase tracking-wider text-textSoft">Column Chart</h3>
        <ColumnChart data={chartData} height={200} />
      </div>
      <div className="glass-card-strong p-5">
        <h3 className="mb-4 font-brand text-xs font-black uppercase tracking-wider text-textSoft">Line Chart</h3>
        <LineChart data={chartData} height={200} />
      </div>
      <div className="glass-card-strong p-5">
        <h3 className="mb-4 font-brand text-xs font-black uppercase tracking-wider text-textSoft">Area Chart</h3>
        <AreaChart data={chartData} height={200} />
      </div>
      <div className="glass-card-strong p-5">
        <h3 className="mb-4 font-brand text-xs font-black uppercase tracking-wider text-textSoft">Pie Chart</h3>
        <PieChart data={pieData} size={200} />
      </div>
      <div className="glass-card-strong p-5">
        <h3 className="mb-4 font-brand text-xs font-black uppercase tracking-wider text-textSoft">Donut Chart</h3>
        <DonutChart data={pieData} size={200} />
      </div>
    </div>
  )
}`

const ChartsPage = () => {
  return (
    <>
      <ComponentShowcase title="Charts & Graphs" description="Pure SVG — no external lib. All chart colors automatically follow the theme's brand color. Switch brand in the sidebar to see live updates." code={codeCharts}>
        <div className="grid gap-6 md:grid-cols-3">
          <GlassContainer variant="strong" className="p-5">
            <h3 className="mb-4 font-brand text-xs font-black uppercase tracking-wider text-textSoft">Bar Chart</h3>
            <BarChart data={chartData} height={200} />
          </GlassContainer>
          <GlassContainer variant="strong" className="p-5">
            <h3 className="mb-4 font-brand text-xs font-black uppercase tracking-wider text-textSoft">Column Chart</h3>
            <ColumnChart data={chartData} height={200} />
          </GlassContainer>
          <GlassContainer variant="strong" className="p-5">
            <h3 className="mb-4 font-brand text-xs font-black uppercase tracking-wider text-textSoft">Line Chart</h3>
            <LineChart data={chartData} height={200} />
          </GlassContainer>
          <GlassContainer variant="strong" className="p-5">
            <h3 className="mb-4 font-brand text-xs font-black uppercase tracking-wider text-textSoft">Area Chart</h3>
            <AreaChart data={chartData} height={200} />
          </GlassContainer>
          <GlassContainer variant="strong" className="p-5">
            <h3 className="mb-4 font-brand text-xs font-black uppercase tracking-wider text-textSoft">Pie Chart</h3>
            <PieChart data={pieData} size={200} />
          </GlassContainer>
          <GlassContainer variant="strong" className="p-5">
            <h3 className="mb-4 font-brand text-xs font-black uppercase tracking-wider text-textSoft">Donut Chart</h3>
            <DonutChart data={pieData} size={200} />
          </GlassContainer>
        </div>
      </ComponentShowcase>

      <ComponentShowcase id="chart-builder" title="Chart Builder"
        description="Upload a JSON file or use the sample. Choose chart type, adjust height, and preview live. Click 'Code' to generate a ready-to-use React component."
        code={null}>
        <ChartBuilder />
      </ComponentShowcase>
    </>
  )
}

export default ChartsPage


