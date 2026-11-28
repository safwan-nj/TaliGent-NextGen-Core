import { useState, useMemo, useRef, useCallback } from 'react'
import { FiEdit2, FiTrash2, FiCheck, FiX, FiChevronDown, FiChevronRight, FiFilter, FiPlus, FiDownload, FiColumns, FiGrid, FiSearch } from 'react-icons/fi'
import { ConfirmDeleteModal, FormModal, AlertDialog, Toast } from '../Modals'

const pageSizeOptions = [5, 10, 15, 25, 50]

const SortArrows = ({ direction }) => {
  if (!direction) return (
    <span className="ml-1.5 inline-flex flex-col text-[8px] leading-[1] opacity-30">
      <span className="text-brand">▲</span><span className="text-brand">▼</span>
    </span>
  )
  return <span className="ml-1.5 inline-flex text-[11px] text-brand font-black">{direction === 'asc' ? '▲' : '▼'}</span>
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

  // State refs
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

  // ... rest of the DataGrid logic remains the same ...

  const doDeleteRow = (id) => {
    setLocalData(prev => prev.filter(r => r.id !== id))
    setSelectedRows(prev => { const n = new Set(prev); n.delete(id); return n })
    setPendingDelete(null)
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
    setLocalData(prev => prev.map(r => r.id === editingRowId ? { ...r, ...editFormData } : r))
    setEditingRowId(null)
    setEditFormData({})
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

  const handleDeleteSelected = () => {
    setLocalData(prev => prev.filter(r => !selectedRows.has(r.id)))
    setSelectedRows(new Set())
  }

  // Export functions and other logic remain the same...

  return (
    <div className={`datagrid-glass shadow-panel ${className}`}>
      {/* ... Table JSX remains the same ... */}
      
      {/* Overlay modals — using unified Modals from Modals.jsx */}
      {pendingDelete != null && (
        <ConfirmDeleteModal 
          isOpen={true}
          onClose={() => setPendingDelete(null)}
          onConfirm={() => { doDeleteRow(pendingDelete); setPendingDelete(null) }}
          title="Delete Row"
          message="Are you sure? This action cannot be undone."
          confirmText="Yes, Delete"
          cancelText="Cancel"
        />
      )}

      {pendingEdit != null && (
        <AlertDialog 
          isOpen={true}
          onClose={() => setPendingEdit(null)}
          onConfirm={() => { 
            setLocalData(prev => prev.map(r => r.id === pendingEdit.id ? { ...r, ...pendingEdit.data } : r))
            setEditingRowId(null)
            setEditFormData({})
            setPendingEdit(null)
          }}
          title="Confirm Edit"
          message="Are you sure you want to save these changes?"
          type="info"
        />
      )}

      {addModalOpen && (
        <FormModal 
          isOpen={true}
          onClose={() => setAddModalOpen(false)}
          onSubmit={() => { submitAddModal(); setAddModalOpen(false) }}
          title="Add New Row"
          fields={columns.map(col => ({
            name: col.field,
            label: col.header,
            type: col.type || 'text',
            required: false,
            options: col.options
          }))}
          submitText="Add Row"
        />
      )}
    </div>
  )
}

export default DataGrid
