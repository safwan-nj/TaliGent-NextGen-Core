import { useState, useMemo, useRef } from 'react'
import { FiUpload, FiDownload, FiEye, FiEyeOff, FiCode, FiSettings, FiGrid, FiEdit3, FiColumns, FiChevronDown, FiFilter } from 'react-icons/fi'
import DataGrid from './DataGrid'
import { CodeBlock } from '../CodeBlock'
import Button from '../Form/Button'
import { builderSampleJson } from '../../utils/builderSampleData'

const DataGridBuilder = () => {
  const [jsonInput, setJsonInput] = useState(() => {
    try { return JSON.parse(builderSampleJson) } catch { return { columns: [], data: [] } }
  })
  const [rawJson, setRawJson] = useState(builderSampleJson)
  const [jsonError, setJsonError] = useState(null)
  const [activeTab, setActiveTab] = useState('preview')
  const [ribbonTab, setRibbonTab] = useState('general')
  const fileRef = useRef(null)

  const [config, setConfig] = useState({
    autoWidth: false,
    fitContainer: true,
    cellFontSize: 'text-sm',
    cellBold: false,
    cellItalic: false,
    rowStyle: 'striped',
    sortable: true,
    searchable: true,
    filterable: true,
    selectable: true,
    exportFormats: ['csv', 'excel', 'pdf'],
    editable: false,
    addable: false,
    addRowMode: 'inline',
    confirmDelete: true,
    confirmEdit: true,
    groupBy: null,
  })
  const [colOverrides, setColOverrides] = useState({})
  const [hiddenCols, setHiddenCols] = useState([])
  const [stickyCols, setStickyCols] = useState([])

  const handleJsonChange = (raw) => {
    setRawJson(raw)
    try {
      const parsed = JSON.parse(raw)
      if (!parsed.columns || !parsed.data) throw new Error('Must have "columns" and "data" arrays')
      setJsonInput(parsed)
      setJsonError(null)
      setHiddenCols([])
      setStickyCols([])
      setColOverrides({})
    } catch (e) {
      setJsonError(e.message)
    }
  }

  const handleFileUpload = (e) => {
    const file = e.target.files[0]
    if (!file) return
    const reader = new FileReader()
    reader.onload = (ev) => handleJsonChange(ev.target.result)
    reader.readAsText(file)
  }

  const columns = useMemo(() => {
    return jsonInput.columns.map(col => {
      const ov = colOverrides[col.field] || {}
      const isHidden = hiddenCols.includes(col.field)
      return {
        ...col,
        header: ov.header || col.header,
        width: ov.width ?? col.width,
        maxWidth: ov.maxWidth ?? col.maxWidth,
        resizable: ov.resizable ?? col.resizable ?? true,
        editable: ov.editable !== undefined ? ov.editable : (col.editable !== false),
        filterable: ov.filterable !== undefined ? ov.filterable : true,
        hidden: isHidden,
      }
    })
  }, [jsonInput.columns, colOverrides, hiddenCols])

  const visibleColumns = useMemo(() => columns.filter(c => !c.hidden), [columns])

  const generateCode = () => {
    const colCode = visibleColumns.map(c => {
      const parts = [`{ field: '${c.field}', header: '${c.header}'`]
      if (c.width && c.width !== 150) parts.push(` width: ${c.width}`)
      if (c.maxWidth) parts.push(` maxWidth: ${c.maxWidth}`)
      if (c.type && c.type !== 'text') parts.push(` type: '${c.type}'`)
      if (c.options) parts.push(` options: ${JSON.stringify(c.options)}`)
      parts.push(' }')
      return '    ' + parts.join(',') + ','
    }).join('\n')

    return `import { DataGrid } from './components/DataGrid'

// ========== CONFIG ==========
const AUTO_WIDTH = ${config.autoWidth}
const FIT_CONTAINER = ${config.fitContainer}
const CELL_FONT_SIZE = '${config.cellFontSize}'
const CELL_BOLD = ${config.cellBold}
const CELL_ITALIC = ${config.cellItalic}
const ROW_STYLE = '${config.rowStyle}'
const SORTABLE = ${config.sortable}
const SEARCHABLE = ${config.searchable}
const FILTERABLE = ${config.filterable}
const EXPORT_FORMATS = ${JSON.stringify(config.exportFormats)}
const EDITABLE = ${config.editable}
const ADDABLE = ${config.addable}
const SELECTABLE = ${config.selectable}
const ADD_ROW_MODE = '${config.addRowMode}'
const CONFIRM_DELETE = ${config.confirmDelete}
const CONFIRM_EDIT = ${config.confirmEdit}
const GROUP_BY = ${config.groupBy ? `'${config.groupBy}'` : null}
const STICKY_COLUMNS = ${JSON.stringify(stickyCols)}
// =============================

const columns = [
${colCode}
]

const data = ${JSON.stringify(jsonInput.data, null, 2)}

export default function MyGrid() {
  return (
    <DataGrid
      data={data}
      columns={columns}
      autoWidth={AUTO_WIDTH}
      fitContainer={FIT_CONTAINER}
      cellFontSize={CELL_FONT_SIZE}
      cellBold={CELL_BOLD}
      cellItalic={CELL_ITALIC}
      rowStyle={ROW_STYLE}
      sortable={SORTABLE}
      searchable={SEARCHABLE}
      filterable={FILTERABLE}
      exportFormats={EXPORT_FORMATS}
      editable={EDITABLE}
      selectable={SELECTABLE}
      addable={ADDABLE}
      addRowMode={ADD_ROW_MODE}
      confirmDelete={CONFIRM_DELETE}
      confirmEdit={CONFIRM_EDIT}
      groupBy={GROUP_BY}
      stickyColumns={STICKY_COLUMNS}
    />
  )
}`
  }

  const availableGroupBy = useMemo(() => {
    const textCols = visibleColumns.filter(c => c.type === 'select' || c.type === 'text')
    return textCols.map(c => c.field)
  }, [visibleColumns])

  const updateColOverride = (field, key, val) => {
    setColOverrides(prev => ({
      ...prev,
      [field]: { ...(prev[field] || {}), [key]: val }
    }))
  }

  const ribbonTabs = [
    { key: 'general', icon: FiSettings, label: 'General' },
    { key: 'editing', icon: FiEdit3, label: 'Editing' },
    { key: 'columns', icon: FiColumns, label: 'Columns' },
    { key: 'group', icon: FiGrid, label: 'Group' },
  ]

  return (
    <div className="space-y-3">
      {/* Upload bar */}
      <div className="flex flex-wrap items-center gap-2">
        <input ref={fileRef} type="file" accept=".json" onChange={handleFileUpload} className="hidden" />
        <Button variant="brand" size="sm" onClick={() => fileRef.current.click()}>
          <FiUpload size={12} className="mr-1" /> Upload JSON
        </Button>
        <Button variant="subtle" size="sm" onClick={() => { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([builderSampleJson], { type: 'application/json' })); a.download = 'sample-products.json'; a.click() }}>
          <FiDownload size={12} className="mr-1" /> Download Sample
        </Button>
        <span className="text-[10px] text-textFaint">{jsonInput.data.length} rows, {jsonInput.columns.length} columns</span>
        <details className="ml-auto">
          <summary className="cursor-pointer text-[10px] font-bold text-textSoft uppercase tracking-wider select-none">JSON Source</summary>
          <textarea value={rawJson} onChange={e => handleJsonChange(e.target.value)}
            className={`mt-1 w-full h-32 rounded-lg border p-2 font-mono text-[10px] outline-none transition-colors resize-y ${
              jsonError ? 'border-red-400 bg-red-50 dark:bg-red-900/20' : 'border-borderLight bg-surface/60 dark:bg-white/[0.04]'
            }`} />
          {jsonError && <p className="mt-1 text-xs text-red-500">{jsonError}</p>}
        </details>
      </div>

      {/* Preview / Code toggle (top) */}
      <div className="flex gap-1 mb-5 rounded-glassSm bg-slate-50/90 dark:bg-white/[0.03] border border-slate-200/80 dark:border-white/[0.08] p-1 w-fit">
        <button onClick={() => setActiveTab('preview')}
          className={`rounded-[14px] px-5 py-2.5 font-brand text-xs font-black uppercase tracking-wider transition-all duration-200 ${
            activeTab === 'preview' ? 'bg-white text-brand shadow-sm' : 'text-textSoft hover:text-textMain'
          }`}>Preview</button>
        <button onClick={() => setActiveTab('code')}
          className={`rounded-[14px] px-5 py-2.5 font-brand text-xs font-black uppercase tracking-wider transition-all duration-200 ${
            activeTab === 'code' ? 'bg-white text-brand shadow-sm' : 'text-textSoft hover:text-textMain'
          }`}>Code</button>
      </div>

      {/* Ribbon Tabs */}
      <div className="rounded-xl border border-borderLight bg-surface/40 dark:bg-white/[0.03] overflow-hidden">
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
            <div className="flex flex-wrap items-center gap-4">
              <ToggleRow label="Auto Width" val={config.autoWidth} onChange={v => setConfig(p => ({ ...p, autoWidth: v }))} />
              <ToggleRow label="Fit Container" val={config.fitContainer} onChange={v => setConfig(p => ({ ...p, fitContainer: v }))} />
              <div className="flex items-center gap-1.5">
                <span className="text-[10px] font-bold text-textFaint uppercase">Cell Size:</span>
                {['text-xs', 'text-sm', 'text-base'].map(s => (
                  <button key={s} onClick={() => setConfig(p => ({ ...p, cellFontSize: s }))}
                    className={`rounded-md px-2 py-1 text-[10px] font-bold uppercase tracking-wider transition-all ${
                      config.cellFontSize === s ? 'bg-brand text-white' : 'bg-surfaceSoft text-textFaint'
                    }`}>{s === 'text-xs' ? 'XS' : s === 'text-sm' ? 'SM' : 'MD'}</button>
                ))}
              </div>
              <ToggleRow label="Bold" val={config.cellBold} onChange={v => setConfig(p => ({ ...p, cellBold: v }))} />
              <ToggleRow label="Italic" val={config.cellItalic} onChange={v => setConfig(p => ({ ...p, cellItalic: v }))} />
              <div className="flex items-center gap-1.5">
                <span className="text-[10px] font-bold text-textFaint uppercase">Row:</span>
                {['striped', 'glass'].map(s => (
                  <button key={s} onClick={() => setConfig(p => ({ ...p, rowStyle: s }))}
                    className={`rounded-md px-2.5 py-1 text-[10px] font-bold uppercase tracking-wider transition-all ${
                      config.rowStyle === s ? 'bg-brand text-white' : 'bg-surfaceSoft text-textFaint'
                    }`}>{s}</button>
                ))}
              </div>
              <ToggleRow label="Sortable" val={config.sortable} onChange={v => setConfig(p => ({ ...p, sortable: v }))} />
              <ToggleRow label="Searchable" val={config.searchable} onChange={v => setConfig(p => ({ ...p, searchable: v }))} />
              <ToggleRow label="Selectable" val={config.selectable} onChange={v => setConfig(p => ({ ...p, selectable: v }))} />
              <div className="flex items-center gap-1.5">
                <span className="text-[10px] font-bold text-textFaint uppercase">Export:</span>
                  {[
                    { k: 'csv', l: 'CSV' },
                    { k: 'excel', l: 'Excel' },
                    { k: 'pdf', l: 'PDF' },
                  ].map(({ k, l }) => (
                  <button key={k} onClick={() => setConfig(p => ({
                    ...p,
                    exportFormats: p.exportFormats.includes(k)
                      ? p.exportFormats.filter(f => f !== k)
                      : [...p.exportFormats, k]
                  }))}
                    className={`rounded-md px-2 py-1 text-[10px] font-bold uppercase tracking-wider transition-all ${
                      config.exportFormats.includes(k) ? 'bg-brand text-white' : 'bg-surfaceSoft text-textFaint'
                    }`}>{l}</button>
                ))}
              </div>
            </div>
          )}
          {ribbonTab === 'editing' && (
            <div className="flex flex-wrap items-center gap-4">
              <ToggleRow label="Editable" val={config.editable} onChange={v => setConfig(p => ({ ...p, editable: v }))} />
              <ToggleRow label="Allow Add" val={config.addable} onChange={v => setConfig(p => ({ ...p, addable: v }))} />
              {config.addable && (
                <div className="flex items-center gap-1.5">
                  <span className="text-[10px] font-bold text-textFaint uppercase">Add Mode:</span>
                  {[['modal', 'Modal'], ['inline', 'Inline']].map(([k, l]) => (
                    <button key={k} onClick={() => setConfig(p => ({ ...p, addRowMode: k }))}
                      className={`rounded-md px-2.5 py-1 text-[10px] font-bold uppercase tracking-wider transition-all ${
                        config.addRowMode === k ? 'bg-brand text-white' : 'bg-surfaceSoft text-textFaint'
                      }`}>{l}</button>
                  ))}
                </div>
              )}
              <ToggleRow label="Confirm Delete" val={config.confirmDelete} onChange={v => setConfig(p => ({ ...p, confirmDelete: v }))} />
              <ToggleRow label="Confirm Edit" val={config.confirmEdit} onChange={v => setConfig(p => ({ ...p, confirmEdit: v }))} />
            </div>
          )}
          {ribbonTab === 'columns' && (
            <div className="flex flex-wrap gap-2 max-h-40 overflow-x-hidden overflow-y-auto">
              {columns.map(col => {
                const ov = colOverrides[col.field] || {}
                const isHidden = hiddenCols.includes(col.field)
                const isSticky = stickyCols.includes(col.field)
                const isEditable = col.editable !== false
                const isFilterable = colOverrides[col.field]?.filterable !== false
                return (
                  <div key={col.field} className="flex items-center gap-1 bg-surfaceSoft/50 rounded-lg px-2.5 py-1.5 border border-borderLight/30">
                    <button onClick={() => setHiddenCols(prev => isHidden ? prev.filter(f => f !== col.field) : [...prev, col.field])}
                      className={`p-0.5 rounded ${isHidden ? 'text-red-400' : 'text-textFaint'} hover:text-textSoft`}>
                      {isHidden ? <FiEyeOff size={11} /> : <FiEye size={11} />}
                    </button>
                    <button onClick={() => setStickyCols(prev => isSticky ? prev.filter(f => f !== col.field) : [...prev, col.field])}
                      className={`p-0.5 rounded ${isSticky ? 'text-brand' : 'text-textFaint'} hover:text-textSoft`}>
                      {isSticky ? '📌' : '📍'}
                    </button>
                    <button onClick={() => updateColOverride(col.field, 'editable', !isEditable)}
                      className={`p-0.5 rounded ${isEditable ? 'text-emerald-500' : 'text-textFaint'} hover:text-textSoft`}>
                      {isEditable ? '✏️' : '🔒'}
                    </button>
                    <button onClick={() => updateColOverride(col.field, 'filterable', !isFilterable)}
                      className={`p-0.5 rounded ${isFilterable ? 'text-brand' : 'text-textFaint'} hover:text-textSoft`}>
                      <FiFilter size={11} />
                    </button>
                    <span className={`text-[10px] font-bold whitespace-nowrap ${isHidden ? 'line-through text-textFaint' : 'text-textSoft'}`}>{col.header}</span>
                    {!isHidden && (
                      <>
                        <input value={ov.header ?? ''} onChange={e => updateColOverride(col.field, 'header', e.target.value)}
                          placeholder="Rename" className="w-20 rounded border border-borderLight bg-surface/60 dark:bg-white/[0.06] px-1.5 py-0.5 text-[10px] outline-none" />
                        <input value={ov.width ?? ''} onChange={e => updateColOverride(col.field, 'width', e.target.value ? Number(e.target.value) : undefined)}
                          placeholder="W" className="w-10 rounded border border-borderLight bg-surface/60 dark:bg-white/[0.06] px-1 py-0.5 text-[10px] outline-none text-center" />
                      </>
                    )}
                  </div>
                )
              })}
            </div>
          )}
          {ribbonTab === 'group' && (
            <div className="flex items-center gap-3">
              <span className="text-[10px] font-bold text-textFaint uppercase whitespace-nowrap">Group By:</span>
              <select value={config.groupBy || ''} onChange={e => setConfig(p => ({ ...p, groupBy: e.target.value || null }))}
                className="input-field font-brand appearance-none text-xs py-1.5 cursor-pointer focus:border-brand focus:ring-2 focus:ring-brand/20">
                <option value="">— None —</option>
                {availableGroupBy.map(f => (
                  <option key={f} value={f}>{jsonInput.columns.find(c => c.field === f)?.header || f}</option>
                ))}
              </select>
              {config.groupBy && (
                <Button variant="ghost" size="sm" onClick={() => setConfig(p => ({ ...p, groupBy: null }))}>Clear</Button>
              )}
            </div>
          )}
        </div>
      </div>

      {activeTab === 'preview' ? (
        jsonError ? (
          <div className="rounded-xl border border-red-300 bg-red-50 dark:bg-red-900/10 p-8 text-center">
            <p className="font-bold text-red-500 text-sm">Invalid JSON</p>
            <p className="text-xs text-red-400 mt-1">{jsonError}</p>
          </div>
        ) : visibleColumns.length === 0 ? (
          <div className="rounded-xl border border-borderLight bg-surface/40 p-8 text-center">
            <p className="text-textFaint text-sm">All columns are hidden. Unhide some to see data.</p>
          </div>
        ) : (
          <div className="overflow-hidden rounded-xl border border-borderLight">
            <DataGrid
              data={jsonInput.data}
              columns={visibleColumns}
              autoWidth={config.autoWidth}
              fitContainer={config.fitContainer}
              cellFontSize={config.cellFontSize}
              cellBold={config.cellBold}
              cellItalic={config.cellItalic}
              rowStyle={config.rowStyle}
              sortable={config.sortable}
              searchable={config.searchable}
              filterable={config.filterable}
              exportFormats={config.exportFormats}
              editable={config.editable}
              addable={config.addable}
              selectable={config.selectable}
              addRowMode={config.addRowMode}
              confirmDelete={config.confirmDelete}
              confirmEdit={config.confirmEdit}
              groupBy={config.groupBy}
              stickyColumns={stickyCols}
            />
          </div>
        )
      ) : (
        <div className="rounded-xl border border-borderLight overflow-hidden">
          <CodeBlock code={generateCode()} language="jsx" />
        </div>
      )}
    </div>
  )
}

function ToggleRow({ label, val, onChange }) {
  return (
    <div className="flex items-center gap-2">
      <span className="text-[10px] font-bold text-textFaint uppercase tracking-wider whitespace-nowrap">{label}</span>
      <button onClick={() => onChange(!val)}
        className={`relative w-7 h-3.5 rounded-full transition-colors overflow-hidden ${val ? 'bg-brand' : 'bg-borderLight'}`}>
        <span className={`absolute top-0.5 w-2.5 h-2.5 rounded-full bg-white transition-all ${val ? 'left-[16px]' : 'left-0.5'}`} />
      </button>
    </div>
  )
}

export default DataGridBuilder
