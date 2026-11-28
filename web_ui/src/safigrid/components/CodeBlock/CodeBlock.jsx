import { useState } from 'react'
import { useTheme } from '../../context/ThemeContext'
import { highlightCode } from '../../utils/syntaxHighlight'

const CodeBlock = ({ code, language = 'jsx' }) => {
  const [copied, setCopied] = useState(false)
  const [tabSize, setTabSize] = useState(2)
  const { dark } = useTheme()

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(code)
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    } catch {
      const ta = document.createElement('textarea')
      ta.value = code
      document.body.appendChild(ta)
      ta.select()
      document.execCommand('copy')
      document.body.removeChild(ta)
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    }
  }

  const highlightedLines = highlightCode(code, language, dark)

  return (
    <div className={`relative rounded-[24px] overflow-hidden border ${dark ? 'bg-[#1e1e2e] border-white/5' : 'bg-[#f8f9fa] border-slate-200'}`}>
      {/* Title bar */}
      <div className={`flex items-center justify-between px-4 py-2.5 border-b ${dark ? 'bg-[#181825] border-white/5' : 'bg-[#eef0f4] border-slate-200'}`}>
        <div className="flex items-center gap-3">
          <div className="flex gap-1.5">
            <div className={`h-3 w-3 rounded-full ${dark ? 'bg-red-500/70' : 'bg-red-400'}`} />
            <div className={`h-3 w-3 rounded-full ${dark ? 'bg-amber-500/70' : 'bg-amber-400'}`} />
            <div className={`h-3 w-3 rounded-full ${dark ? 'bg-emerald-500/70' : 'bg-emerald-400'}`} />
          </div>
          <span className={`font-brand text-[10px] font-bold uppercase tracking-wider ${dark ? 'text-white/30' : 'text-slate-400'}`}>{language}</span>
        </div>
        <div className="flex items-center gap-2">
          <select value={tabSize} onChange={e => setTabSize(Number(e.target.value))}
            className={`text-[10px] rounded-lg px-2 py-1 border outline-none ${dark ? 'bg-white/5 text-white/40 border-white/5' : 'bg-white text-slate-500 border-slate-200'}`}>
            <option value={2}>2 spaces</option>
            <option value={4}>4 spaces</option>
          </select>
          <button onClick={handleCopy}
            className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-[11px] font-bold transition-all ${dark ? 'bg-white/5 text-white/50 hover:bg-white/10 hover:text-white' : 'bg-slate-200/60 text-slate-500 hover:bg-slate-200 hover:text-slate-700'}`}>
            {copied ? (
              <><span className="text-emerald-500">✓</span> Copied</>
            ) : (
              <><span>⎘</span> Copy</>
            )}
          </button>
        </div>
      </div>

      {/* Line numbers + code */}
      <div className="flex overflow-x-auto">
        {/* Line numbers */}
        <div className={`select-none text-right px-3 py-4 text-[13px] leading-[1.6] font-mono shrink-0 border-r ${dark ? 'text-white/15 border-white/5 bg-[#181825]/50' : 'text-slate-300 border-slate-200 bg-[#eef0f4]/50'}`}>
          {highlightedLines.map((_, i) => (
            <div key={i}>{i + 1}</div>
          ))}
        </div>
        {/* Code content */}
        <div className={`p-4 overflow-x-auto ${dark ? '' : 'bg-white'}`} style={{ tabSize }}>
          <pre className={`m-0 font-mono text-[13px] leading-[1.6]`}>
            <code dangerouslySetInnerHTML={{ __html: highlightedLines.join('\n') }} />
          </pre>
        </div>
      </div>

      {/* Bottom status bar */}
      <div className={`flex items-center gap-3 px-4 py-1.5 border-t ${dark ? 'bg-[#181825] border-white/5 text-white/20' : 'bg-[#eef0f4] border-slate-200 text-slate-400'}`}>
        <span className="font-brand text-[9px] uppercase tracking-wider">{language}</span>
        <span className="font-brand text-[9px]">{highlightedLines.length} lines</span>
        <span className="font-brand text-[9px]">{code.length} chars</span>
      </div>
    </div>
  )
}

export default CodeBlock
