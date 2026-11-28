import { HeaderShowcase, HeaderBuilder, ComponentShowcase } from '../components'

const HeadersPage = () => {
  return (
    <>
      <div className="mb-8">
        <div className="glass-card-strong p-6">
          <div className="mb-5">
            <h2 className="font-brand text-xl font-black text-textMain">Headers</h2>
            <p className="mt-1 font-brand text-sm leading-5 text-textSoft">7 header presets with live preview + copyable code. Select a preset below to preview and copy the React component code.</p>
          </div>
          <HeaderShowcase />
        </div>
      </div>
      <ComponentShowcase id="header-builder" title="Header Builder"
        description="Build a custom header interactively. Configure layout, brand, navigation links, action icons, and a jumbotron hero section. Preview live and generate React code."
        code={null}>
        <HeaderBuilder />
      </ComponentShowcase>
    </>
  )
}

export default HeadersPage


