import { Card, ComponentShowcase } from '../components'
import { FiStar } from 'react-icons/fi'

const codeCards = `import { Card } from './components/UI/Card'

const CardsShowcase = () => {
  return (
    <div className="grid gap-4 md:grid-cols-3">
      <Card variant="default" title="Default" subtitle="Clean surface">
        <p>Standard card with frosted border.</p>
      </Card>

      <Card variant="glass" title="Glass" subtitle="Light frosted">
        <p>Uses glass-card CSS class.</p>
      </Card>

      <Card variant="glass-strong" title="Strong Glass">
        <p>More opaque glass for emphasis.</p>
      </Card>

      <Card variant="glass-dark" title="Dark Glass">
        <p>Darker glass aesthetic.</p>
      </Card>

      <Card variant="brand" title="Brand Card" badge="new">
        <p>Brand-accented border and gradient.</p>
      </Card>

      <Card variant="gradient" title="Gradient Card">
        <p>Smooth brand gradient surface.</p>
      </Card>

      <Card variant="interactive" title="Interactive" badge="hot">
        <p>Lifts up on hover with deeper shadow.</p>
      </Card>

      <Card variant="default" title="With Icon" icon={<FiStar />}
        footer={<span>Footer text</span>}>
        <p>Icon + footer support.</p>
      </Card>
    </div>
  )
}

// Props: variant, title, subtitle, icon, badge, children, footer, hoverable
// Variants: default | glass | glass-strong | glass-dark | brand | gradient | interactive`

const CardsPage = () => {
  return (
    <ComponentShowcase title="Cards" description="Versatile card components with 8 visual variants: default, glass, glass-strong, glass-dark, brand, gradient, interactive, and stat cards. All support title, subtitle, icon, badge, children, and footer." code={codeCards}>
      <div className="mb-8">
        <p className="mb-4 font-brand text-xs font-black uppercase tracking-wider text-textSoft">Card Variants</p>
        <div className="grid gap-4 md:grid-cols-3">
          <Card variant="default" title="Default Card" subtitle="Clean surface with shadow">
            <p className="font-brand text-sm text-textSoft">Standard card with frosted glass border and subtle shadow panel.</p>
          </Card>
          <Card variant="glass" title="Glass Card" subtitle="Light frosted glass">
            <p className="font-brand text-sm text-textSoft">Uses the glass-card CSS class with backdrop blur and gradient background.</p>
          </Card>
          <Card variant="glass-strong" title="Strong Glass" subtitle="Heavier frosted effect">
            <p className="font-brand text-sm text-textSoft">More opaque glass for important content that needs emphasis.</p>
          </Card>
          <Card variant="glass-dark" title="Dark Glass" subtitle="Smokey dark glass">
            <p className="font-brand text-sm text-textSoft">Darker glass aesthetic — works beautifully on any background.</p>
          </Card>
          <Card variant="brand" title="Brand Card" subtitle="Brand-accented border" badge="new">
            <p className="font-brand text-sm text-textSoft">Border and background gradient derived from the theme brand color.</p>
          </Card>
          <Card variant="gradient" title="Gradient Card" subtitle="Brand gradient surface">
            <p className="font-brand text-sm text-textSoft">Smooth gradient from brand-tinted to transparent.</p>
          </Card>
          <Card variant="interactive" title="Interactive Card" subtitle="Hover to lift" badge="hot">
            <p className="font-brand text-sm text-textSoft">Lifts up and deepens shadow on hover with smooth transition.</p>
          </Card>
          <Card variant="default" title="With Footer" subtitle="Supports footer section"
            footer={<p className="font-brand text-[11px] text-textFaint">Footer text here</p>}>
            <p className="font-brand text-sm text-textSoft">This card has a footer separated by a border.</p>
          </Card>
          <Card variant="default" icon={<FiStar />} title="With Icon" subtitle="Icon + title layout">
            <p className="font-brand text-sm text-textSoft">Icon appears in a rounded brand-tinted box beside the title.</p>
          </Card>
        </div>
      </div>
    </ComponentShowcase>
  )
}

export default CardsPage


