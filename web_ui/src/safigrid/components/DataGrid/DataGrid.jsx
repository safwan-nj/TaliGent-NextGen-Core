import { useState, useMemo, useRef, useCallback } from 'react'
import { FiEdit2, FiTrash2, FiCheck, FiX, FiChevronDown, FiChevronRight, FiFilter, FiPlus, FiDownload, FiColumns, FiGrid, FiSearch } from 'react-icons/fi'

const pageSizeOptions = [5, 10, 15, 25, 50]

const SortArrows = ({ direction }) => {
  if (!direction) return (
    <span className="ml-1.5 inline-flex flex-col text-[8px] leading-[1] opacity-30">
      <span className="text-brand">▲</span><span className="text-brand">▼</span>
    </span>
  )
  return <span className="ml-1.5 inline-flex text-[11px] text-brand font-black">{direction === 'asc' ? '▲' : '▼'}</span>
}

const FilterPopover = ({ column, filters, onFilterChange, onClose }) => {
  const val = filters[column.field] || ''
  return (
    <div className="absolute top-full left-0 z-20 mt-1 w-64 animate-fade-in" onClick={e => e.stopPropagation()}>
      <div className="glass-menu p-3 border-borderLight">
        <p className="font-brand text-[9px] font-black uppercase tracking-wider text-textSoft mb-2">Filter by {column.header}</p>
        <input className="w-full rounded-xl border border-borderLight bg-surface/60 px-3 py-2 text-sm text-textMain outline-none focus:border-brand placeholder:text-textFaint" placeholder={`Search ${column.header}...`}
          value={val} onChange={e => onFilterChange(column.field, e.target.value)} autoFocus />
        <div className="flex gap-1.5 mt-2">
          <button onClick={() => { onFilterChange(column.field, ''); onClose() }}
            className="flex-1 rounded-xl bg-surfaceSoft px-3 py-1.5 text-[10px] font-bold text-textFaint transition-all hover:bg-brandBg hover:text-brand">Clear</button>
          <button onClick={onClose}
            className="flex-1 rounded-xl bg-surfaceSoft px-3 py-1.5 text-[10px] font-bold text-textFaint transition-all hover:bg-brandBg hover:text-brand">Done</button>
        </div>
      </div>
    </div>
  )
}

const ColumnMenu = ({ columns, visible, onToggle, onClose, onExportCSV, onExportPDF, onExportExcel, exportFormats }) => {
  const exportButtons = {
    csv: { label: 'Export CSV', fn: onExportCSV },
    excel: { label: 'Export Excel (XLS)', fn: onExportExcel },
    pdf: { label: 'Export PDF', fn: onExportPDF },
  }
  return (
    <div className="absolute top-full right-0 z-20 mt-1 w-60 animate-fade-in" onClick={e => e.stopPropagation()}>
      <div className="glass-menu p-3 border-borderLight">
        <p className="mb-2 font-brand text-[9px] font-black uppercase tracking-wider text-textFaint">Toggle Columns</p>
        <div className="flex flex-col gap-0.5 max-h-48 overflow-y-auto">
          {columns.map(col => (
            <label key={col.field}
              className="flex cursor-pointer items-center gap-2.5 rounded-lg px-2 py-1.5 transition-all hover:bg-surfaceSoft">
              <input type="checkbox" checked={visible[col.field] !== false} onChange={() => onToggle(col.field)}
                className="h-3.5 w-3.5 accent-brand rounded" />
              <span className="font-brand text-sm text-textMain">{col.header}</span>
            </label>
          ))}
        </div>
        {exportFormats.length > 0 && (
          <div className="border-t border-borderLight mt-2 pt-2 space-y-1">
            {exportFormats.map(fmt => {
              const btn = exportButtons[fmt]
              if (!btn) return null
              return (
                <button key={fmt} onClick={() => { btn.fn(); onClose() }}
                  className="w-full rounded-lg bg-surfaceSoft px-3 py-1.5 text-[10px] font-bold text-textFaint transition-all hover:bg-brandBg hover:text-brand flex items-center justify-center gap-1.5">
                  <FiDownload size={12} /> {btn.label}
                </button>
              )
            })}
          </div>
        )}
        <button onClick={onClose}
          className="mt-1.5 w-full rounded-lg bg-surfaceSoft px-3 py-1.5 text-[10px] font-bold text-textFaint transition-all hover:bg-brandBg hover:text-brand">Done</button>
      </div>
    </div>
  )
}

const CellEditor = ({ value, onChange, onKeyDown, col, autoFocus }) => {
  const type = col?.type || 'text'
  const baseClass = 'w-full rounded-lg border-2 border-brand bg-surface px-2 py-1 text-sm outline-none shadow-sm text-textMain'
  if (type === 'number') {
    return <input type="number" className={baseClass} value={value ?? ''} onChange={e => onChange(e.target.value)} onKeyDown={onKeyDown} autoFocus={autoFocus} />
  }
  if (type === 'date') {
    return <input type="date" className={baseClass} value={value ?? ''} onChange={e => onChange(e.target.value)} onKeyDown={onKeyDown} autoFocus={autoFocus} />
  }
  if (type === 'select' && col.options) {
    return (
      <select className={baseClass + ' appearance-none'} value={value ?? ''} onChange={e => onChange(e.target.value)} onKeyDown={onKeyDown} autoFocus={autoFocus}>
        <option value="">—</option>
        {col.options.map(opt => <option key={opt} value={opt}>{opt}</option>)}
      </select>
    )
  }
  return <input type="text" className={baseClass} value={value ?? ''} onChange={e => onChange(e.target.value)} onKeyDown={onKeyDown} autoFocus={autoFocus} />
}

