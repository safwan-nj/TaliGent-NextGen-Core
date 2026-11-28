import { useState } from 'react'
import { CodeBlock } from '../CodeBlock'

const ComponentShowcase = ({ title, description, code, children, id }) => {
  const [tab, setTab] = useState('preview')

  return (
    <div id={id} className="mb-8">
      <div className="glass-card-strong p-6">
        {/* Header */}
        <div className="mb-5">
          <h2 className="font-brand text-xl font-black text-textMain">{title}</h2>
          {description && (
            <p className="mt-1 font-brand text-sm leading-5 text-textSoft">{description}</p>
          )}
        </div>

        {/* Tabs */}
        {code != null && (
        <div className="flex gap-1 mb-5 rounded-glassSm bg-slate-50/90 dark:bg-white/[0.03] border border-slate-200/80 dark:border-white/[0.08] p-1 w-fit">
          <button onClick={() => setTab('preview')}
            className={`rounded-[14px] px-5 py-2.5 font-brand text-xs font-black uppercase tracking-wider transition-all duration-200 ${tab === 'preview' ? 'bg-white text-brand shadow-sm' : 'text-textSoft hover:text-textMain'}`}>
            Preview
          </button>
          <button onClick={() => setTab('code')}
            className={`rounded-[14px] px-5 py-2.5 font-brand text-xs font-black uppercase tracking-wider transition-all duration-200 ${tab === 'code' ? 'bg-white text-brand shadow-sm' : 'text-textSoft hover:text-textMain'}`}>
            Code
          </button>
        </div>
        )}

        {/* Content */}
        {tab === 'preview' || code == null ? (
          <div className="animate-fade-in">
            {children}
          </div>
        ) : (
          <div className="animate-fade-in">
            <CodeBlock code={code} />
          </div>
        )}
      </div>
    </div>
  )
}

export default ComponentShowcase
