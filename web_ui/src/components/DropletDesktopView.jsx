import { APP_CONFIG } from '../constants/config.js';
import { resolveCharacterSrc } from '../constants/characters.js';
import React, { useState, useEffect, useRef } from 'react';
import { FiX } from 'react-icons/fi';
import { useI18n } from '../hooks/useI18n.js';

const DEFAULT_AVATAR = APP_CONFIG.DROPLET.DEFAULT_AVATAR;
const MIN_SIZE = APP_CONFIG.DROPLET.MIN_SIZE;
const MAX_SIZE = APP_CONFIG.DROPLET.MAX_SIZE;

export default function DropletDesktopView() {
  const { t } = useI18n();
  const [size, setSize] = useState(() => {
    try {
      const savedAss = localStorage.getItem('taligent_active_assistant');
      if (savedAss) {
        const p = JSON.parse(savedAss);
        if (p?.droplet_size) return Number(p.droplet_size);
      }
      const savedSize = localStorage.getItem('taligent_droplet_size');
      if (savedSize) return Number(savedSize);
    } catch {}
    return APP_CONFIG.DROPLET.DEFAULT_SIZE;
  });

  const [status, setStatus] = useState('idle');
  const [thoughtText, setThoughtText] = useState('');
  const [isDragging, setIsDragging] = useState(false);
  const [funEffectsEnabled, setFunEffectsEnabled] = useState(true);
  const [isBubbleVisible, setIsBubbleVisible] = useState(false);
  const bubbleTimerRef = useRef(null);
  const lastShownTextRef = useRef('');

  const [avatarUrl, setAvatarUrl] = useState(() => {
    try {
      const saved = localStorage.getItem('taligent_active_assistant');
      if (saved) {
        const parsed = JSON.parse(saved);
        if (parsed?.avatar_file) return resolveCharacterSrc(parsed.avatar_file, DEFAULT_AVATAR);
      }
    } catch {}
    return DEFAULT_AVATAR;
  });

  // 3D Spring-Mass Physics State (Ported from overlay/jelly_physics.py)
  const physicsRef = useRef({
    scaleX: 1.0,
    scaleY: 1.0,
    velScaleX: 0.0,
    velScaleY: 0.0,
    rollDeg: 0.0,
    velRoll: 0.0,
    kSpring: 0.14,
    cDamping: 0.82,
    velX: 0.0,
    velY: 0.0,
    lastTime: performance.now(),
    breathingPhase: 0.0,
    thinkingPhase: 0.0,
    eyeOffsetX: 0.0,
    eyeOffsetY: 0.0,
  });

  const [transformStyle, setTransformStyle] = useState({
    transform: 'scale(1) rotate(0deg)',
    filter: 'drop-shadow(0 0 14px rgba(56,189,248,0.45))'
  });


  // Dynamic click-through forwarding for transparent window
  const handleContainerMouseEnter = () => {
    if (window.electronAPI?.setDropletIgnoreMouseEvents) {
      window.electronAPI.setDropletIgnoreMouseEvents(true, { forward: true });
    }
  };

  const handleInteractiveMouseEnter = (e) => {
    e.stopPropagation();
    if (window.electronAPI?.setDropletIgnoreMouseEvents) {
      window.electronAPI.setDropletIgnoreMouseEvents(false);
    }
  };

  const handleInteractiveMouseLeave = (e) => {
    e.stopPropagation();
    if (window.electronAPI?.setDropletIgnoreMouseEvents) {
      window.electronAPI.setDropletIgnoreMouseEvents(true, { forward: true });
    }
  };

  const isDraggingRef = useRef(false);
  const lastMousePos = useRef({ x: 0, y: 0 });
  const startPosRef = useRef({ x: 0, y: 0 });
  const animFrameRef = useRef(null);

  // 60fps Jelly Animation
  useEffect(() => {
    let active = true;

    const runPhysicsLoop = (now) => {
      if (!active) return;
      const phys = physicsRef.current;
      const dt = Math.min((now - phys.lastTime) / 1000, 0.05);
      phys.lastTime = now;

      if (funEffectsEnabled) {
        if (!isDraggingRef.current) {
          const fx = (1.0 - phys.scaleX) * phys.kSpring;
          phys.velScaleX = (phys.velScaleX + fx) * phys.cDamping;
          phys.scaleX += phys.velScaleX;

          const fy = (1.0 - phys.scaleY) * phys.kSpring;
          phys.velScaleY = (phys.velScaleY + fy) * phys.cDamping;
          phys.scaleY += phys.velScaleY;

          const fRoll = (0.0 - phys.rollDeg) * 0.12;
          phys.velRoll = (phys.velRoll + fRoll) * 0.85;
          phys.rollDeg += phys.velRoll;

          phys.breathingPhase += dt * 2.2;
          const breath = Math.sin(phys.breathingPhase) * 0.025;

          let thinkWobbleX = 0;
          let thinkWobbleY = 0;
          let thinkRoll = 0;
          if (status === 'thinking') {
            phys.thinkingPhase += dt * 6.5;
            thinkWobbleX = Math.sin(phys.thinkingPhase) * 0.06;
            thinkWobbleY = -Math.sin(phys.thinkingPhase) * 0.06;
            thinkRoll = Math.cos(phys.thinkingPhase * 0.7) * 4.5;
          } else if (status === 'executing') {
            phys.thinkingPhase += dt * 9.0;
            thinkWobbleX = Math.sin(phys.thinkingPhase * 1.5) * 0.04;
            thinkWobbleY = Math.cos(phys.thinkingPhase * 1.5) * 0.04;
            thinkRoll = Math.sin(phys.thinkingPhase) * 2.5;
          }

          const finalScaleX = phys.scaleX + breath + thinkWobbleX;
          const finalScaleY = phys.scaleY - breath + thinkWobbleY;
          const finalRoll = phys.rollDeg + thinkRoll;

          setTransformStyle({
            transform: `scale(${finalScaleX.toFixed(3)}, ${finalScaleY.toFixed(3)}) rotate(${finalRoll.toFixed(2)}deg)`,
            filter: status === 'thinking' 
              ? 'drop-shadow(0 0 18px rgba(56,189,248,0.75))'
              : status === 'executing'
              ? 'drop-shadow(0 0 20px #38bdf8)'
              : 'drop-shadow(0 0 14px rgba(56,189,248,0.45))'
          });
        } else {
          const speed = Math.hypot(phys.velX, phys.velY);
          const maxSquish = Math.min(speed / 45, 0.22);
          const targetScaleX = 1.0 - maxSquish * 0.7;
          const targetScaleY = 1.0 + maxSquish * 0.9;
          const targetRoll = Math.max(-18, Math.min(18, phys.velX * 0.45));

          phys.scaleX += (targetScaleX - phys.scaleX) * 0.3;
          phys.scaleY += (targetScaleY - phys.scaleY) * 0.3;
          phys.rollDeg += (targetRoll - phys.rollDeg) * 0.3;

          setTransformStyle({
            transform: `scale(${phys.scaleX.toFixed(3)}, ${phys.scaleY.toFixed(3)}) rotate(${phys.rollDeg.toFixed(2)}deg)`,
            filter: 'drop-shadow(0 0 18px rgba(56,189,248,0.65)) scale(1.02)'
          });
        }
      } else {
        setTransformStyle({
          transform: 'scale(1) rotate(0deg)',
          filter: 'drop-shadow(0 0 14px rgba(56,189,248,0.45))'
        });
      }

      animFrameRef.current = requestAnimationFrame(runPhysicsLoop);
    };

    animFrameRef.current = requestAnimationFrame(runPhysicsLoop);
    return () => {
      active = false;
      if (animFrameRef.current) cancelAnimationFrame(animFrameRef.current);
    };
  }, [funEffectsEnabled, status]);

  useEffect(() => {
    document.documentElement.classList.add('transparent-window');
    document.body.classList.add('transparent-window');
    const rootEl = document.getElementById('root');
    if (rootEl) rootEl.classList.add('transparent-window');

    try {
      const savedAss = JSON.parse(localStorage.getItem('taligent_active_assistant') || '{}');
      const shouldPin = savedAss?.always_on_top !== undefined ? Boolean(savedAss.always_on_top) : true;
      if (window.electronAPI?.setDropletAlwaysOnTop) {
        window.electronAPI.setDropletAlwaysOnTop(shouldPin);
      }
    } catch {}

    const handleAssistantSync = (config) => {
      if (!config) return;
      if (config?.always_on_top !== undefined && window.electronAPI?.setDropletAlwaysOnTop) {
        window.electronAPI.setDropletAlwaysOnTop(Boolean(config.always_on_top));
      }
      if (config?.avatar_file) {
        setAvatarUrl(resolveCharacterSrc(config.avatar_file, DEFAULT_AVATAR));
      }
      const rawSize = config?.droplet_size || config?.scale_size;
      if (rawSize) {
        const newS = Math.max(MIN_SIZE, Math.min(MAX_SIZE, Number(rawSize)));
        setSize(newS);
        if (window.electronAPI?.resizeDroplet) {
          window.electronAPI.resizeDroplet({ width: newS + 140, height: newS + 180 });
        }
      }
      if (config?.fun_effects !== undefined) {
        setFunEffectsEnabled(Boolean(config.fun_effects));
      }
    };

    const handleStatusSync = (data) => {
      if (!data) return;

      if (data.hideBubble) {
        if (bubbleTimerRef.current) {
          clearTimeout(bubbleTimerRef.current);
          bubbleTimerRef.current = null;
        }
        setStatus('idle');
        setIsBubbleVisible(false);
        setThoughtText('');
        lastShownTextRef.current = '';
        return;
      }

      const nextStatus = data.status || 'idle';
      setStatus(nextStatus);

      if (nextStatus === 'thinking' || nextStatus === 'executing') {
        const rawText = (data.thought || data.text || '').trim();
        const shortText = rawText.length > 140 ? rawText.slice(0, 140) + '...' : rawText;
        const display = shortText || (nextStatus === 'thinking' ? t('analyzingRequest') : t('executingStep'));
        if (display === lastShownTextRef.current) return;
        lastShownTextRef.current = display;
        setThoughtText(display);
        setIsBubbleVisible(true);
        if (bubbleTimerRef.current) clearTimeout(bubbleTimerRef.current);
        bubbleTimerRef.current = setTimeout(() => {
          setIsBubbleVisible(false);
        }, 4500);
      } else {
        const respText = (data.response || data.text || '').trim();
        if (respText) {
          const shortResp = respText.length > 140 ? respText.slice(0, 140) + '...' : respText;
          if (shortResp === lastShownTextRef.current) return;
          lastShownTextRef.current = shortResp;
          setThoughtText(shortResp);
          setIsBubbleVisible(true);
          if (bubbleTimerRef.current) clearTimeout(bubbleTimerRef.current);
          bubbleTimerRef.current = setTimeout(() => {
            setIsBubbleVisible(false);
            setThoughtText('');
          }, 4500);
        } else {
          if (bubbleTimerRef.current) clearTimeout(bubbleTimerRef.current);
          setIsBubbleVisible(false);
          setThoughtText('');
          lastShownTextRef.current = '';
        }
      }
    };

    let unsubscribeSync = null;
    let unsubscribeStatus = null;
    if (window.electronAPI?.onAssistantConfigSync) {
      unsubscribeSync = window.electronAPI.onAssistantConfigSync(handleAssistantSync);
    }
    if (window.electronAPI?.onAgentStatusSync) {
      unsubscribeStatus = window.electronAPI.onAgentStatusSync(handleStatusSync);
    }

    const handleStorage = (e) => {
      if ((e.key === 'taligent_active_assistant' || e.key === 'taligent_droplet_size') && e.newValue) {
        try {
          if (e.key === 'taligent_droplet_size') {
            const sz = Number(e.newValue);
            if (!isNaN(sz)) {
              setSize(sz);
              if (window.electronAPI?.resizeDroplet) {
                window.electronAPI.resizeDroplet({ width: sz + 140, height: sz + 180 });
              }
            }
          } else {
            const parsed = JSON.parse(e.newValue);
            handleAssistantSync(parsed);
          }
        } catch {}
      }
    };
    window.addEventListener('storage', handleStorage);

    const handleMouseMove = (e) => {
      if (!isDraggingRef.current) return;
      const dx = e.screenX - lastMousePos.current.x;
      const dy = e.screenY - lastMousePos.current.y;
      lastMousePos.current = { x: e.screenX, y: e.screenY };

      physicsRef.current.velX = dx;
      physicsRef.current.velY = dy;

      if (window.electronAPI?.moveDroplet) {
        window.electronAPI.moveDroplet({ deltaX: dx, deltaY: dy });
      }
    };

    const handleMouseUp = (e) => {
      if (!isDraggingRef.current) return;
      isDraggingRef.current = false;
      setIsDragging(false);

      physicsRef.current.velScaleX = (Math.random() - 0.5) * 0.18;
      physicsRef.current.velScaleY = (Math.random() - 0.5) * 0.18;
      physicsRef.current.velRoll = (Math.random() - 0.5) * 8.0;

      const clickDist = Math.hypot(e.screenX - startPosRef.current.x, e.screenY - startPosRef.current.y);
      if (e.button === 0 && clickDist < 5) {
        if (window.electronAPI?.toggleSpotlight) {
          window.electronAPI.toggleSpotlight();
        }
      }
    };

    window.addEventListener('mousemove', handleMouseMove);
    window.addEventListener('mouseup', handleMouseUp);

    return () => {
      window.removeEventListener('mousemove', handleMouseMove);
      window.removeEventListener('mouseup', handleMouseUp);
      if (unsubscribeSync) unsubscribeSync();
      if (unsubscribeStatus) unsubscribeStatus();
      window.removeEventListener('storage', handleStorage);
    };
  }, []);

  const handleMouseDown = (e) => {
    if (e.button !== 0) return;
    isDraggingRef.current = true;
    setIsDragging(true);
    lastMousePos.current = { x: e.screenX, y: e.screenY };
    startPosRef.current = { x: e.screenX, y: e.screenY };
    physicsRef.current.scaleX = 1.15;
    physicsRef.current.scaleY = 0.88;
  };

  return (
    <div onMouseEnter={handleContainerMouseEnter} className="w-screen h-screen flex items-center justify-center relative overflow-visible select-none bg-transparent">
      {/* Droplet Mascot Container */}
      <div 
        onMouseEnter={handleInteractiveMouseEnter}
        onMouseLeave={handleInteractiveMouseLeave}
        onMouseDown={handleMouseDown}
        onContextMenu={(e) => {
          e.preventDefault();
          e.stopPropagation();
          window.electronAPI?.showDropletContextMenu?.();
        }}
        style={{ width: size + 'px', height: size + 'px' }}
        className="relative flex items-center justify-center cursor-grab active:cursor-grabbing transition-transform overflow-visible"
      >
        {/* Speech Thought Bubble Positioned Above Mascot Head */}
        {isBubbleVisible && (status === 'thinking' || status === 'executing' || Boolean(thoughtText?.trim())) && (
          <div 
            onMouseEnter={handleInteractiveMouseEnter}
            onMouseLeave={handleInteractiveMouseLeave}
            style={{ 
              maxWidth: 'min(320px, calc(100vw - 32px))', 
              minWidth: '180px',
              width: 'max-content',
              bottom: 'calc(100% + 18px)',
              left: '50%',
              transform: 'translateX(-50%)',
              borderColor: 'rgba(56, 189, 248, 0.6)',
              boxShadow: '0 0 24px rgba(56, 189, 248, 0.45), inset 0 0 12px rgba(56, 189, 248, 0.15)',
              background: 'linear-gradient(145deg, rgba(15, 23, 42, 0.95), rgba(8, 47, 73, 0.95))'
            }}
            className="absolute z-30 px-3.5 py-2.5 rounded-2xl border backdrop-blur-2xl text-white text-xs transition-all duration-300 animate-in fade-in zoom-in-95 pointer-events-auto select-none"
          >
            <div className="flex items-center justify-between gap-2 mb-1.5">
              <div className="flex items-center gap-1.5 text-[10px] text-cyan-300 font-bold uppercase tracking-wider">
                <span className="w-2 h-2 rounded-full bg-cyan-400 animate-ping shrink-0" />
                <span>{status === 'thinking' ? t('statusThinking') : status === 'executing' ? t('statusExecuting') : t('answerReceived')}</span>
              </div>
              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  setIsBubbleVisible(false);
                  if (bubbleTimerRef.current) clearTimeout(bubbleTimerRef.current);
                }}
                className="p-0.5 rounded-md text-slate-400 hover:text-white hover:bg-white/20 transition-colors cursor-pointer"
                title={t('closeBubble')}
              >
                <FiX size={13} />
              </button>
            </div>
            <p dir="auto" className="line-clamp-2 max-h-[44px] overflow-hidden text-slate-100 leading-relaxed font-sans text-xs text-start">
              {thoughtText?.trim() || (status === 'thinking' ? t('analyzingRequest') : t('executingStep'))}
            </p>
            {/* Pointer arrow directing right at the character head */}
            <div 
              style={{ borderColor: 'rgba(56, 189, 248, 0.6)' }}
              className="absolute -bottom-1.5 left-1/2 -translate-x-1/2 w-3 h-3 bg-slate-900 border-r border-b rotate-45" 
            />
          </div>
        )}
        {/* Floating Effervescent Jelly Bubbles */}
        {funEffectsEnabled && (
          <div className="absolute inset-0 pointer-events-none overflow-visible">
            {[0, 1, 2, 3, 4, 5, 6].map((i) => {
              const bSize = 6 + (i % 3) * 4;
              const leftOffset = 18 + ((i * 13) % 64);
              const duration = 2.8 + (i % 3) * 0.7;
              const delay = (i * 0.55) % 2.8;
              return (
                <div
                  key={i}
                  style={{
                    width: `${bSize}px`,
                    height: `${bSize}px`,
                    left: `${leftOffset}%`,
                    bottom: `${Math.round(size * 0.12)}px`,
                    background: status === 'thinking' 
                      ? 'radial-gradient(circle at 35% 35%, rgba(255,255,255,0.95), rgba(56,189,248,0.5) 60%, rgba(2,132,199,0.2) 100%)'
                      : 'radial-gradient(circle at 35% 35%, rgba(255,255,255,0.85), rgba(186,230,253,0.4) 60%, transparent 100%)',
                    border: '1px solid rgba(255,255,255,0.5)',
                    boxShadow: '0 0 8px var(--color-brand-glow, rgba(2,132,199,0.4))',
                    animation: `dropletFloatUp ${duration}s ease-in-out infinite`,
                    animationDelay: `${delay}s`,
                    opacity: status === 'idle' ? 0.45 : 0.95
                  }}
                  className="absolute rounded-full pointer-events-none"
                />
              );
            })}
          </div>
        )}
        <img 
          src={avatarUrl}
          onError={(e) => { e.target.onerror = null; e.target.src = '/characters/char_11_droplet.png'; }}
          alt="TaliGent Assistant" 
          style={{ 
            width: size + 'px',
            height: size + 'px',
            ...transformStyle,
            transition: isDragging ? 'none' : 'transform 0.05s ease-out',
            transformOrigin: '50% 80%'
          }}
          className="object-contain pointer-events-none select-none"
        />

        
      </div>
    </div>
  );
}
