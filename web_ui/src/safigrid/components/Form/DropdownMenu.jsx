import { useState, useRef, useEffect, useCallback } from 'react'
import { createPortal } from 'react-dom'
import { FiChevronRight } from 'react-icons/fi'

const DropdownMenu = ({ trigger, items = [], align = 'start', className = '', fontSize = 'text-xs', bold = true, italic = false }) => {
  const [open, setOpen] = useState(false)
  const [pos, setPos] = useState({ top: 0, left: 0 })
  const triggerRef = useRef(null)
  const menuRef = useRef(null)

  useEffect(() => {
    if (!open) return
    const el = triggerRef.current
    if (!el) return
    const rect = el.getBoundingClientRect()
    setPos({
      top: rect.bottom + 8,
      left: align === 'end' ? Math.max(0, rect.right - 200) : rect.left,
    })
  }, [open, align])

  useEffect(() => {
    const handleClick = (e) => {
      if (triggerRef.current && triggerRef.current.contains(e.target)) return
      if (menuRef.current && menuRef.current.contains(e.target)) return
      setOpen(false)
    }
    const handleScroll = () => setOpen(false)
    if (open) {
      document.addEventListener('mousedown', handleClick)
      window.addEventListener('scroll', handleScroll, true)
    }
    return () => {
      document.removeEventListener('mousedown', handleClick)
      window.removeEventListener('scroll', handleScroll, true)
    }
  }, [open])

  const toggle = useCallback(() => setOpen(v => !v), [])
  const close = useCallback(() => setOpen(false), [])

  return (
    <div ref={triggerRef} className={`inline-block ${className}`}>
      <div onClick={toggle}>{trigger}</div>
      {open && createPortal(
        <div ref={menuRef}
          className="fixed z-[99999] min-w-[200px] animate-fade-in"
          style={{ top: pos.top, left: pos.left }}>
          <MenuList items={items} onItemClick={close} depth={0} fontSize={fontSize} bold={bold} italic={italic} />
        </div>,
        document.body
      )}
    </div>
  )
}

function MenuList({ items, onItemClick, depth = 0, fontSize = 'text-xs', bold = true, italic = false }) {
  const labelClass = `font-brand flex-1 whitespace-nowrap ${fontSize} ${bold ? 'font-bold' : ''} ${italic ? 'italic' : ''}`
  return (
    <div className="glass-menu py-1.5 overflow-hidden whitespace-nowrap" style={depth > 0 ? { marginTop: -6, marginLeft: 4 } : {}}>
      {items.map((item, i) => {
        if (item.separator) return <div key={i} className="mx-3 my-1 border-t border-borderLight" />
        if (item.children) return <MenuItemWithSub key={i} item={item} onItemClick={onItemClick} depth={depth} fontSize={fontSize} bold={bold} italic={italic} />
        return (
          <button key={i}
            onClick={() => { item.onClick?.(); onItemClick() }}
            className="flex w-full items-center gap-3 px-4 py-2.5 text-left text-sm dark:text-white text-textMain transition-all hover:bg-surfaceSoft"
            style={{ paddingLeft: 16 + depth * 8 }}>
            {item.icon && <span className="dark:text-white/60 text-textFaint text-base">{item.icon}</span>}
            <span className={labelClass}>{item.label}</span>
            {item.shortcut && <span className="ml-auto text-[10px] dark:text-white/30 text-textFaint font-bold whitespace-nowrap">{item.shortcut}</span>}
          </button>
        )
      })}
    </div>
  )
}

function MenuItemWithSub({ item, onItemClick, depth, fontSize, bold, italic }) {
  const [subOpen, setSubOpen] = useState(false)
  const [subPos, setSubPos] = useState({ top: 0, left: 0 })
  const triggerRef = useRef(null)

  useEffect(() => {
    if (!subOpen) return
    const el = triggerRef.current
    if (!el) return
    const rect = el.getBoundingClientRect()
    setSubPos({
      top: rect.top,
      left: Math.min(rect.right, window.innerWidth - 200),
    })
  }, [subOpen])

  const labelClass = `font-brand flex-1 whitespace-nowrap ${fontSize} ${bold ? 'font-bold' : ''} ${italic ? 'italic' : ''}`

  return (
    <div ref={triggerRef} className="relative"
      onMouseEnter={() => setSubOpen(true)}
      onMouseLeave={() => setSubOpen(false)}>
      <div className="flex w-full items-center gap-3 px-4 py-2.5 text-left text-sm dark:text-white text-textMain transition-all hover:bg-surfaceSoft cursor-pointer select-none"
        style={{ paddingLeft: 16 + depth * 8 }}>
        {item.icon && <span className="dark:text-white/60 text-textFaint text-base">{item.icon}</span>}
        <span className={labelClass}>{item.label}</span>
        <FiChevronRight className="dark:text-white/40 text-textFaint text-xs flex-shrink-0" />
      </div>
      {subOpen && createPortal(
        <div className="fixed z-[99999] min-w-[180px] animate-fade-in"
          style={{ top: subPos.top, left: subPos.left }}>
          <MenuList items={item.children} onItemClick={onItemClick} depth={depth + 1} fontSize={fontSize} bold={bold} italic={italic} />
        </div>,
        document.body
      )}
    </div>
  )
}

export default DropdownMenu