const DataGrid = ({
  data = [],
  columns = [],
  pageSize: initialPageSize = 10,
  sortable = true,
  searchable = true,
  filterable = true,
  resizable = true,
  defaultBorders = true,
  striped = true,
  groupable = true,
  editable = true,
  addable = true,
  selectable = true,
  addRowMode = 'inline',
  defaultColumnWidth = 150,
  maxColumnWidth = 400,
  autoWidth = false,
  stickyColumns = [],
  rowStyle = 'striped',
  className = '',
  exportFormats = ['csv', 'excel', 'pdf'],
  pageSizeSelector = true,
  fitContainer = false,
  cellFontSize = 'text-sm',
  cellBold = false,
  cellItalic = false,
}) => {
  const [pageSize, setPageSize] = useState(initialPageSize)
  const [sortConfig, setSortConfig] = useState({ key: null, direction: null })
  const [currentPage, setCurrentPage] = useState(1)
  const [globalFilter, setGlobalFilter] = useState('')
  const [filters, setFilters] = useState({})
  const [visibleColumns, setVisibleColumns] = useState({})
  const [columnWidths, setColumnWidths] = useState({})
  const [columnOrder, setColumnOrder] = useState(null)
  const [openFilter, setOpenFilter] = useState(null)
  const [openColumnMenu, setOpenColumnMenu] = useState(null)
  const [expandedRows, setExpandedRows] = useState(new Set())
  const [groupBy, setGroupBy] = useState(null)
  const [localData, setLocalData] = useState(() => [...data])
  const [editingRowId, setEditingRowId] = useState(null)
  const [editFormData, setEditFormData] = useState({})
  const [showBorders, setShowBorders] = useState(defaultBorders)
  const [selectedRows, setSelectedRows] = useState(new Set())
  const [pendingDelete, setPendingDelete] = useState(null)
  const [pendingEdit, setPendingEdit] = useState(null)
  const [addModalOpen, setAddModalOpen] = useState(false)
  const [addFormData, setAddFormData] = useState({})
  const [dragOverGroup, setDragOverGroup] = useState(false)
  const dragFieldRef = useRef(null)
  const resizingRef = useRef(null)
  const dragColRef = useRef(null)
  const colWidthsRef = useRef(columnWidths)
  colWidthsRef.current = columnWidths

  const orderedColumns = useMemo(() => {
    if (!columnOrder) return columns
    return columnOrder.map(idx => columns[idx]).filter(Boolean)
  }, [columns, columnOrder])

  const activeColumns = useMemo(() =>
    orderedColumns.filter(col => visibleColumns[col.field] !== false),
    [orderedColumns, visibleColumns]
  )

  const processedData = useMemo(() => {
    let result = [...localData]
    if (globalFilter) {
      const q = globalFilter.toLowerCase()
      result = result.filter(row => columns.some(col => String(row[col.field] ?? '').toLowerCase().includes(q)))
    }
    Object.entries(filters).forEach(([field, val]) => {
      if (!val) return
      result = result.filter(row => String(row[field] ?? '').toLowerCase().includes(val.toLowerCase()))
    })
    if (sortConfig.key && sortConfig.direction) {
      result.sort((a, b) => {
        const aVal = a[sortConfig.key]; const bVal = b[sortConfig.key]
        if (aVal == null) return 1; if (bVal == null) return -1
        if (typeof aVal === 'string') return sortConfig.direction === 'asc' ? aVal.localeCompare(bVal) : bVal.localeCompare(aVal)
        return sortConfig.direction === 'asc' ? aVal - bVal : bVal - aVal
      })
    }
    return result
  }, [localData, globalFilter, filters, sortConfig])

  const groupedData = useMemo(() => {
    if (!groupBy) return null
    const groups = {}
    processedData.forEach(row => {
      const key = row[groupBy] ?? '(empty)'
      if (!groups[key]) groups[key] = []
      groups[key].push(row)
    })
    return groups
  }, [processedData, groupBy])

  const totalPages = Math.max(1, Math.ceil(processedData.length / pageSize))
  const paginatedData = processedData.slice((currentPage - 1) * pageSize, currentPage * pageSize)

  const allSelected = useMemo(() => {
    if (paginatedData.length === 0) return false
    return paginatedData.every(r => selectedRows.has(r.id))
  }, [paginatedData, selectedRows])

  // Calculate sticky column offsets
  const stickyStyles = useMemo(() => {
    const styles = {}
    if (!stickyColumns.length) return styles
    let left = 0
    const cols = columnOrder ? columnOrder.map(i => columns[i]) : columns
    const visibleOrdered = cols.filter(c => visibleColumns[c.field] !== false)
    for (const col of visibleOrdered) {
      if (stickyColumns.includes(col.field)) {
        const w = columnWidths[col.field] || col.defaultWidth || defaultColumnWidth
        styles[col.field] = { position: 'sticky', left, zIndex: 2, minWidth: w }
        left += w
      }
    }
    return styles
  }, [stickyColumns, columns, columnOrder, visibleColumns, columnWidths, defaultColumnWidth])

  const handleSort = (key) => {
    if (!sortable) return
    setSortConfig(prev => ({
      key,
      direction: prev.key === key && prev.direction === 'asc' ? 'desc'
        : prev.key === key && prev.direction === 'desc' ? null : 'asc',
    }))
  }

  const handleFilterChange = (field, val) => { setFilters(prev => ({ ...prev, [field]: val })); setCurrentPage(1) }
  const handleColumnToggle = (field) => setVisibleColumns(prev => ({ ...prev, [field]: prev[field] === false ? true : false }))

  const handleResizeStart = useCallback((e, col) => {
    e.preventDefault(); e.stopPropagation()
    const startX = e.clientX
    const startWidth = colWidthsRef.current[col.field] || (col.defaultWidth || defaultColumnWidth)
    resizingRef.current = true
    const handleMouseMove = (ev) => {
      if (!resizingRef.current) return
      const maxW = col.maxWidth || maxColumnWidth
      setColumnWidths(prev => ({ ...prev, [col.field]: Math.max(80, Math.min(maxW, startWidth + ev.clientX - startX)) }))
    }
    const handleMouseUp = () => {
      resizingRef.current = false
      window.removeEventListener('mousemove', handleMouseMove)
      window.removeEventListener('mouseup', handleMouseUp)
    }
    window.addEventListener('mousemove', handleMouseMove)
    window.addEventListener('mouseup', handleMouseUp)
  }, [defaultColumnWidth, maxColumnWidth])

  const handleHeaderDragStart = (field) => { dragFieldRef.current = field }
  const handleGroupDrop = (e) => {
    e.preventDefault()
    setDragOverGroup(false)
    if (dragFieldRef.current) {
      setGroupBy(dragFieldRef.current)
      dragFieldRef.current = null
    }
  }

  const doDeleteRow = (id) => {
    setLocalData(prev => prev.filter(r => r.id !== id))
    setSelectedRows(prev => { const n = new Set(prev); n.delete(id); return n })
    setPendingDelete(null)
  }

  const handleDeleteClick = (id) => {
    if (confirmDelete) { setPendingDelete(id) }
    else { doDeleteRow(id) }
  }

  const handleDeleteSelected = () => {
    setLocalData(prev => prev.filter(r => !selectedRows.has(r.id)))
    setSelectedRows(new Set())
  }

  // --- Row Editing ---
  const startEditing = (row) => {
    setEditingRowId(row.id)
    const form = {}
    activeColumns.forEach(col => { form[col.field] = row[col.field] ?? '' })
    setEditFormData(form)
  }

  const saveEditing = () => {
    if (editingRowId == null) return
    if (confirmEdit) {
      setPendingEdit({ id: editingRowId, data: editFormData })
    } else {
      setLocalData(prev => prev.map(r => r.id === editingRowId ? { ...r, ...editFormData } : r))
      setEditingRowId(null)
      setEditFormData({})
    }
  }

  const cancelEditing = () => {
    setEditingRowId(null)
    setEditFormData({})
  }

  // --- Add Row ---
  const openAddModal = () => {
    const form = {}
    columns.forEach(col => { form[col.field] = '' })
    setAddFormData(form)
    setAddModalOpen(true)
  }

  const submitAddModal = () => {
    const newId = localData.length > 0 ? Math.max(...localData.map(r => r.id)) + 1 : 1
    setLocalData(prev => [...prev, { id: newId, _new: true, ...addFormData }])
    setAddModalOpen(false)
    setAddFormData({})
    setCurrentPage(Math.max(1, Math.ceil((localData.length + 1) / pageSize)))
  }

  const handleAddRowInline = () => {
    const newId = localData.length > 0 ? Math.max(...localData.map(r => r.id)) + 1 : 1
    const newRow = { id: newId, _new: true }
    columns.forEach(col => { newRow[col.field] = '' })
    setLocalData(prev => [...prev, newRow])
    setCurrentPage(Math.max(1, Math.ceil((localData.length + 1) / pageSize)))
    startEditing({ id: newId, ...newRow })
  }

  const handleAddRow = () => {
    if (addRowMode === 'modal') { openAddModal() }
    else { handleAddRowInline() }
  }

  const toggleExpand = (id) => setExpandedRows(prev => { const n = new Set(prev); n.has(id) ? n.delete(id) : n.add(id); return n })
  const toggleSelect = (id) => setSelectedRows(prev => { const n = new Set(prev); n.has(id) ? n.delete(id) : n.add(id); return n })

  const toggleSelectAll = () => {
    if (allSelected) {
      setSelectedRows(prev => { const n = new Set(prev); paginatedData.forEach(r => n.delete(r.id)); return n })
    } else {
      setSelectedRows(prev => { const n = new Set(prev); paginatedData.forEach(r => n.add(r.id)); return n })
    }
  }

  const exportCSV = () => {
    const headers = activeColumns.map(c => c.header)
    const rows = processedData.map(row => activeColumns.map(c => {
      const val = row[c.field]
      const str = val != null ? String(val) : ''
      return str.includes(',') || str.includes('"') ? `"${str.replace(/"/g, '""')}"` : str
    }))
    const csv = [headers.join(','), ...rows.map(r => r.join(','))].join('\n')
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a'); a.href = url; a.download = 'export.csv'; a.click()
    URL.revokeObjectURL(url)
  }

  const exportExcel = () => {
    const headers = activeColumns.map(c => c.header)
    const rows = processedData.map(row => activeColumns.map(c => row[c.field] ?? ''))
    let xml = '<?xml version="1.0" encoding="UTF-8"?><?mso-application progid="Excel.Sheet"?>'
    xml += '<Workbook xmlns="urn:schemas-microsoft-com:office:spreadsheet" xmlns:ss="urn:schemas-microsoft-com:office:spreadsheet">'
    xml += '<Worksheet ss:Name="Data"><Table>'
    xml += '<Row>' + headers.map(h => `<Cell><Data ss:Type="String">${String(h).replace(/&/g,'&amp;').replace(/</g,'&lt;')}</Data></Cell>`).join('') + '</Row>'
    rows.forEach(row => {
      xml += '<Row>' + row.map(v => {
        const s = v != null ? String(v) : ''
        const isNum = /^\d+(\.\d+)?$/.test(s)
        return `<Cell><Data ss:Type="${isNum ? 'Number' : 'String'}">${s.replace(/&/g,'&amp;').replace(/</g,'&lt;')}</Data></Cell>`
      }).join('') + '</Row>'
    })
    xml += '</Table></Worksheet></Workbook>'
    const blob = new Blob([xml], { type: 'application/vnd.ms-excel' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a'); a.href = url; a.download = 'export.xls'; a.click()
    URL.revokeObjectURL(url)
  }

  const exportPDF = () => {
    const headers = activeColumns.map(c => c.header)
    const rows = processedData.map(row => activeColumns.map(c => row[c.field] ?? '—'))
    const brandColor = getComputedStyle(document.documentElement).getPropertyValue('--color-brand').trim() || '#e50075'
    let html = '<!DOCTYPE html><html><head><meta charset="utf-8"><title>DataGrid Export</title>'
    html += `<style>body{font-family:"SFProDisplay-Regular",system-ui,sans-serif;padding:20px}table{width:100%;border-collapse:collapse;font-size:13px}th{background:${brandColor};color:#fff;padding:10px 12px;text-align:left;font-size:11px;text-transform:uppercase}td{padding:8px 12px;border-bottom:1px solid #e2e8f0}tr:nth-child(even){background:#f8fafc}@media print{body{padding:0}}h2{margin-bottom:10px;color:#1e293b}</style>`
    html += `</head><body><h2>Data Export</h2><table><thead><tr>${headers.map(h => `<th>${String(h).replace(/</g,'&lt;')}</th>`).join('')}</tr></thead><tbody>`
    rows.forEach(row => { html += '<tr>' + row.map(v => `<td>${v != null ? String(v).replace(/</g,'&lt;') : ''}</td>`).join('') + '</tr>' })
    html += '</tbody></table></body></html>'
    const win = window.open('', '_blank')
    if (win) { win.document.write(html); win.document.close(); win.focus(); setTimeout(() => win.print(), 500) }
  }

  const handlePageSizeChange = (newSize) => { setPageSize(newSize); setCurrentPage(1) }

  const getColWidth = (col) => {
    if (columnWidths[col.field]) return columnWidths[col.field]
    if (col.defaultWidth) return col.defaultWidth
    return defaultColumnWidth
  }

const getRowBgClass = (rowIdx, isSelected) => {
  if (isSelected) return 'bg-brandBg/70 dark:bg-white/[0.1]'
  if (rowStyle === 'striped') {
    const isEven = rowIdx % 2 === 0
    return isEven
      ? 'bg-brandBg/60 dark:bg-white/[0.08]'
      : 'bg-white/70 dark:bg-white/[0.02]'
  }
  if (rowStyle === 'glass') return 'bg-surface/20 dark:bg-white/[0.04]'
  if (striped && rowIdx % 2 === 1 && showBorders) return 'bg-surfaceSoft/40 dark:bg-white/[0.02]'
  return ''
}

  const bordersClass = showBorders ? 'border-b border-borderLight/60' : 'border-b border-transparent'
  const headerBorder = showBorders ? 'border-b-2 border-borderLight/60' : 'border-b-2 border-transparent'

  const renderResizeHandle = (col, colIdx) => {
    if (!resizable || colIdx >= activeColumns.length - 1) return null
    return (
      <div className="absolute right-0 top-0 h-full w-2 cursor-col-resize z-10 group/resize"
        onMouseDown={e => handleResizeStart(e, col)}>
        <div className="mx-auto h-full w-[3px] rounded-full bg-borderLight transition-colors group-hover/resize:bg-brand/50" />
      </div>
    )
  }

  const renderCellValue = (row, col) => {
    const val = row[col.field]
    if (col.render) return col.render(val, row)
    if (val == null || val === '') return <span className="text-textFaint">—</span>
    return String(val)
  }

  const renderRows = (rows) => rows.map((row, rowIdx) => {
    const isSelected = selectedRows.has(row.id)
    const isNew = row._new
    const isEditing = editingRowId === row.id
    const rowBg = getRowBgClass(rowIdx, isSelected)

    return (
      <tbody key={row.id || rowIdx}>
        <tr className={`group transition-all duration-150 bg-surface/40 dark:bg-white/[0.02] ${rowBg} ${bordersClass} hover:bg-brandBg/30 dark:hover:bg-white/[0.06]`}>
          {selectable && (
            <td className="w-10 px-2 text-center align-middle">
              <input type="checkbox" checked={isSelected} onChange={() => toggleSelect(row.id)}
                className="h-4 w-4 accent-brand rounded transition-all" disabled={isEditing} />
            </td>
          )}
          {row.subRows && (
            <td className="w-10 px-2 text-center align-middle">
              <button onClick={() => toggleExpand(row.id)}
                className="flex h-7 w-7 items-center justify-center rounded-full text-textFaint transition-all hover:bg-brandBg hover:text-brand">
                {expandedRows.has(row.id) ? <FiChevronDown size={14} /> : <FiChevronRight size={14} />}
              </button>
            </td>
          )}
          {activeColumns.map((col) => {
            const width = getColWidth(col)
            const isSticky = stickyColumns.includes(col.field)
            const stickyStyle = stickyStyles[col.field] || {}
            return (
              <td key={col.field}
                  className={`px-4 py-3 font-brand ${cellFontSize} text-textMain overflow-hidden relative ${cellBold ? 'font-bold' : ''} ${cellItalic ? 'italic' : ''} ${
                  isNew ? 'bg-emerald-50/50 dark:bg-emerald-900/20' : ''
                } ${autoWidth ? 'max-w-[300px] break-words' : ''} ${
                  isSticky ? 'bg-surface/30 dark:bg-slate-900/30 backdrop-blur-lg z-[3] border-2 border-borderLight' : ''
                }`}
                style={{
                  ...(width && !isSticky && !autoWidth && !fitContainer ? { width, minWidth: width, maxWidth: col.maxWidth || maxColumnWidth } : {}),
                  ...(isSticky ? { ...stickyStyle, zIndex: 3 } : {}),
                }}>
                {isEditing && col.editable !== false ? (
                  <CellEditor
                    col={col}
                    value={editFormData[col.field] ?? ''}
                    onChange={val => setEditFormData(prev => ({ ...prev, [col.field]: val }))}
                    onKeyDown={e => {
                      if (e.key === 'Enter') saveEditing()
                      if (e.key === 'Escape') cancelEditing()
                    }}
                    autoFocus={col === activeColumns[0]}
                  />
                ) : (
                  renderCellValue(row, col)
                )}
                {renderResizeHandle(col, activeColumns.indexOf(col))}
              </td>
            )
          })}
          {editable && (
            <td className="w-20 px-1 text-center align-middle">
              <div className="flex items-center justify-center gap-1">
                {isEditing ? (
                    <>
                      <button onClick={saveEditing}
                        className="flex h-7 w-7 items-center justify-center rounded-lg text-emerald-600 transition-all hover:bg-emerald-50 hover:text-emerald-700" title="Save">
                        <FiCheck size={15} />
                      </button>
                      <button onClick={cancelEditing}
                        className="flex h-7 w-7 items-center justify-center rounded-lg text-textFaint transition-all hover:bg-red-50 hover:text-red-500" title="Cancel">
                        <FiX size={15} />
                      </button>
                    </>
                ) : (
                  <>
                    <button onClick={() => startEditing(row)}
                      className="flex h-7 w-7 items-center justify-center rounded-lg text-textFaint transition-all hover:bg-brand/10 hover:text-brand" title="Edit row">
                      <FiEdit2 size={13} />
                    </button>
                    <button onClick={() => handleDeleteClick(row.id)}
                      className="flex h-7 w-7 items-center justify-center rounded-lg text-textFaint transition-all hover:bg-red-50 hover:text-red-500" title="Delete row">
                      <FiTrash2 size={13} />
                    </button>
                  </>
                )}
              </div>
            </td>
          )}
        </tr>
        {row.subRows?.length > 0 && (
          <tr key={`${row.id}-sub`}>
            <td colSpan={activeColumns.length + (selectable ? 1 : 0) + (editable ? 1 : 0) + (row.subRows ? 1 : 0)} className="p-0">
              <div className="overflow-hidden transition-all duration-300" style={{ maxHeight: expandedRows.has(row.id) ? 500 : 0 }}>
                <div className="border-t border-borderLight bg-surfaceSoft/70 px-10 py-4">
                  <div className="flex flex-col gap-2">
                    {row.subRows.map((sub, i) => (
                      <div key={i} className="flex gap-6 rounded-xl bg-surface px-4 py-2 shadow-sm">
                        {Object.entries(sub).filter(([k]) => k !== 'id').map(([key, val]) => (
                          <span key={key} className="font-brand text-xs text-textSoft">
                            <span className="font-black text-textFaint uppercase">{key}: </span>{String(val)}
                          </span>
                        ))}
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </td>
          </tr>
        )}
      </tbody>
    )
  })

  const renderGrouped = () => {
    if (!groupedData) return renderRows(paginatedData)
    return Object.entries(groupedData).map(([key, rows]) => (
      <tbody key={key}>
    <tr className="bg-brandBg/60">
      <td colSpan={activeColumns.length + (editable ? 1 : 0) + (selectable ? 1 : 0)} className="px-4 py-2.5">
        <span className="font-brand text-xs font-black uppercase tracking-wider text-brand">
              {key} <span className="ml-1 text-[10px] font-bold text-textFaint">({rows.length})</span>
            </span>
          </td>
        </tr>
        {rows.slice((currentPage - 1) * pageSize, currentPage * pageSize).map((row, rowIdx) => (
          <tr key={row.id || rowIdx}
            className={`${getRowBgClass(rowIdx, false)} bg-surface/40 dark:bg-white/[0.02] ${bordersClass} transition-all duration-150 hover:bg-brandBg/30 dark:hover:bg-white/[0.06]`}>
            {selectable && <td className="w-10 px-2 text-center"><input type="checkbox" checked={selectedRows.has(row.id)} onChange={() => toggleSelect(row.id)} className="h-4 w-4 accent-brand rounded" /></td>}
            {activeColumns.map(col => (
              <td key={col.field} className={`px-4 py-3 font-brand text-sm text-textMain ${autoWidth ? 'max-w-[300px] break-words' : ''}`}>{renderCellValue(row, col)}</td>
            ))}
          </tr>
        ))}
      </tbody>
    ))
  }

  return (
    <div className={`datagrid-glass shadow-panel ${className}`}>
      <div className="datagrid-inner">
        {/* Toolbar */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-borderLight/50 px-4 py-3">
          <div className="flex items-center gap-2">
            {addable && (
              <button onClick={handleAddRow}
                className="inline-flex items-center gap-1.5 rounded-glassSm bg-brand px-4 py-2 text-xs font-black text-white shadow-sm transition-all hover:bg-brandDark active:scale-[0.97]">
                <FiPlus size={14} /> Add Row
              </button>
            )}
            {selectable && selectedRows.size > 0 && (
              <>
                <span className="font-brand text-[11px] text-textSoft font-bold">{selectedRows.size} selected</span>
                <button onClick={handleDeleteSelected}
                  className="rounded-glassSm bg-red-50 px-3 py-2 text-[10px] font-black text-red-600 transition-all hover:bg-red-100 dark:bg-red-900/20 dark:text-red-400 dark:hover:bg-red-900/30">
                  Delete Selected
                </button>
              </>
            )}
            {groupable && groupBy && (
              <button onClick={() => setGroupBy(null)}
                className="rounded-glassSm bg-surfaceSoft px-3 py-2 text-[10px] font-black uppercase tracking-wider text-textFaint transition-all hover:text-textSoft">
                Clear: <span className="text-brand">{groupBy}</span>
              </button>
            )}
            {groupable && groupBy && (
              <span className="font-brand text-[10px] text-textFaint font-bold hidden sm:inline">
                Drag a column header here to group by it
              </span>
            )}
          </div>
          <div className="flex items-center gap-2">
            {/* Search bar on the right */}
            {searchable && (
              <div className="relative min-w-[180px] max-w-[220px]">
                <FiSearch size={13} className="absolute left-3 top-1/2 -translate-y-1/2 text-textFaint pointer-events-none" />
                <input type="text" value={globalFilter} onChange={e => { setGlobalFilter(e.target.value); setCurrentPage(1) }}
                  placeholder="Search..."
                  className="w-full rounded-glassSm border border-borderLight bg-surface/60 pl-8 pr-3 py-2 text-xs font-brand text-textMain outline-none transition-all focus:border-brand focus:bg-surface/90 placeholder:text-textFaint" />
              </div>
            )}
            <button onClick={() => setColumnWidths({})}
              className="rounded-glassSm bg-surfaceSoft px-3 py-2 text-[10px] font-black uppercase tracking-wider text-textFaint transition-all hover:text-textSoft">
              Reset
            </button>
            <div className="relative">
              <button onClick={() => setOpenColumnMenu(openColumnMenu ? null : 'menu')}
                className="rounded-glassSm bg-surfaceSoft px-3 py-2 text-[10px] font-black uppercase tracking-wider text-textFaint transition-all hover:text-textSoft inline-flex items-center gap-1">
                <FiColumns size={12} /> Columns ▾
              </button>
              {openColumnMenu === 'menu' && (
                <ColumnMenu columns={columns} visible={visibleColumns} onToggle={handleColumnToggle}
                  onClose={() => setOpenColumnMenu(null)} onExportCSV={exportCSV} onExportExcel={exportExcel} onExportPDF={exportPDF} exportFormats={exportFormats} />
              )}
            </div>
          </div>
        </div>

        {/* Group drop zone */}
        {groupable && (
          <div
            onDragOver={e => { e.preventDefault(); setDragOverGroup(true) }}
            onDragLeave={e => { if (!e.currentTarget.contains(e.relatedTarget)) setDragOverGroup(false) }}
            onDrop={handleGroupDrop}
            className={`flex items-center gap-3 px-4 py-2 border-b border-borderLight/50 transition-all duration-200 ${
              dragOverGroup
                ? 'bg-brand/10 dark:bg-brand/20 border-brand/40'
                : groupBy
                  ? 'bg-surfaceSoft/50'
                  : 'bg-transparent'
            }`}>
            <FiGrid size={13} className={`flex-shrink-0 ${dragOverGroup ? 'text-brand' : groupBy ? 'text-brand' : 'text-textFaint'}`} />
            {groupBy ? (
              <div className="flex items-center gap-2 flex-1">
                <span className="font-brand text-[10px] font-black uppercase tracking-wider text-textFaint">Grouped by:</span>
                <span className="rounded-md bg-brand/10 px-2.5 py-1 font-brand text-[10px] font-black text-brand">
                  {columns.find(c => c.field === groupBy)?.header || groupBy}
                </span>
                <button onClick={() => setGroupBy(null)}
                  className="ml-1 rounded-full p-0.5 text-textFaint transition-all hover:bg-surfaceSoft hover:text-textMain">
                  <FiX size={12} />
                </button>
              </div>
            ) : (
              <span className={`font-brand text-[10px] font-bold transition-all ${
                dragOverGroup ? 'text-brand' : 'text-textFaint'
              }`}>
                {dragOverGroup ? 'Drop to group by this column' : 'Drag a column header here to group'}
              </span>
            )}
          </div>
        )}

        {/* Table with rounded cells */}
        <div className={`${fitContainer ? 'w-full' : 'overflow-x-auto'}`}>
          <div className={`${fitContainer ? 'w-full' : 'inline-block min-w-full'}`}>
          <table className={`w-full font-brand ${autoWidth && !fitContainer ? 'table-auto' : 'table-fixed'} border-separate`} style={{ borderSpacing: 0 }}>
            <thead>
              <tr>
                {selectable && (
                  <th className="w-10 px-2 py-5 text-center sticky left-0 z-10 bg-surface/30 dark:bg-slate-900/30 backdrop-blur-lg border-2 border-borderLight">
                    <input type="checkbox" checked={allSelected} onChange={toggleSelectAll}
                      className="h-4 w-4 accent-brand rounded transition-all" />
                  </th>
                )}
                {activeColumns.map((col, colIdx) => {
                  const isSorted = sortConfig.key === col.field
                  const width = getColWidth(col)
                  const isSticky = stickyColumns.includes(col.field)
                  const stickyStyle = stickyStyles[col.field] || {}
                  return (
                    <th key={col.field}
                      className={`px-4 py-5 text-left ${cellFontSize} font-black uppercase tracking-wider select-none group/th break-words overflow-hidden ${
                        sortable ? 'cursor-pointer' : ''
                      } ${isSorted ? 'text-brand' : 'text-textSoft'} bg-surface/30 dark:bg-slate-900/30 backdrop-blur-lg ${
                        isSticky ? 'border-2 border-borderLight' : ''
                      }`}

                      style={{
                        ...(width && !isSticky && !autoWidth && !fitContainer ? { width, minWidth: width, maxWidth: col.maxWidth || maxColumnWidth } : {}),
                        ...(isSticky ? stickyStyle : {}),
                      }}
                      draggable
                      onDragStart={() => handleHeaderDragStart(col.field)}
                      onDragOver={e => e.preventDefault()}
                      onDrop={() => {
                        if (dragFieldRef.current && dragFieldRef.current !== col.field) {
                          handleGroupDrop(e)
                        }
                      }}>
                      <div className="flex items-center gap-1">
                        <span className="flex items-center gap-0.5" onClick={() => handleSort(col.field)}>
                          {col.header}
                          {sortable && <SortArrows direction={sortConfig.key === col.field ? sortConfig.direction : null} />}
                        </span>
                        {filterable && col.filterable !== false && (
                          <div className="relative inline-flex">
                            <button onClick={e => { e.stopPropagation(); setOpenFilter(openFilter === col.field ? null : col.field) }}
                              className={`ml-0.5 flex h-6 w-6 items-center justify-center rounded-full transition-all hover:bg-brandBg ${filters[col.field] ? 'text-brand' : 'text-textFaint'}`}>
                              <FiFilter size={11} />
                            </button>
                            {openFilter === col.field && (
                              <FilterPopover column={col} filters={filters} onFilterChange={handleFilterChange} onClose={() => setOpenFilter(null)} />
                            )}
                          </div>
                        )}
                      </div>
                      {renderResizeHandle(col, colIdx)}
                    </th>
                  )
                })}
                {editable && <th className="w-20 px-1 py-5 text-center text-xs font-black uppercase tracking-wider text-textFaint bg-surface/80 dark:bg-slate-900/80 backdrop-blur-sm">Actions</th>}
              </tr>
            </thead>
            {groupBy ? renderGrouped() : renderRows(paginatedData)}
            {paginatedData.length === 0 && (
              <tbody>
                <tr>
                  <td colSpan={activeColumns.length + (editable ? 1 : 0) + (selectable ? 1 : 0)} className="px-4 py-16 text-center">
                    <div className="flex flex-col items-center gap-2">
                      <FiGrid size={32} className="text-textFaint" />
                      <span className="font-brand text-sm font-bold text-textFaint">No data available</span>
                      {addable && <button onClick={handleAddRow} className="btn-primary px-4 py-2 text-xs mt-2 inline-flex items-center gap-1"><FiPlus size={13} /> Add First Row</button>}
                    </div>
                  </td>
                </tr>
              </tbody>
            )}
          </table>
          </div>
        </div>

        {/* Footer */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-borderLight/50 px-4 py-3">
          <div className="flex items-center gap-4">
            <span className="font-brand text-[11px] font-bold text-textFaint">
              {processedData.length} row{processedData.length !== 1 ? 's' : ''}
              {Object.keys(filters).some(k => filters[k]) && ` (filtered from ${localData.length})`}
            </span>
            {pageSizeSelector && (
              <div className="flex items-center gap-2">
                <span className="font-brand text-[10px] font-bold text-textFaint">Rows/page:</span>
                <select value={pageSize} onChange={e => handlePageSizeChange(Number(e.target.value))}
                  className="rounded-lg border border-borderLight bg-surface px-2 py-1 text-[10px] font-bold text-textMain outline-none focus:border-brand">
                  {pageSizeOptions.map(n => <option key={n} value={n}>{n}</option>)}
                </select>
              </div>
            )}
            <label className="flex cursor-pointer items-center gap-1.5 select-none">
              <input type="checkbox" checked={showBorders} onChange={() => setShowBorders(v => !v)} className="h-3.5 w-3.5 accent-brand rounded" />
              <span className="font-brand text-[10px] font-bold text-textFaint">Borders</span>
            </label>
            {selectable && (
              <span className="font-brand text-[10px] font-bold text-textFaint">{selectedRows.size} selected</span>
            )}
          </div>
          {totalPages > 1 && (
            <div className="flex items-center gap-1.5">
              <button onClick={() => setCurrentPage(1)} disabled={currentPage === 1}
                className="flex h-8 w-8 items-center justify-center rounded-glassSm text-xs font-bold text-textFaint transition-all hover:bg-surfaceSoft disabled:opacity-30">««</button>
              <button onClick={() => setCurrentPage(p => Math.max(1, p - 1))} disabled={currentPage === 1}
                className="flex h-8 items-center gap-1 rounded-glassSm bg-surfaceSoft px-3 text-xs font-bold text-textMain transition-all disabled:opacity-30">‹ Prev</button>
              {Array.from({ length: Math.min(5, totalPages) }, (_, i) => {
                const start = Math.max(1, Math.min(currentPage - 2, totalPages - 4))
                const page = start + i
                if (page > totalPages) return null
                return (
                  <button key={page} onClick={() => setCurrentPage(page)}
                    className={`flex h-8 w-8 items-center justify-center rounded-glassSm text-xs font-bold transition-all ${page === currentPage ? 'bg-brand text-white shadow-sm' : 'text-textFaint hover:bg-surfaceSoft hover:text-textMain'}`}>
                    {page}
                  </button>
                )
              })}
              <button onClick={() => setCurrentPage(p => Math.min(totalPages, p + 1))} disabled={currentPage === totalPages}
                className="flex h-8 items-center gap-1 rounded-glassSm bg-surfaceSoft px-3 text-xs font-bold text-textMain transition-all disabled:opacity-30">Next ›</button>
              <button onClick={() => setCurrentPage(totalPages)} disabled={currentPage === totalPages}
                className="flex h-8 w-8 items-center justify-center rounded-glassSm text-xs font-bold text-textFaint transition-all hover:bg-surfaceSoft disabled:opacity-30">»»</button>
            </div>
          )}
        </div>
      </div>

      {/* Overlay modals — fixed position over entire viewport */}
      {pendingDelete != null && (
        <div className="fixed inset-0 z-[999] flex items-center justify-center" onClick={() => setPendingDelete(null)}>
          <div className="absolute inset-0 bg-black/40 backdrop-blur-sm" />
          <div className="relative glass-modal p-5 rounded-glassSm animate-fade-in max-w-sm w-full mx-4" onClick={e => e.stopPropagation()}>
            <p className="font-brand text-sm font-black text-textMain mb-1">Delete Row</p>
            <p className="font-brand text-xs text-textSoft mb-4">Are you sure? This action cannot be undone.</p>
              <div className="flex gap-2">
                <button onClick={() => doDeleteRow(pendingDelete)}
                  className="flex-1 rounded-xl bg-red-500 px-4 py-2 text-xs font-black text-white transition-all 
hover:bg-red-600">Delete</button>
                <button onClick={() => setPendingDelete(null)}
                  className="flex-1 rounded-xl bg-surfaceSoft px-4 py-2 text-xs font-black text-textSoft 
transition-all hover:bg-surface">Cancel</button>
              </div>
          </div>
        </div>
      )}

      {pendingEdit != null && (
        <div className="fixed inset-0 z-[999] flex items-center justify-center" onClick={() => setPendingEdit(null)}>
          <div className="absolute inset-0 bg-black/40 backdrop-blur-sm" />
          <div className="relative glass-modal p-5 rounded-glassSm animate-fade-in max-w-sm w-full mx-4" onClick={e => e.stopPropagation()}>
            <p className="font-brand text-sm font-black text-textMain mb-1">Confirm Edit</p>
            <p className="font-brand text-xs text-textSoft mb-4">Are you sure you want to save these changes?</p>
              <div className="flex gap-2">
                <button onClick={() => { setLocalData(prev => prev.map(r => r.id === pendingEdit.id ? { ...r, ...pendingEdit.data } : r)); setEditingRowId(null); setEditFormData({}); setPendingEdit(null) }}
                  className="flex-1 rounded-xl bg-teal-500 px-4 py-2 text-xs font-black text-white transition-all hover:bg-teal-600">Save</button>
                <button onClick={() => setPendingEdit(null)}
                  className="flex-1 rounded-xl bg-surfaceSoft px-4 py-2 text-xs font-black text-textSoft 
transition-all hover:bg-surface">Cancel</button>
              </div>
          </div>
        </div>
      )}

      {addModalOpen && (
        <div className="fixed inset-0 z-[999] flex items-center justify-center" onClick={() => setAddModalOpen(false)}>
          <div className="absolute inset-0 bg-black/40 backdrop-blur-sm" />
          <div className="relative max-w-2xl w-full mx-4 glass-modal p-5 rounded-glassSm animate-fade-in max-h-[80vh] overflow-y-auto" onClick={e => e.stopPropagation()}>
            <p className="font-brand text-sm font-black text-textMain mb-4">Add New Row</p>
            <div className="grid grid-cols-2 gap-x-4 gap-y-3">
              {columns.map(col => {
                const type = col.type || 'text'
                const val = addFormData[col.field] ?? ''
                return (
                  <div key={col.field} className="flex flex-col gap-1">
                    <label className="font-brand text-[10px] font-black uppercase tracking-wider text-textSoft">{col.header}</label>
                    {type === 'select' && col.options ? (
                      <div className="relative">
                        <select value={val} onChange={e => setAddFormData(prev => ({ ...prev, [col.field]: e.target.value }))} className="input-field text-xs appearance-none pr-8">
                          <option value="">— Select —</option>
                          {col.options.map(opt => <option key={opt} value={opt}>{opt}</option>)}
                        </select>
                        <FiChevronDown size={14} className="absolute right-3 top-1/2 -translate-y-1/2 text-textFaint pointer-events-none" />
                      </div>
                    ) : type === 'number' ? (
                      <input type="number" value={val} onChange={e => setAddFormData(prev => ({ ...prev, [col.field]: e.target.value }))} className="input-field text-xs" />
                    ) : type === 'date' ? (
                      <input type="date" value={val} onChange={e => setAddFormData(prev => ({ ...prev, [col.field]: e.target.value }))} className="input-field text-xs" />
                    ) : (
                      <input type="text" value={val} onChange={e => setAddFormData(prev => ({ ...prev, [col.field]: e.target.value }))} className="input-field text-xs" placeholder={`Enter ${col.header}`} />
                    )}
                  </div>
                )
              })}
            </div>
            <div className="flex gap-2 mt-4">
              <button onClick={submitAddModal}
                className="flex-1 rounded-xl bg-brand px-4 py-2 text-xs font-black text-white transition-all hover:bg-brandDark">Add Row</button>
              <button onClick={() => setAddModalOpen(false)}
                className="flex-1 rounded-xl bg-surfaceSoft px-4 py-2 text-xs font-black text-textSoft transition-all hover:bg-surface">Cancel</button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

export default DataGrid
