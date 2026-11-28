export const userColumns = [
  { field: 'id', header: 'ID', type: 'number' },
  { field: 'name', header: 'Name', type: 'text' },
  { field: 'email', header: 'Email', type: 'text' },
  { field: 'role', header: 'Role', type: 'select', options: ['Admin', 'Editor', 'Viewer', 'Contributor'] },
  { field: 'status', header: 'Status', type: 'select', options: ['Active', 'Inactive', 'Pending', 'Suspended'] },
  { field: 'department', header: 'Department', type: 'select', options: ['Engineering', 'Design', 'Marketing', 'Sales', 'Support'] },
  { field: 'salary', header: 'Salary', type: 'number' },
  { field: 'startDate', header: 'Start Date', type: 'date' },
  { field: 'rating', header: 'Rating', type: 'number' },
]

export const userData = [
  { id: 1, name: 'Alice Johnson', email: 'alice@example.com', role: 'Admin', status: 'Active', department: 'Engineering', salary: 95000, startDate: '2024-01-15', rating: 4.8 },
  { id: 2, name: 'Bob Smith', email: 'bob@example.com', role: 'Editor', status: 'Active', department: 'Design', salary: 72000, startDate: '2024-03-01', rating: 4.2 },
  { id: 3, name: 'Charlie Brown', email: 'charlie@example.com', role: 'Viewer', status: 'Inactive', department: 'Marketing', salary: 55000, startDate: '2023-11-20', rating: 3.5 },
  { id: 4, name: 'Diana Prince', email: 'diana@example.com', role: 'Admin', status: 'Active', department: 'Engineering', salary: 110000, startDate: '2024-06-10', rating: 4.9 },
  { id: 5, name: 'Eve Walker', email: 'eve@example.com', role: 'Editor', status: 'Active', department: 'Sales', salary: 68000, startDate: '2024-02-14', rating: 4.1 },
  { id: 6, name: 'Frank Castle', email: 'frank@example.com', role: 'Viewer', status: 'Inactive', department: 'Support', salary: 48000, startDate: '2023-08-05', rating: 3.8 },
  { id: 7, name: 'Grace Hopper', email: 'grace@example.com', role: 'Admin', status: 'Active', department: 'Engineering', salary: 125000, startDate: '2024-09-01', rating: 5.0 },
  { id: 8, name: 'Hank Pym', email: 'hank@example.com', role: 'Editor', status: 'Active', department: 'Design', salary: 78000, startDate: '2024-04-22', rating: 4.4 },
  { id: 9, name: 'Ivy League', email: 'ivy@example.com', role: 'Viewer', status: 'Pending', department: 'Marketing', salary: 52000, startDate: '2025-01-10', rating: 3.2 },
  { id: 10, name: 'Jack Sparrow', email: 'jack@example.com', role: 'Editor', status: 'Active', department: 'Sales', salary: 71000, startDate: '2024-07-18', rating: 4.0 },
  { id: 11, name: 'Kate Bishop', email: 'kate@example.com', role: 'Contributor', status: 'Active', department: 'Engineering', salary: 88000, startDate: '2025-02-28', rating: 4.6 },
  { id: 12, name: 'Leo Messi', email: 'leo@example.com', role: 'Viewer', status: 'Suspended', department: 'Support', salary: 45000, startDate: '2023-06-15', rating: 2.9 },
  { id: 13, name: 'Mona Lisa', email: 'mona@example.com', role: 'Admin', status: 'Active', department: 'Design', salary: 102000, startDate: '2024-05-01', rating: 4.7 },
  { id: 14, name: 'Nina Williams', email: 'nina@example.com', role: 'Contributor', status: 'Pending', department: 'Marketing', salary: 58000, startDate: '2025-03-05', rating: 3.9 },
  { id: 15, name: 'Oscar Wilde', email: 'oscar@example.com', role: 'Editor', status: 'Active', department: 'Sales', salary: 74000, startDate: '2024-08-12', rating: 4.3 },
]

export const projectColumns = [
  { field: 'id', header: 'ID', type: 'number' },
  { field: 'project', header: 'Project', type: 'text' },
  { field: 'lead', header: 'Lead', type: 'text' },
  { field: 'budget', header: 'Budget', type: 'number' },
  { field: 'status', header: 'Status', type: 'select', options: ['Planning', 'In Progress', 'Review', 'Completed', 'On Hold'] },
  { field: 'deadline', header: 'Deadline', type: 'date' },
  { field: 'completion', header: 'Completion %', type: 'number' },
]

export const projectData = [
  { id: 1, project: 'Safi UI Kit', lead: 'Grace Hopper', budget: 180000, status: 'In Progress', deadline: '2026-09-30', completion: 65 },
  { id: 2, project: 'Customer Portal', lead: 'Alice Johnson', budget: 250000, status: 'Review', deadline: '2026-07-15', completion: 90 },
  { id: 3, project: 'Mobile App Redesign', lead: 'Diana Prince', budget: 120000, status: 'Planning', deadline: '2026-12-01', completion: 10 },
  { id: 4, project: 'Analytics Dashboard', lead: 'Hank Pym', budget: 95000, status: 'Completed', deadline: '2026-05-01', completion: 100 },
  { id: 5, project: 'API Gateway', lead: 'Kate Bishop', budget: 200000, status: 'On Hold', deadline: '2026-11-15', completion: 45 },
  { id: 6, project: 'Security Audit', lead: 'Frank Castle', budget: 60000, status: 'In Progress', deadline: '2026-08-20', completion: 35 },
  { id: 7, project: 'Data Migration', lead: 'Mona Lisa', budget: 150000, status: 'Planning', deadline: '2027-01-10', completion: 5 },
  { id: 8, project: 'Payment Integration', lead: 'Oscar Wilde', budget: 85000, status: 'In Progress', deadline: '2026-10-05', completion: 55 },
]
