import React, { useState } from 'react';
import { FiX, FiPlus, FiBookOpen } from 'react-icons/fi';
import { useI18n } from '../../hooks/useI18n.js';

export default function SkillCreatorModal({ isOpen, onClose, onSaveSkill }) {
  const { t } = useI18n();
  const [skillName, setSkillName] = useState('');
  const [skillDesc, setSkillDesc] = useState('');
  const [skillContent, setSkillContent] = useState('');

  if (!isOpen) return null;

  const handleSave = () => {
    if (!skillName.trim() || !skillContent.trim()) {
      return;
    }
    onSaveSkill({
      id: `custom_${Date.now()}`,
      name: skillName.trim(),
      description: skillDesc.trim(),
      content: skillContent.trim()
    });
    setSkillName('');
    setSkillDesc('');
    setSkillContent('');
    onClose();
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-md select-none animate-in fade-in duration-200">
      <div 
        style={{ borderColor: 'var(--color-brand-border)', boxShadow: '0 20px 60px rgba(0,0,0,0.9), 0 0 35px var(--color-brand-glow)' }}
        className="w-full max-w-lg rounded-2xl win7-glass win7-window-active p-6 text-slate-200 relative overflow-hidden"
      >
        
        {/* Header */}
        <div className="flex items-center justify-between pb-3 border-b border-white/10 mb-4">
          <div className="flex items-center gap-2.5">
            <div className="p-2 rounded-xl bg-amber-600/20 text-amber-400">
              <FiBookOpen size={20} />
            </div>
            <div>
              <h2 className="text-base font-bold text-white">{t('customSkill')}</h2>
              <p className="text-[10px] text-slate-400 font-medium">{t('skillCreatorSubtitle')}</p>
            </div>
          </div>
          <button 
            onClick={onClose}
            className="w-8 h-6 flex items-center justify-center win-btn-close text-white transition-all shadow-md cursor-pointer active:scale-95"
            title={t('close')}
          >
            <FiX size={15} />
          </button>
        </div>

        {/* Inputs */}
        <div className="space-y-3 mb-5">
          <div>
            <label className="block text-xs font-semibold text-slate-300 mb-1">{t('skillNameLabel')}</label>
            <input 
              type="text"
              value={skillName}
              onChange={(e) => setSkillName(e.target.value)}
              placeholder={t('skillNamePlaceholder')}
              style={{ borderColor: 'var(--color-brand-border)' }}
              className="w-full px-3 py-2 rounded-xl bg-white/5 border text-xs text-white placeholder-slate-500 outline-none focus:ring-1 focus:ring-brand"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-300 mb-1">{t('skillDescLabel')}</label>
            <input 
              type="text"
              value={skillDesc}
              onChange={(e) => setSkillDesc(e.target.value)}
              placeholder={t('skillDescPlaceholder')}
              style={{ borderColor: 'var(--color-brand-border)' }}
              className="w-full px-3 py-2 rounded-xl bg-white/5 border text-xs text-white placeholder-slate-500 outline-none focus:ring-1 focus:ring-brand"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-300 mb-1">{t('skillContentLabel')}</label>
            <textarea 
              rows={5}
              value={skillContent}
              onChange={(e) => setSkillContent(e.target.value)}
              placeholder={t('skillContentPlaceholder')}
              style={{ borderColor: 'var(--color-brand-border)' }}
              className="w-full px-3 py-2 rounded-xl bg-white/5 border text-xs text-white placeholder-slate-500 outline-none resize-none custom-scrollbar focus:ring-1 focus:ring-brand"
            />
          </div>
        </div>

        {/* Footer Actions */}
        <div className="flex items-center gap-2">
          <button
            onClick={handleSave}
            style={{ 
              background: 'linear-gradient(135deg, var(--color-brand) 0%, var(--color-brand-dark) 100%)',
              boxShadow: '0 4px 15px var(--color-brand-glow)'
            }}
            className="flex-1 py-2.5 rounded-xl text-white font-bold text-xs transition-all shadow-lg hover:brightness-110 cursor-pointer"
          >
            {t('saveSkill')}
          </button>
          <button
            onClick={onClose}
            className="px-4 py-2.5 rounded-xl bg-white/10 hover:bg-white/15 text-slate-300 font-semibold text-xs transition-colors cursor-pointer"
          >
            {t('cancel')}
          </button>
        </div>

      </div>
    </div>
  );
}
