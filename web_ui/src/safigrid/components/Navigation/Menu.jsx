import { useState } from 'react'

const Menu = ({ items = [], orientation = 'vertical', className = '' }) => {
  const [openSub, setOpenSub] = useState(null)

  return (
    <nav className={`flex ${orientation === 'vertical' ? 'flex-col' : 'flex-row'} gap-1 ${className}`}>
      {items.map((item, i) => (
        <div key={i} className="relative">
          {item.children ? (
            <>
              <button onClick={() => setOpenSub(openSub === i ? null : i)}
                className={`flex w-full items-center gap-2 rounded-glassSm px-4 py-2.5 font-brand text-sm font-black text-textMain transition-all duration-200 hover:bg-surfaceSoft ${openSub === i ? 'bg-surfaceSoft' : ''}`}>
                {item.icon && <span>{item.icon}</span>}
                <span>{item.label}</span>
                <span className="ml-auto text-textFaint">{openSub === i ? '−' : '+'}</span>
              </button>
              {openSub === i && (
                <div className={`${orientation === 'vertical' ? 'ml-4 mt-1' : 'absolute top-full left-0 mt-1'} flex flex-col gap-1 rounded-glassSm bg-surface p-2 shadow-glassLg`}>
                  {item.children.map((child, j) => (
                    <button key={j} onClick={child.onClick}
                      className="whitespace-nowrap rounded-[14px] px-4 py-2 text-left font-brand text-sm font-bold text-textSoft transition-all duration-200 hover:bg-surfaceSoft hover:text-textMain">
                      {child.label}
                    </button>
                  ))}
                </div>
              )}
            </>
          ) : (
            <button onClick={item.onClick}
              className="flex w-full items-center gap-2 rounded-glassSm px-4 py-2.5 font-brand text-sm font-black text-textMain transition-all duration-200 hover:bg-surfaceSoft">
              {item.icon && <span>{item.icon}</span>}
              <span>{item.label}</span>
            </button>
          )}
        </div>
      ))}
    </nav>
  )
}

export default Menu
