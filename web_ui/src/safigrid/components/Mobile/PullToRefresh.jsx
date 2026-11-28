import { useState, useRef, useCallback } from 'react'

const PullToRefresh = ({ onRefresh, children, className = '', pullThreshold = 80 }) => {
  const [pulling, setPulling] = useState(false)
  const [pullDistance, setPullDistance] = useState(0)
  const [refreshing, setRefreshing] = useState(false)
  const startY = useRef(0)
  const containerRef = useRef()

  const handleTouchStart = useCallback((e) => {
    if (containerRef.current?.scrollTop === 0) {
      startY.current = e.touches[0].clientY
      setPulling(true)
    }
  }, [])

  const handleTouchMove = useCallback((e) => {
    if (!pulling) return
    const diff = e.touches[0].clientY - startY.current
    if (diff > 0) {
      setPullDistance(Math.min(diff * 0.5, pullThreshold * 1.5))
    }
  }, [pulling, pullThreshold])

  const handleTouchEnd = useCallback(async () => {
    if (!pulling) return
    setPulling(false)
    if (pullDistance >= pullThreshold) {
      setRefreshing(true)
      setPullDistance(0)
      try {
        await onRefresh?.()
      } finally {
        setRefreshing(false)
      }
    } else {
      setPullDistance(0)
    }
  }, [pulling, pullDistance, pullThreshold, onRefresh])

  return (
    <div
      ref={containerRef}
      className={`overflow-y-auto overscroll-contain ${className}`}
      onTouchStart={handleTouchStart}
      onTouchMove={handleTouchMove}
      onTouchEnd={handleTouchEnd}
    >
      <div
        className="flex items-center justify-center transition-all duration-300 overflow-hidden"
        style={{
          height: refreshing ? 48 : pullDistance,
          opacity: refreshing || pullDistance > 0 ? 1 : 0,
        }}
      >
        {refreshing ? (
          <div className="flex items-center gap-2">
            <div className="h-5 w-5 animate-spin rounded-full border-2 border-brand border-t-transparent" />
            <span className="font-brand text-xs font-black text-textSoft">Refreshing...</span>
          </div>
        ) : pullDistance > 0 ? (
          <span className="font-brand text-xs font-black text-textSoft">
            {pullDistance >= pullThreshold ? 'Release to refresh' : 'Pull to refresh'}
          </span>
        ) : null}
      </div>
      {children}
    </div>
  )
}

export default PullToRefresh
