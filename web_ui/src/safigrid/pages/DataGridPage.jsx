import { useState } from 'react'
import { DataGrid, DataGridBuilder, ComponentShowcase } from '../components'
import { userColumns, userData, projectColumns, projectData } from '../utils/sampleData'

const sampleSubData = [
  { id: 1, name: 'Alice Johnson', email: 'alice@example.com', role: 'Admin', status: 'Active', subRows: [{ task: 'Review Q4 report', deadline: '2026-06-01', assignee: 'Alice' }] },
  { id: 2, name: 'Bob Smith', email: 'bob@example.com', role: 'Editor', status: 'Active', subRows: [{ task: 'Update documentation', deadline: '2026-06-05', assignee: 'Bob' }, { task: 'Fix login bug', deadline: '2026-06-03', assignee: 'Bob' }] },
  { id: 3, name: 'Charlie Brown', email: 'charlie@example.com', role: 'Viewer', status: 'Inactive', subRows: [] },
  { id: 4, name: 'Diana Prince', email: 'diana@example.com', role: 'Admin', status: 'Active' },
]

const codeGrid = `import { DataGrid } from './components/DataGrid'
import { userColumns, userData } from './utils/sampleData'

const UsersTable = () => {
  return (
    <DataGrid
      data={userData}
      columns={userColumns}
      sortable filterable resizable
      groupable editable selectable
      showBorders striped
    />
  )
}

// Columns support types: text, number, date, select
// Exports: CSV, Excel (XLS), HTML (print/PDF)
// Props: confirmDelete, confirmEdit, pageSize`

