import React, { useState } from 'react';
import { FiChevronDown, FiChevronUp, FiCpu } from 'react-icons/fi';

const ThoughtStream = ({ thoughts = [], activeThought = '' }) => {
  const [isExpanded, setIsExpanded] = useState(true);
  const hasContent = activeThought || (thoughts && thoughts.length > 0);

  if (!hasContent) return null;

  return (
    <div className="glass-card p-4 border-l-4 border-l-[var(--color-brand)] transition-all">
      {/* Header with Toggle */}
      <button
        onClick={() => setIsExpanded(!isExpanded)}
        className="w-full flex items-center justify-between text-left cursor-pointer"
      >
        <div className="flex items-center gap-2">
          <FiCpu className="w-4 h-4 text-[var(--color-brand)]" />
          <span className="text-xs font-semibold text-textMain uppercase tracking-wider">
            Agent Reasoning & Thoughts
          </span>
          {activeThought && (
            <span className="relative flex h-2 w-2">
              <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-[var(--color-brand)] opacity-75"></span>
              <span className="relative inline-flex rounded-full h-2 w-2 bg-[var(--color-brand)]"></span>
            </span>
          )}
        </div>
        <div className="flex items-center gap-2 text-textSoft">
          <span className="text-xs font-mono">
            {thoughts.length} step{thoughts.length !== 1 ? 's' : ''}
          </span>
          {isExpanded ? (
            <FiChevronUp className="w-4 h-4" />
          ) : (
            <FiChevronDown className="w-4 h-4" />
          )}
        </div>
      </button>

      {/* Content Area */}
      {isExpanded && (
        <div className="mt-3 space-y-2 max-h-60 overflow-y-auto pr-1">
          {/* Active Thought (Streaming) */}
          {activeThought && (
            <div className="glass-input p-3 border-l-2 border-l-[var(--color-brand)] bg-[var(--color-brand-bg-dark)]">
              <span className="text-[10px] text-[var(--color-brand)] font-bold uppercase tracking-wider mb-1 block">
                Thinking in progress...
              </span>
              <p className="text-xs text-textMain font-mono whitespace-pre-wrap break-words leading-relaxed">
                {activeThought}
                <span className="inline-block w-1.5 h-3 bg-[var(--color-brand)] animate-pulse ml-1 align-middle"></span>
              </p>
            </div>
          )}

          {/* Previous Thoughts History */}
          {thoughts && thoughts.length > 0 && (
            <div className="space-y-1.5">
              {thoughts.map((thought, index) => {
                const content = typeof thought === 'object' ? thought.content : thought;
                return (
                  <div 
                    key={index} 
                    className="glass-input p-2.5 text-xs text-textSoft font-mono break-words"
                  >
                    <span className="text-[10px] text-textFaint font-bold mr-2">#{index + 1}</span>
                    {content}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}
    </div>
  );
};

export default ThoughtStream;

