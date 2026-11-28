import React, { useState, useEffect } from 'react';
import { useI18n } from '../hooks/useI18n.js';

export default function CalibrationOverlay({ onComplete, onCancel }) {
  const { t } = useI18n();

  const [screenSize, setScreenSize] = useState({
    width: window.innerWidth,
    height: window.innerHeight
  });

  useEffect(() => {
    const handleResize = () => {
      setScreenSize({ width: window.innerWidth, height: window.innerHeight });
    };
    window.addEventListener('resize', handleResize);
    return () => window.removeEventListener('resize', handleResize);
  }, []);

  const marginX = Math.max(60, Math.round(screenSize.width * 0.08));
  const marginY = Math.max(60, Math.round(screenSize.height * 0.08));
  const centerX = Math.round(screenSize.width / 2);
  const centerY = Math.round(screenSize.height / 2);

  const targets = [
    { 
      x: marginX, 
      y: marginY, 
      name: t('calibTopLeft')
    },
    { 
      x: screenSize.width - marginX, 
      y: marginY, 
      name: t('calibTopRight')
    },
    { 
      x: screenSize.width - marginX, 
      y: screenSize.height - marginY, 
      name: t('calibBottomRight')
    },
    { 
      x: centerX, 
      y: centerY, 
      name: t('calibScreenCenter')
    }
  ];

  const titleText = t('calibTitle');
  const ofText = t('calibOfWord');
  const descText = t('calibDesc');
  const escText = t('calibEscHint');

  const [currentStep, setCurrentStep] = useState(0);
  const [recordedPoints, setRecordedPoints] = useState([]);

  useEffect(() => {
    const handleKeyDown = (e) => {
      if (e.key === 'Escape') {
        if (onCancel) onCancel();
        if (window.electronAPI?.finishScreenCalibration) {
          window.electronAPI.finishScreenCalibration({ is_calibrated: false, reason: 'cancelled' });
        }
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [onCancel]);

  const handleClick = (e) => {
    const clickPoint = { x: e.clientX, y: e.clientY };
    const nextPoints = [...recordedPoints, clickPoint];
    setRecordedPoints(nextPoints);

    if (currentStep + 1 >= targets.length) {
      const result = {
        is_calibrated: true,
        width: screenSize.width,
        height: screenSize.height,
        dpi_scale: window.devicePixelRatio || 1.0,
        points: nextPoints
      };
      if (onComplete) onComplete(result);
      if (window.electronAPI?.finishScreenCalibration) {
        window.electronAPI.finishScreenCalibration(result);
      }
    } else {
      setCurrentStep(prev => prev + 1);
    }
  };

  const activeTarget = targets[currentStep];

  return (
    <div 
      onClick={handleClick}
      className="fixed inset-0 z-[999999] select-none cursor-crosshair overflow-hidden"
      style={{
        backgroundColor: 'rgba(5, 10, 24, 0.88)',
        backdropFilter: 'blur(6px)',
        width: '100vw',
        height: '100vh'
      }}
    >
      {/* Sci-fi SVG Grid Lines */}
      <svg className="absolute inset-0 w-full h-full pointer-events-none opacity-25">
        <defs>
          <pattern id="calib-grid" width="80" height="80" patternUnits="userSpaceOnUse">
            <path d="M 80 0 L 0 0 0 80" fill="none" stroke="#00d2ff" strokeWidth="0.8" strokeDasharray="3 3" />
          </pattern>
        </defs>
        <rect width="100%" height="100%" fill="url(#calib-grid)" />
        <line x1="50%" y1="0" x2="50%" y2="100%" stroke="#00f5d4" strokeWidth="1" opacity="0.4" />
        <line x1="0" y1="50%" x2="100%" y2="50%" stroke="#00f5d4" strokeWidth="1" opacity="0.4" />
      </svg>

      {/* Target Crosshair & Pulsing Rings */}
      {activeTarget && (
        <div 
          className="absolute pointer-events-none -translate-x-1/2 -translate-y-1/2 transition-all duration-150 ease-out"
          style={{ left: activeTarget.x, top: activeTarget.y }}
        >
          {/* Outer ring */}
          <div className="w-24 h-24 rounded-full border-2 border-cyan-400/80 bg-cyan-400/10 flex items-center justify-center animate-ping absolute -inset-2" />
          <div className="w-20 h-20 rounded-full border-2 border-teal-300 bg-teal-300/15 flex items-center justify-center shadow-[0_0_25px_rgba(0,245,212,0.6)] relative">
            {/* Mid ring */}
            <div className="w-10 h-10 rounded-full border border-white/80 bg-white/20 flex items-center justify-center">
              {/* Bullseye center */}
              <div className="w-3 h-3 rounded-full bg-white shadow-[0_0_12px_#fff] animate-pulse" />
            </div>
            {/* Crosshair lines */}
            <div className="absolute w-28 h-0.5 bg-cyan-400 shadow-[0_0_8px_#00d2ff]" />
            <div className="absolute h-28 w-0.5 bg-cyan-400 shadow-[0_0_8px_#00d2ff]" />
          </div>
        </div>
      )}

      {/* Floating HUD Instruction Box */}
      <div 
        className="absolute left-1/2 -translate-x-1/2 pointer-events-none transition-all duration-300"
        style={{
          top: activeTarget && activeTarget.y < screenSize.height / 2 ? 'auto' : '60px',
          bottom: activeTarget && activeTarget.y < screenSize.height / 2 ? '60px' : 'auto'
        }}
      >
        <div className="px-8 py-5 rounded-2xl bg-slate-900/90 border border-teal-400/40 shadow-[0_10px_40px_rgba(0,0,0,0.8)] backdrop-blur-xl text-center min-w-[420px]">
          <div className="text-sm font-bold text-white drop-shadow flex items-center justify-center gap-2 mb-1.5">
            <span className="inline-block w-2.5 h-2.5 rounded-full bg-cyan-400 shadow-[0_0_10px_#00d2ff] animate-ping" />
            <span>{titleText} ({currentStep + 1} {ofText} {targets.length})</span>
          </div>
          <div className="text-base font-extrabold text-teal-300 mb-2">
            {activeTarget ? activeTarget.name : ''}
          </div>
          <p className="text-xs text-slate-300 leading-relaxed">
            {descText}
          </p>
          <div className="mt-3 pt-2 border-t border-white/10 text-[11px] text-slate-400 font-mono">
            {escText}
          </div>
        </div>
      </div>
    </div>
  );
}
