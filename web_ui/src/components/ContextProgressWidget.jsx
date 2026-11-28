import React, { useState } from 'react';
import { FiZap } from 'react-icons/fi';

const ContextProgressWidget = ({ 
  currentTokens = 0, 
  limitTokens = 128000, 
  onCompact 
}) => {
  const [isCompacting, setIsCompacting] = useState(false);

  // Calculate percentage (capped at 100)
  const percentage = Math.min(100, Math.max(0, (currentTokens / (limitTokens || 128000)) * 100));

  // Format number with k suffix for thousands
  const formatNumber = (num) => {
    if (num >= 1000) {
      return `${(num / 1000).toFixed(1)}k`;
    }
    return num.toString();
  };

  // Format stats string: "2.4k / 128k (2%)"
  const formattedStats = `${formatNumber(currentTokens)} / ${formatNumber(limitTokens)} (${Math.round(percentage)}%)`;

  // Determine color based on percentage thresholds
  let color;
  if (percentage < 50) {
    color = '#10B981'; // emerald/green
  } else if (percentage <= 80) {
    color = '#F59E0B'; // amber
  } else {
    color = '#EF4444'; // rose/red
  }

  // Handle compact button click
  const handleCompact = async () => {
    setIsCompacting(true);
    if (onCompact) {
      try {
        await onCompact();
      } catch (e) {
        console.error('Compact context failed:', e);
      }
    }
    setTimeout(() => {
      setIsCompacting(false);
    }, 1500);
  };

  return (
    <div className="glass-card-strong px-4 py-2 flex items-center gap-3">
      {/* Icon */}
      <FiZap size={16} className="text-indigo-400 flex-shrink-0" />

      {/* Title */}
      <span className="text-xs font-semibold text-textMain whitespace-nowrap">
        Context Window:
      </span>

      {/* Stats label */}
      <span 
        className="text-xs font-mono font-medium flex-shrink-0"
        style={{ color }}
      >
        {formattedStats}
      </span>

      {/* Progress bar container */}
      <div className="h-1.5 flex-1 bg-black/10 dark:bg-white/10 rounded-full overflow-hidden">
        <div 
          className="h-full transition-all duration-300 ease-out"
          style={{ 
            width: `${percentage}%`, 
            backgroundColor: color,
            boxShadow: `0 0 8px ${color}80`
          }}
        />
      </div>

      {/* Compact button */}
      <button
        onClick={handleCompact}
        disabled={isCompacting}
        className="glass-card px-3 py-1 rounded-xl text-xs font-medium flex items-center gap-1.5 transition-all duration-200 hover:scale-105 active:scale-95 disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer"
        style={{ 
          color: isCompacting ? color : 'var(--color-brand)',
          borderColor: isCompacting ? color : 'var(--color-border-light)'
        }}
        title="Compact and summarize chat history to save tokens"
      >
        <FiZap size={12} className={isCompacting ? 'animate-spin' : ''} />
        {isCompacting ? 'Compacting...' : 'Compact Context'}
      </button>
    </div>
  );
};

export default ContextProgressWidget;

