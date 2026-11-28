import { useEffect, useState } from 'react'
import { Layout, ToastContainer } from './components'
import { DataGridPage, FormsPage, CardsPage, ModalsPage, ChartsPage, HeadersPage, NavigationPage, NotificationsPage, MobilePage } from './pages'

const CATEGORY_IDS = ['datagrid', 'forms', 'cards', 'modals', 'charts', 'headers', 'navigation', 'notifications', 'mobile']

const normalizePath = (pathname = '/') => {
  if (!pathname) return '/'
  const cleaned = pathname.endsWith('/') && pathname !== '/' ? pathname.slice(0, -1) : pathname
  return cleaned.toLowerCase()
}
const pathToCategory = (pathname = '/') => {
  const normalized = normalizePath(pathname)
  const slug = normalized === '/' ? 'datagrid' : normalized.slice(1)
  return CATEGORY_IDS.includes(slug) ? slug : 'datagrid'
}
const categoryToPath = (category) => {
  const safeCategory = CATEGORY_IDS.includes(category) ? category : 'datagrid'
  return `/${safeCategory}`
}

function App() {
  const [activeCategory, setActiveCategory] = useState(() => pathToCategory(window.location.pathname))

  useEffect(() => {
    const initialCategory = pathToCategory(window.location.pathname)
    const normalizedInitialPath = categoryToPath(initialCategory)
    if (window.location.pathname !== normalizedInitialPath) {
      window.history.replaceState({ category: initialCategory }, '', normalizedInitialPath)
    }
    setActiveCategory(initialCategory)
    const handlePopState = () => setActiveCategory(pathToCategory(window.location.pathname))
    window.addEventListener('popstate', handlePopState)
    return () => window.removeEventListener('popstate', handlePopState)
  }, [])

  const handleCategoryChange = (category) => {
    const nextCategory = CATEGORY_IDS.includes(category) ? category : 'datagrid'
    setActiveCategory(nextCategory)
    const nextPath = categoryToPath(nextCategory)
    if (window.location.pathname !== nextPath) {
      window.history.pushState({ category: nextCategory }, '', nextPath)
    }
  }

  const renderPage = () => {
    switch (activeCategory) {
      case 'datagrid': return <DataGridPage />
      case 'forms': return <FormsPage />
      case 'cards': return <CardsPage />
      case 'modals': return <ModalsPage />
      case 'charts': return <ChartsPage />
      case 'headers': return <HeadersPage />
      case 'navigation': return <NavigationPage />
      case 'notifications': return <NotificationsPage />
      case 'mobile': return <MobilePage />
      default: return null
    }
  }

  return (
    <Layout activeCategory={activeCategory} onCategoryChange={handleCategoryChange}>
      <ToastContainer />
      {renderPage()}
      <div className="py-8 text-center">
        <p className="font-brand text-xs font-bold text-textFaint">Safi UI Kit � Vite � React 19 � Tailwind CSS 3 � react-icons</p>
      </div>
    </Layout>
  )
}

export default App
