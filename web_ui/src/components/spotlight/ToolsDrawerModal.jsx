import React from 'react';
import { FiX, FiCheck, FiSliders, FiTool, FiCrosshair } from 'react-icons/fi';
import { useI18n } from '../../hooks/useI18n.js';

export default function ToolsDrawerModal({
  isOpen,
  onClose,
  toolsConfig = {},
  onSaveConfig,
  onCalibrateScreen
}) {
  const { t } = useI18n();

  if (!isOpen) return null;

  const toolCategories = [
    {
      name: t('toolCatOs'),
      tools: [
        { id: 'control_pc', name: t('toolMouseKey') },
        { id: 'launch_app', name: t('toolLaunchApp') },
        { id: 'kill_process', name: t('toolKillProc') },
        { id: 'take_screenshot', name: t('toolScreenshot') }
      ]
    },
    {
      name: t('toolCatFiles'),
      tools: [
        { id: 'read_file', name: t('toolReadFiles') },
        { id: 'write_file', name: t('toolWriteFiles') },
        { id: 'edit_file', name: t('toolEditFiles') },
        { id: 'delete_file', name: t('toolDeleteFiles') },
        { id: 'list_dir', name: t('toolListDirs') }
      ]
    },
    {
      name: t('toolCatTerminal'),
      tools: [
        { id: 'execute_command', name: t('toolExecShell') },
        { id: 'run_background_task', name: t('toolBgTasks') }
      ]
    },
    {
      name: t('toolCatWeb'),
      tools: [
        { id: 'web_search', name: t('toolSearchWeb') },
        { id: 'read_webpage', name: t('toolReadWeb') },
        { id: 'browser_automation', name: t('toolBrowserAuto') }
      ]
    },
    {
      name: t('toolCatDiag'),
      tools: [
        { id: 'system_info', name: t('toolSysInfo') },
        { id: 'manage_tasks', name: t('toolManageTasks') },
        { id: 'request_permission', name: t('toolReqPerms') },
        { id: 'auto_reviewer', name: t('toolAutoRev') }
      ]
    }
  ];

  const handleToggle = (toolId) => {
    const updated = {
      ...toolsConfig,
      [toolId]: toolsConfig[toolId] === false ? true : false
    };
    if (onSaveConfig) {
      onSaveConfig(updated);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm select-none">
      <div className="relative w-full max-w-xl rounded-2xl win7-glass win7-window-active text-slate-100 flex flex-col max-h-[85vh] overflow-hidden shadow-2xl">
        
        {/* Titlebar */}
        <div className="flex items-center justify-between px-5 py-3 win7-titlebar shrink-0">
          <div className="flex items-center gap-2.5">
            <FiSliders size={18} style={{ color: 'var(--color-brand-light)' }} />
            <div>
              <h3 className="text-sm font-bold text-white drop-shadow">
                {t('toolsDrawerTitle')}
              </h3>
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

        {/* Scrollable Categories List */}
        <div className="flex-1 overflow-y-auto space-y-4 p-5 custom-scrollbar win7-body-container">
          {toolCategories.map((cat, cIdx) => (
            <div key={cIdx} className="rounded-xl bg-black/40 border border-white/10 p-3.5">
              <div style={{ color: "var(--color-brand-light)" }} className="text-xs font-bold mb-2.5 pb-1 border-b border-white/10">
                {cat.name}
              </div>
              <div className="space-y-1">
                {cat.tools.map((tl) => {
                  const isEnabled = toolsConfig[tl.id] !== false;
                  return (
                    <button
                      key={tl.id}
                      onClick={() => handleToggle(tl.id)}
                      className="w-full flex items-center justify-between px-2.5 py-1.5 rounded-lg hover:bg-white/10 text-xs transition-colors cursor-pointer"
                    >
                      <span className="text-slate-200">{tl.name}</span>
                      <div className={`w-4 h-4 rounded-md border flex items-center justify-center transition-colors ${
                        isEnabled ? 'btn-brand-primary border-brand text-white shadow-sm' : 'border-white/20 bg-black/20'
                      }`}>
                        {isEnabled && <FiCheck size={11} />}
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>
          ))}
        </div>

        {/* Footer */}
        <div className="px-5 py-3 border-t border-white/10 shrink-0 flex items-center gap-2 bg-black/40 backdrop-blur-md">
          {onCalibrateScreen && (
            <button
              onClick={() => {
                onCalibrateScreen();
                onClose();
              }}
              className="flex-1 py-2 px-3 rounded-xl bg-cyan-600/20 hover:bg-cyan-600/30 text-cyan-200 border border-cyan-500/30 font-bold text-xs transition-all flex items-center justify-center gap-2 cursor-pointer shadow-sm hover:brightness-110"
              title={t('calibrateScreenDesc')}
            >
              <FiCrosshair size={14} />
              <span>{t('calibrateScreenBtn')}</span>
            </button>
          )}

          <button
            onClick={onClose}
            style={{ background: "linear-gradient(135deg, var(--color-brand) 0%, var(--color-brand-dark) 100%)", boxShadow: "0 4px 15px var(--color-brand-glow)" }} className="py-2 px-6 rounded-xl text-white font-bold text-xs transition-all shadow-lg cursor-pointer hover:brightness-110"
          >
            {t('close')}
          </button>
        </div>

      </div>
    </div>
  );
}
