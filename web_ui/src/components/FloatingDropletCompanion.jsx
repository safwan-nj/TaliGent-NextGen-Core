import React, { useState, useEffect } from 'react';
import { FiCheck, FiCpu, FiTerminal } from 'react-icons/fi';
import { useI18n } from '../hooks/useI18n.js';
import { resolveCharacterSrc } from '../constants/characters.js';

const FloatingDropletCompanion = ({ activeAssistant, agentStatus, activeThought, onToggleSpotlight, onOpenStudio }) => {
  const { t, isRtl } = useI18n();
  const [isHovered, setIsHovered] = useState(false);
  const [liveSize, setLiveSize] = useState(() => {
    try {
      const s = localStorage.getItem('taligent_droplet_size');
      if (s) return Number(s);
    } catch {}
    return activeAssistant?.droplet_size || 140;
  });

  useEffect(() => {
    if (activeAssistant?.droplet_size) {
      setLiveSize(Number(activeAssistant.droplet_size));
    }
  }, [activeAssistant?.droplet_size]);

  useEffect(() => {
    const handleLivePreview = (e) => {
      if (e.detail?.size) {
        setLiveSize(Number(e.detail.size));
      } else if (typeof e.detail === 'number') {
        setLiveSize(e.detail);
      }
    };
    window.addEventListener('taligent:assistant-preview-size', handleLivePreview);
    return () => window.removeEventListener('taligent:assistant-preview-size', handleLivePreview);
  }, []);

  // Determine if speech bubble should show
  const showBubble = isHovered || agentStatus === 'thinking' || agentStatus === 'executing';

  const avatarSrc = resolveCharacterSrc(activeAssistant?.avatar_file, '/characters/char_11_droplet.png');

  return (
    <div className="fixed bottom-6 right-6 z-40 flex flex-col items-end gap-2 select-none pointer-events-auto">
      {/* Floating Speech Bubble (Matches Active Theme) */}
      {showBubble && activeThought && (
        <div 
          dir={isRtl ? 'rtl' : 'ltr'}
          style={{
            maxWidth: '280px',
            maxHeight: '96px',
            overflow: 'hidden',
            wordBreak: 'break-word',
            background: 'linear-gradient(145deg, var(--win-glass-bg), var(--win-glass-bg-dark))',
            borderColor: 'var(--win-glass-border-active)',
            boxShadow: '0 10px 30px rgba(0,0,0,0.5), 0 0 20px var(--color-brand-glow)'
          }}
          className="backdrop-blur-2xl border rounded-2xl px-3.5 py-2.5 mb-1 animate-in fade-in slide-in-from-bottom-2 text-start"
        >
          <p className="text-xs text-slate-100 leading-relaxed line-clamp-3">{typeof activeThought === 'object' ? (activeThought.content || activeThought.text) : activeThought}</p>
        </div>
      )}

      {/* Character Container with Aura */}
      <button 
        onClick={onToggleSpotlight}
        onContextMenu={(e) => {
          e.preventDefault();
          onOpenStudio && onOpenStudio();
        }}
        onMouseEnter={() => setIsHovered(true)}
        onMouseLeave={() => setIsHovered(false)}
        className="relative group cursor-pointer flex flex-col items-center justify-center"
        title={t('dropletStudioHint')}
      >
        {/* Glowing Breathing Aura Underneath Feet */}
        <div 
          style={{ width: `${Math.round(liveSize * 0.75)}px` }} 
          className="absolute bottom-0 left-1/2 -translate-x-1/2 h-4 bg-brand/30 blur-lg rounded-full animate-pulse pointer-events-none" 
        />

        {/* Character Image dynamically responsive to live size */}
        <img 
          src={avatarSrc} 
          onError={(e) => { e.target.onerror = null; e.target.src = '/characters/char_11_droplet.png'; }}
          alt="Companion"
          style={{ width: `${liveSize}px`, height: `${liveSize}px` }}
          className="object-contain filter drop-shadow-[0_10px_20px_rgba(var(--color-brand-rgb),0.35)] transition-all duration-150 hover:scale-105 active:scale-95 cursor-pointer pointer-events-auto select-none"
        />

        {/* Status Badge Pill - Positioned to the right of character */}
        <div className={`absolute top-2 -right-4 flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-medium shadow-lg transition-all duration-300 ${
          agentStatus === 'idle' 
            ? 'bg-green-500/20 text-green-400 border border-green-500/30' 
            : agentStatus === 'thinking' 
              ? 'bg-amber-500/20 text-amber-400 border border-amber-500/30 animate-pulse'
              : 'bg-blue-500/20 text-blue-400 border border-blue-500/30 shadow-[0_0_15px_rgba(59,130,246,0.4)]'
        }`}>
          {agentStatus === 'idle' && <FiCheck className="w-3 h-3" />}
          {agentStatus === 'thinking' && <FiCpu className="w-3 h-3" />}
          {agentStatus === 'executing' && <FiTerminal className="w-3 h-3" />}
          <span>{agentStatus === 'idle' ? t('statusReady') : agentStatus === 'thinking' ? t('statusThinking') : t('statusExecuting')}</span>
        </div>
      </button>
    </div>
  );
};

export default FloatingDropletCompanion;