const DataGridPage = () => {
  const [demoAutoWidth, setDemoAutoWidth] = useState(true)
  const [demoStickyCols, setDemoStickyCols] = useState(['name', 'email'])
  const [demoRowStyle, setDemoRowStyle] = useState('glass')

  return (
    <>
      {/* === Data Grid Primary === */}
      <ComponentShowcase title="Data Grid" description="Full-featured table: multi-row select, sorting, filtering, column resize with defaultWidth/maxWidth, sub-rows, group-by drag, column reorder, row-level editing (Edit→Check/Save/Cancel), Add Row with modal or inline mode, column types (text/number/date/select), page size selector, exports (CSV/Excel/HTML)." code={codeGrid}>
        <div className="mb-4 flex flex-wrap gap-2">
          <span className="rounded-lg bg-brand/10 px-3 py-1.5 font-brand text-[10px] font-black uppercase tracking-wider text-brand">addRowMode="inline"</span>
          <span className="rounded-lg bg-surfaceSoft px-3 py-1.5 font-brand text-[10px] font-black uppercase tracking-wider text-textFaint">Column types: text, number, date, select</span>
        </div>
        <DataGrid data={userData} columns={userColumns} sortable filterable resizable groupable editable selectable showBorders striped />
      </ComponentShowcase>

      {/* === Sub-Rows + Confirm Delete === */}
      <ComponentShowcase title="Sub-Rows & Confirm Delete" description="Expandable sub-rows with inline detail panels. Row deletion shows a confirmation dialog before removing." code={`<DataGrid data={subData} columns={[...]} sortable filterable editable selectable confirmDelete={true} />`}>
        <DataGrid data={sampleSubData} columns={[
          { field: 'name', header: 'Name', defaultWidth: 180 },
          { field: 'email', header: 'Email', defaultWidth: 220 },
          { field: 'role', header: 'Role', type: 'select', options: ['Admin', 'Editor', 'Viewer'] },
          { field: 'status', header: 'Status', type: 'select', options: ['Active', 'Inactive'] },
        ]} sortable filterable editable selectable showBorders striped confirmDelete={true} />
      </ComponentShowcase>

      {/* === Projects — Modal Add Row === */}
      <ComponentShowcase title="Projects — Modal Add Row" description="Different column types (text, number, date, select) with addRowMode set to 'modal' for a form-based row creation experience." code={`<DataGrid data={projectData} columns={projectColumns} addRowMode="modal" />`}>
        <DataGrid data={projectData} columns={projectColumns} sortable filterable resizable editable selectable showBorders striped addRowMode="modal" />
      </ComponentShowcase>

      {/* === Export Examples === */}
      <ComponentShowcase title="DataGrid Export" description="Export data to CSV, Excel (XLS), or HTML (print/PDF) via the Columns ▾ menu in the toolbar. Click Columns → choose format to export all filtered/sorted data." code={`// Click "Columns ▾" in the toolbar, then:
// - Export CSV → downloads export.csv
// - Export Excel (XLS) → downloads export.xls
// - Export HTML (Print/PDF) → opens styled page in new tab
<DataGrid data={data} columns={columns} sortable filterable />`}>
        <div className="mb-3 flex flex-wrap gap-2">
          <span className="rounded-lg bg-emerald-100 px-3 py-1.5 font-brand text-[10px] font-black uppercase tracking-wider text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-300">CSV</span>
          <span className="rounded-lg bg-blue-100 px-3 py-1.5 font-brand text-[10px] font-black uppercase tracking-wider text-blue-700 dark:bg-blue-900/30 dark:text-blue-300">Excel (XLS)</span>
          <span className="rounded-lg bg-amber-100 px-3 py-1.5 font-brand text-[10px] font-black uppercase tracking-wider text-amber-700 dark:bg-amber-900/30 dark:text-amber-300">HTML (Print/PDF)</span>
          <span className="rounded-lg bg-surfaceSoft px-3 py-1.5 font-brand text-[10px] font-black uppercase tracking-wider text-textFaint">Click Columns ▾ → choose format</span>
        </div>
        <DataGrid data={userData.slice(0, 8)} columns={userColumns} sortable filterable showBorders striped />
      </ComponentShowcase>

      {/* === Auto-Width + Sticky Columns + Glass Rows + Drag-Drop Group === */}
      <ComponentShowcase title="Auto-Width & Sticky Columns" description="Click the controls below to toggle features in real-time. Drag any column header to the group zone to group by that column." code={`<DataGrid
  data={data} columns={columns}
  autoWidth={${demoAutoWidth}}
  stickyColumns={${JSON.stringify(demoStickyCols)}}
  rowStyle="${demoRowStyle}"
  groupable sortable filterable
/>`}>
        {/* Interactive controls */}
        <div className="mb-4 flex flex-wrap items-center gap-2">
          <button onClick={() => setDemoAutoWidth(v => !v)}
            className={`rounded-lg px-3 py-1.5 font-brand text-[10px] font-black uppercase tracking-wider transition-all ${
              demoAutoWidth
                ? 'bg-brand text-white shadow-sm'
                : 'bg-surfaceSoft text-textFaint hover:text-textSoft'
            }`}>
            autoWidth {demoAutoWidth ? '✓' : '○'}
          </button>
          <button onClick={() => setDemoRowStyle(s => s === 'glass' ? 'striped' : 'glass')}
            className={`rounded-lg px-3 py-1.5 font-brand text-[10px] font-black uppercase tracking-wider transition-all ${
              demoRowStyle === 'glass'
                ? 'bg-teal-500 text-white shadow-sm'
                : 'bg-surfaceSoft text-textFaint hover:text-textSoft'
            }`}>
            rowStyle="{demoRowStyle}"
          </button>
          <span className="font-brand text-[10px] font-bold text-textFaint mx-1">Stick:</span>
          {userColumns.map(col => {
            const isSticky = demoStickyCols.includes(col.field)
            return (
              <button key={col.field} onClick={() => {
                setDemoStickyCols(prev =>
                  isSticky ? prev.filter(f => f !== col.field) : [...prev, col.field]
                )
              }}
                className={`rounded-lg px-2.5 py-1.5 font-brand text-[10px] font-black uppercase tracking-wider transition-all ${
                  isSticky
                    ? 'bg-indigo-500 text-white shadow-sm'
                    : 'bg-surfaceSoft text-textFaint hover:text-textSoft'
                }`}>
                {col.header} {isSticky ? '📌' : '○'}
              </button>
            )
          })}
        </div>
        <DataGrid data={userData} columns={userColumns}
          autoWidth={demoAutoWidth}
          stickyColumns={demoStickyCols}
          rowStyle={demoRowStyle}
          groupable sortable filterable showBorders striped={false} />
      </ComponentShowcase>

      <ComponentShowcase id="datagrid-builder" title="DataGrid Builder"
        description="Upload a JSON file or use the sample. Customize columns, features, and styles via the controls. Changes apply instantly. Click 'Code' to generate a ready-to-use React component."
        code={null}>
        <DataGridBuilder />
      </ComponentShowcase>
    </>
  )
}

export default DataGridPage


