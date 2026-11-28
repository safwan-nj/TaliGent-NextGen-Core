import React, { useState, useMemo } from 'react';
import { FiMessageSquare, FiX, FiPlus, FiSearch, FiTrash2, FiEdit2, FiCheck, FiFolder, FiFolderPlus, FiMonitor } from 'react-icons/fi';
import { FaWhatsapp } from 'react-icons/fa';
import { useI18n } from '../hooks/useI18n.js';

const HistorySidebar = ({ 
  isOpen, 
  onClose, 
  sessions = [], 
  activeSessionId, 
  onSelectSession, 
  onNewSession, 
  onNewProjectWorkspace,
  onDeleteSession,
  onRenameSession
}) => {
  const { t, dir, lang } = useI18n();
  const [searchQuery, setSearchQuery] = useState('');
  const [activeFilter, setActiveFilter] = useState('all'); // 'all' | 'project' | 'general' | 'whatsapp'
  const [editingId, setEditingId] = useState(null);
  const [editingTitle, setEditingTitle] = useState('');

  const startRename = (e, session) => {
    e.stopPropagation();
    setEditingId(session.id);
    setEditingTitle(session.title || '');
  };

  const commitRename = (e, sessionId) => {
    if (e) e.stopPropagation();
    const trimmed = (editingTitle || '').trim();
    if (trimmed && typeof onRenameSession === 'function') {
      onRenameSession(sessionId, trimmed);
    }
    setEditingId(null);
    setEditingTitle('');
  };

  const cancelRename = (e) => {
    if (e) e.stopPropagation();
    setEditingId(null);
    setEditingTitle('');
  };

  // Helper to determine session type
  const isWhatsAppSession = (s) => {
    return Boolean(
      s.channel === 'whatsapp' ||
      s.category === 'whatsapp' ||
      s.section === 'WhatsApp' ||
      (s.id && s.id.startsWith('whatsapp-'))
    );
  };

  // Counts for filter tabs
  const counts = useMemo(() => {
    const waCount = sessions.filter(isWhatsAppSession).length;
    const projectCount = sessions.filter(s => Boolean(s.workspace_root) && !isWhatsAppSession(s)).length;
    const generalCount = sessions.filter(s => !Boolean(s.workspace_root) && !isWhatsAppSession(s)).length;
    return {
      all: sessions.length,
      project: projectCount,
      general: generalCount,
      whatsapp: waCount
    };
  }, [sessions]);

  // Filtered sessions by category + search query
  const filteredSessions = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return sessions.filter(s => {
      const isWA = isWhatsAppSession(s);
      const isProject = Boolean(s.workspace_root) && !isWA;
      const isGeneral = !isProject && !isWA;

      if (activeFilter === 'project' && !isProject) return false;
      if (activeFilter === 'general' && !isGeneral) return false;
      if (activeFilter === 'whatsapp' && !isWA) return false;

      if (!q) return true;
      const titleMatch = (s.title || '').toLowerCase().includes(q);
      const wsMatch = (s.workspace_root || '').toLowerCase().includes(q);
      const phoneMatch = (s.phone || '').toLowerCase().includes(q);
      const msgMatch = Array.isArray(s.messages) && s.messages.some(m => (m.text || m.content || '').toLowerCase().includes(q));
      return titleMatch || wsMatch || phoneMatch || msgMatch;
    });
  }, [sessions, activeFilter, searchQuery]);

  return (
    <>
      {/* Backdrop Overlay */}
      {isOpen && (
        <div 
          className="fixed inset-0 bg-black/60 backdrop-blur-sm z-40 transition-opacity duration-300"
          onClick={(e) => { e.stopPropagation(); onClose(); }}
          onPointerDown={(e) => { e.stopPropagation(); onClose(); }}
          onMouseDown={(e) => { e.stopPropagation(); onClose(); }}
          style={{ WebkitAppRegion: 'no-drag' }}
        />
      )}

      {/* Sidebar Drawer - Styled with Aero Glass Win7 Window Frame */}
      <aside 
        className={`absolute inset-y-0 ${dir === 'rtl' ? 'right-0 border-l' : 'left-0 border-r'} max-h-full h-full w-[330px] sm:w-[375px] win7-glass win7-window-active z-50 flex flex-col transition-transform duration-300 ease-in-out select-none overflow-hidden ${
          isOpen 
            ? 'translate-x-0' 
            : dir === 'rtl' ? 'translate-x-full' : '-translate-x-full'
        }`}
      >
        {/* Header with authentic Aero Glass Titlebar */}
        <div className="flex items-center justify-between px-5 py-3 win7-titlebar shrink-0" style={{ WebkitAppRegion: 'no-drag' }}>
          <div className="flex items-center gap-2.5 text-white font-bold text-sm drop-shadow-md">
            <FiMessageSquare 
              style={{ color: 'var(--color-brand-light)' }}
              className="w-4 h-4" 
            />
            <h2>{t('history')}</h2>
            <span className="text-[10px] px-2 py-0.5 rounded-full bg-white/10 text-slate-300 font-mono">
              {sessions.length}
            </span>
          </div>
          <button 
            type="button"
            onClick={(e) => {
              e.preventDefault();
              e.stopPropagation();
              if (onClose) onClose();
            }}
            style={{ WebkitAppRegion: 'no-drag', pointerEvents: 'auto' }}
            className="w-8 h-6 flex items-center justify-center win-btn-close text-white transition-all shadow-md cursor-pointer active:scale-95"
            title={t('close')}
          >
            <FiX size={15} />
          </button>
        </div>

        {/* Content Scroll Area with win7-body-container */}
        <div className="flex-1 overflow-y-auto p-3.5 space-y-3 custom-scrollbar win7-body-container">
          
          {/* Dual Action Buttons: New General Chat & New Project Chat */}
          <div className="grid grid-cols-2 gap-2">
            <button 
              onClick={onNewSession}
              style={{ 
                background: 'linear-gradient(135deg, var(--color-brand) 0%, var(--color-brand-dark) 100%)',
                boxShadow: '0 4px 12px var(--color-brand-glow)'
              }}
              className="rounded-xl flex items-center justify-center gap-1.5 py-2 px-2.5 text-white font-semibold text-xs transition-all cursor-pointer active:scale-95 hover:brightness-110"
            >
              <FiPlus className="w-3.5 h-3.5 shrink-0" />
              <span className="truncate">{t('generalChatShort')}</span>
            </button>

            <button 
              onClick={onNewProjectWorkspace}
              style={{
                borderColor: 'var(--color-brand-border)',
                backgroundColor: 'var(--color-brand-bg-dark)',
                color: 'var(--color-brand-light)'
              }}
              className="rounded-xl border flex items-center justify-center gap-1.5 py-2 px-2.5 font-semibold text-xs transition-all cursor-pointer active:scale-95 hover:brightness-110 text-white"
            >
              <FiFolderPlus className="w-3.5 h-3.5 shrink-0" style={{ color: 'var(--color-brand-light)' }} />
              <span className="truncate">{t('newProjectShort')}</span>
            </button>
          </div>

          {/* Category Filter Tabs (All | Projects | General | WhatsApp) */}
          <div className="grid grid-cols-4 gap-1 p-1 rounded-xl bg-black/35 border border-white/10 text-[10px]">
            <button
              onClick={() => setActiveFilter('all')}
              style={activeFilter === 'all' ? { backgroundColor: 'var(--color-brand)', color: '#fff' } : {}}
              className={`py-1.5 px-1 rounded-lg font-medium transition-all cursor-pointer flex items-center justify-center gap-0.5 ${
                activeFilter === 'all' ? 'shadow-sm font-bold' : 'text-slate-400 hover:text-white hover:bg-white/5'
              }`}
            >
              <span>{t('allFilter')}</span>
              <span className="text-[9px] opacity-80">({counts.all})</span>
            </button>

            <button
              onClick={() => setActiveFilter('project')}
              style={activeFilter === 'project' ? { backgroundColor: 'var(--color-brand)', color: '#fff' } : {}}
              className={`py-1.5 px-1 rounded-lg font-medium transition-all cursor-pointer flex items-center justify-center gap-0.5 ${
                activeFilter === 'project' ? 'shadow-sm font-bold' : 'text-slate-400 hover:text-white hover:bg-white/5'
              }`}
            >
              <FiFolder className="w-2.5 h-2.5 shrink-0" />
              <span>{t('projectsFilter')}</span>
              <span className="text-[9px] opacity-80">({counts.project})</span>
            </button>

            <button
              onClick={() => setActiveFilter('general')}
              style={activeFilter === 'general' ? { backgroundColor: 'var(--color-brand)', color: '#fff' } : {}}
              className={`py-1.5 px-1 rounded-lg font-medium transition-all cursor-pointer flex items-center justify-center gap-0.5 ${
                activeFilter === 'general' ? 'shadow-sm font-bold' : 'text-slate-400 hover:text-white hover:bg-white/5'
              }`}
            >
              <FiMonitor className="w-2.5 h-2.5 shrink-0" />
              <span>{t('generalFilter')}</span>
              <span className="text-[9px] opacity-80">({counts.general})</span>
            </button>

            <button
              onClick={() => setActiveFilter('whatsapp')}
              style={activeFilter === 'whatsapp' ? { backgroundColor: '#16a34a', color: '#fff' } : {}}
              className={`py-1.5 px-1 rounded-lg font-medium transition-all cursor-pointer flex items-center justify-center gap-0.5 ${
                activeFilter === 'whatsapp' ? 'shadow-sm font-bold' : 'text-emerald-400/80 hover:text-emerald-300 hover:bg-white/5'
              }`}
            >
              <FaWhatsapp className="w-2.5 h-2.5 shrink-0 text-emerald-400" />
              <span>{t('whatsappFilter')}</span>
              <span className="text-[9px] opacity-80">({counts.whatsapp})</span>
            </button>
          </div>

          {/* Search Input */}
          <div className="relative">
            <FiSearch className={`absolute top-1/2 -translate-y-1/2 ${dir === 'rtl' ? 'right-3' : 'left-3'} text-slate-400 w-3.5 h-3.5`} />
            <input 
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder={t('searchHistoryPlaceholder')} 
              className={`w-full py-2 ${dir === 'rtl' ? 'pr-9 pl-7 text-right' : 'pl-9 pr-7 text-left'} rounded-xl border border-white/10 bg-black/35 focus:border-brand text-xs text-slate-200 placeholder-slate-500 outline-none transition-colors`}
            />
            {searchQuery && (
              <button
                onClick={() => setSearchQuery('')}
                className={`absolute top-1/2 -translate-y-1/2 ${dir === 'rtl' ? 'left-2.5' : 'right-2.5'} text-slate-400 hover:text-white cursor-pointer`}
              >
                <FiX size={13} />
              </button>
            )}
          </div>

          {/* Sessions List */}
          <div className="space-y-2 pt-1">
            {filteredSessions.length === 0 ? (
              <div className="text-center py-8 text-xs text-slate-400">
                {searchQuery 
                  ? t('noMatchingSessions')
                  : t('noSavedSessions')}
              </div>
            ) : (
              filteredSessions.map((session) => {
                const isActive = session.id === activeSessionId;
                const isWA = isWhatsAppSession(session);
                const isProject = Boolean(session.workspace_root) && !isWA;
                const projectName = isProject ? session.workspace_root.split(/[/\\]/).filter(Boolean).pop() : null;
                const msgCount = Array.isArray(session.messages) ? session.messages.length : 0;

                return (
                  <div 
                    key={session.id}
                    onClick={() => onSelectSession(session)}
                    style={isActive ? {
                      borderColor: isWA ? '#22c55e' : 'var(--color-brand-border-active)',
                      backgroundColor: isWA ? 'rgba(34, 197, 94, 0.15)' : 'var(--color-brand-bg-dark)',
                      boxShadow: isWA ? '0 0 15px rgba(34, 197, 94, 0.25)' : '0 0 15px var(--color-brand-glow)'
                    } : {}}
                    className={`group relative rounded-xl p-2.5 border transition-all cursor-pointer flex items-start justify-between gap-2 ${
                      isActive 
                        ? 'text-white' 
                        : isWA 
                          ? 'border-emerald-500/20 bg-emerald-950/20 hover:border-emerald-500 hover:bg-emerald-900/30 text-slate-300 hover:text-white'
                          : 'border-white/10 bg-black/25 hover:border-brand hover:bg-white/10 text-slate-300 hover:text-white'
                    }`}
                  >
                    <div className="flex flex-col gap-1.5 overflow-hidden flex-1 min-w-0">
                      {/* Top Row: Scope Badge (WhatsApp vs Project vs General) + Timestamp */}
                      <div className="flex items-center justify-between gap-1.5">
                        {isWA ? (
                          <span 
                            title={session.phone || session.title}
                            className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-emerald-500/20 border border-emerald-500/40 text-emerald-300 text-[10px] font-semibold truncate max-w-[180px]"
                          >
                            <FaWhatsapp className="w-2.5 h-2.5 shrink-0 text-emerald-400" />
                            <span className="truncate">{session.phone || t('whatsappChat')}</span>
                          </span>
                        ) : isProject ? (
                          <span 
                            title={session.workspace_root}
                            className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-amber-500/15 border border-amber-500/30 text-amber-300 text-[10px] font-semibold truncate max-w-[180px]"
                          >
                            <FiFolder className="w-2.5 h-2.5 shrink-0" />
                            <span className="truncate">{t('projectTitlePrefix', { name: projectName })}</span>
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-sky-500/15 border border-sky-500/25 text-sky-300 text-[10px] font-medium">
                            <FiMonitor className="w-2.5 h-2.5 shrink-0" />
                            <span>{t('generalChatShort')}</span>
                          </span>
                        )}

                        <span className="text-[9px] text-slate-400 font-mono shrink-0">
                          {msgCount > 0 ? `${msgCount} ${t('msgsCount')}` : t('newSessionTag')}
                        </span>
                      </div>

                      {/* Session Title (or inline rename input) */}
                      {editingId === session.id ? (
                        <div
                          className="flex items-center gap-1"
                          onClick={(e) => e.stopPropagation()}
                        >
                          <input
                            type="text"
                            autoFocus
                            value={editingTitle}
                            onChange={(e) => setEditingTitle(e.target.value)}
                            onKeyDown={(e) => {
                              if (e.key === 'Enter') {
                                e.preventDefault();
                                commitRename(e, session.id);
                              } else if (e.key === 'Escape') {
                                e.preventDefault();
                                cancelRename(e);
                              }
                            }}
                            placeholder={t('renamePlaceholder')}
                            className="w-full min-w-0 px-2 py-1 rounded-lg border border-brand bg-black/50 text-xs text-white outline-none"
                          />
                          <button
                            type="button"
                            onClick={(e) => commitRename(e, session.id)}
                            className="p-1 rounded-lg bg-emerald-500/20 text-emerald-300 hover:bg-emerald-500/35 shrink-0 cursor-pointer"
                            title={t('save')}
                          >
                            <FiCheck className="w-3.5 h-3.5" />
                          </button>
                          <button
                            type="button"
                            onClick={cancelRename}
                            className="p-1 rounded-lg bg-white/10 text-slate-300 hover:bg-white/20 shrink-0 cursor-pointer"
                            title={t('cancel')}
                          >
                            <FiX className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      ) : (
                        <span className="font-semibold truncate text-xs text-slate-100">
                          {session.title || (isWA ? (session.phone || t('whatsappChat')) : isProject ? t('projectTitlePrefix', { name: projectName }) : t('defaultSessionTitle'))}
                        </span>
                      )}

                      {/* Bottom Row: Timestamp or Folder Path preview */}
                      <div className="flex items-center justify-between text-[10px] text-slate-400">
                        <span className="truncate max-w-[190px]">
                          {isWA ? (session.phone ? t('phonePrefix', { phone: session.phone }) : t('whatsappShort')) : isProject ? session.workspace_root : (session.section || '')}
                        </span>
                        {session.timestamp && (
                          <span className="font-mono text-[9px] opacity-75 shrink-0">{session.timestamp}</span>
                        )}
                      </div>
                    </div>

                    {/* Rename & Delete Actions */}
                    <div className="flex items-center gap-0.5 shrink-0 mt-0.5">
                      {onRenameSession && (
                        <button
                          type="button"
                          onClick={(e) => startRename(e, session)}
                          style={isActive ? { color: 'var(--color-brand-light)' } : {}}
                          className={`p-1.5 rounded-lg transition-all shrink-0 cursor-pointer ${
                            isActive
                              ? 'hover:bg-white/15'
                              : 'opacity-0 group-hover:opacity-100 hover:bg-white/15 text-slate-400 hover:text-white'
                          }`}
                          title={t('renameSession')}
                        >
                          <FiEdit2 className="w-3.5 h-3.5" />
                        </button>
                      )}
                      <button 
                        type="button"
                        onClick={(e) => { e.stopPropagation(); onDeleteSession(session.id); }}
                        style={isActive ? { color: 'var(--color-brand-light)' } : {}}
                        className={`p-1.5 rounded-lg transition-all shrink-0 cursor-pointer ${
                          isActive 
                            ? 'hover:bg-red-500/20 hover:text-red-400' 
                            : 'opacity-0 group-hover:opacity-100 hover:bg-red-500/20 text-slate-400 hover:text-red-400'
                        }`}
                        title={t('deleteSession')}
                      >
                        <FiTrash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                );
              })
            )}
          </div>

        </div>
      </aside>
    </>
  );
};

export default HistorySidebar;
