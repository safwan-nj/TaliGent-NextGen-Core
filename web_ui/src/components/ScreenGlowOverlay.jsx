import React, { useEffect, useState } from 'react';

/**
 * ScreenGlowOverlay
 * A click-through, subtle glowing border positioned around the exact outer frame
 * of the target window currently being controlled by the AI agent.
 */
export default function ScreenGlowOverlay() {
  const [isActive, setIsActive] = useState(false);
  const [mode, setMode] = useState('PURPLE_CYAN');
  const [windowTitle, setWindowTitle] = useState('');

  useEffect(() => {
    if (!window.electronAPI?.onAgentGlowSync) return;

    const cleanup = window.electronAPI.onAgentGlowSync((data) => {
      if (data?.active) {
        setIsActive(true);
        if (data.mode) setMode(data.mode);
        setWindowTitle(data.title || '');
      } else {
        setIsActive(false);
        setWindowTitle('');
      }
    });

    return () => {
      if (typeof cleanup === 'function') cleanup();
    };
  }, []);

  if (!isActive) return null;

  const isRestricted = mode === 'RESTRICTED';

  return (
    <div
      className="fixed inset-0 pointer-events-none select-none z-[999999] overflow-hidden"
      style={{
        borderRadius: '8px',
        border: isRestricted
          ? '2px solid rgba(244, 63, 94, 0.9)'
          : '2px solid rgba(56, 189, 248, 0.9)',
        boxShadow: isRestricted
          ? 'inset 0 0 8px 1px rgba(244, 63, 94, 0.55), inset 0 0 3px 0px rgba(245, 158, 11, 0.7)'
          : 'inset 0 0 8px 1px rgba(56, 189, 248, 0.55), inset 0 0 3px 0px rgba(139, 92, 246, 0.75)',
        animation: 'windowBorderPulse 2.2s infinite ease-in-out'
      }}
    >
      {windowTitle ? (
        <div
          style={{
            position: 'absolute',
            top: '4px',
            right: '10px',
            padding: '1px 8px',
            borderRadius: '4px',
            fontSize: '10px',
            fontWeight: 600,
            letterSpacing: '0.02em',
            background: 'rgba(15, 23, 42, 0.78)',
            color: '#38bdf8',
            border: '1px solid rgba(56, 189, 248, 0.45)',
            maxWidth: '240px',
            whiteSpace: 'nowrap',
            overflow: 'hidden',
            textOverflow: 'ellipsis'
          }}
        >
          ⚡ {windowTitle}
        </div>
      ) : null}
      <style>{`
        @keyframes windowBorderPulse {
          0%, 100% {
            opacity: 0.78;
          }
          50% {
            opacity: 1.0;
          }
        }
      `}</style>
    </div>
  );
}
