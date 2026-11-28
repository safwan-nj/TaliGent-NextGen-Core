import React from 'react';
import { 
  FiPlay, FiTerminal, FiSearch, FiFolder, FiFileText, 
  FiMusic, FiSettings, FiCpu, FiEye, FiActivity, FiRefreshCw 
} from 'react-icons/fi';
import { useI18n } from '../../hooks/useI18n.js';

export default function WelcomeState({ onSelectSuggestion }) {
  const { t, lang } = useI18n();

  // Dynamic suggestions pool resolved through centralized i18n dictionary
  const allSuggestions = [
    { icon: FiPlay, textKey: 'suggestionYoutube', promptKey: 'suggestionYoutubePrompt' },
    { icon: FiTerminal, textKey: 'suggestionResources', promptKey: 'suggestionResourcesPrompt' },
    { icon: FiSearch, textKey: 'suggestionTechNews', promptKey: 'suggestionTechNewsPrompt' },
    { icon: FiFolder, textKey: 'suggestionDownloads', promptKey: 'suggestionDownloadsPrompt' },
    { icon: FiFileText, textKey: 'suggestionNotepad', promptKey: 'suggestionNotepadPrompt' },
    { icon: FiCpu, textKey: 'suggestionProcesses', promptKey: 'suggestionProcessesPrompt' },
    { icon: FiEye, textKey: 'suggestionScreen', promptKey: 'suggestionScreenPrompt' },
    { icon: FiActivity, textKey: 'suggestionWindows', promptKey: 'suggestionWindowsPrompt' }
  ];

  // Pick random 3 distinct suggestions on mount or when refreshed
  const [selectedSuggestions, setSelectedSuggestions] = React.useState([]);

  const pickRandomSuggestions = React.useCallback(() => {
    const shuffled = [...allSuggestions].sort(() => 0.5 - Math.random());
    setSelectedSuggestions(shuffled.slice(0, 3));
  }, [lang]);

  React.useEffect(() => {
    pickRandomSuggestions();
  }, [pickRandomSuggestions]);

  return (
    <div className="h-full flex flex-col items-center justify-center p-6 text-center select-none animate-in fade-in duration-300">
      
      {/* Centered Glowing Mascot/Star Logo */}
      <div style={{ backgroundColor: "var(--color-brand-bg-dark)", borderColor: "var(--color-brand)", boxShadow: "0 0 35px var(--color-brand-bg-dark)" }} className="w-14 h-14 rounded-3xl flex items-center justify-center border mb-4">
        <span className="text-2xl">✨</span>
      </div>

      <h2 className="text-2xl font-bold text-white mb-2 tracking-tight">
        {t('welcomeTitle')}
      </h2>
      <p className="text-xs text-slate-400 mb-6 max-w-md leading-relaxed">
        {t('welcomeSubtitle')}
      </p>

      {/* Dynamic 3 Suggestion Pills with Re-roll Button */}
      <div className="flex flex-row items-center justify-center gap-2 w-full max-w-2xl mb-6 flex-wrap">
        {selectedSuggestions.map((item, idx) => {
          const IconComp = item.icon;
          const label = t(item.textKey);
          const prompt = t(item.promptKey);
          return (
            <button
              key={item.textKey || idx}
              onClick={() => {
                setTimeout(() => {
                  if (onSelectSuggestion) onSelectSuggestion(prompt);
                }, 0);
              }}
              className="flex items-center gap-2 px-3.5 py-2 bg-white/5 hover:bg-white/10 border border-white/10 hover:border-brand rounded-xl text-xs text-slate-300 hover:text-white transition-all duration-200 shadow-sm cursor-pointer whitespace-nowrap active:scale-95 group"
            >
              <IconComp size={13} style={{ color: "var(--color-brand)" }} className="shrink-0 transition-transform group-hover:scale-110" />
              <span>{label}</span>
            </button>
          );
        })}

        <button
          onClick={pickRandomSuggestions}
          className="p-2 rounded-xl bg-white/5 hover:bg-white/10 text-slate-400 hover:text-white transition-colors cursor-pointer border border-white/5"
          title={t('shuffleSuggestions')}
        >
          <FiRefreshCw size={13} />
        </button>
      </div>

      {/* Quick Slash Commands Guidance */}
      <div className="flex flex-wrap items-center justify-center gap-2 max-w-lg text-[11px] text-slate-400 pt-3 border-t border-white/5">
        <span className="text-slate-500 text-[10px]">
          {t('quickSlashCommands')}
        </span>
        <button
          onClick={() => onSelectSuggestion('/help')}
          className="px-2.5 py-1 rounded-lg bg-black/40 hover:bg-white/10 border border-white/10 hover:border-brand text-slate-200 hover:text-white font-mono font-medium transition-colors cursor-pointer"
          title={t('showCommandHelp')}
        >
          /help
        </button>
        <button
          onClick={() => onSelectSuggestion('/calibrate')}
          className="px-2.5 py-1 rounded-lg bg-black/40 hover:bg-white/10 border border-white/10 hover:border-brand text-slate-200 hover:text-white font-mono font-medium transition-colors cursor-pointer"
          title={t('calibrateScreenTooltip')}
        >
          /calibrate
        </button>
        <button
          onClick={() => onSelectSuggestion('/mouse-disable')}
          className="px-2.5 py-1 rounded-lg bg-black/40 hover:bg-white/10 border border-white/10 hover:border-brand text-slate-200 hover:text-white font-mono font-medium transition-colors cursor-pointer"
        >
          /mouse-disable
        </button>
        <button
          onClick={() => onSelectSuggestion('/vision-disable')}
          className="px-2.5 py-1 rounded-lg bg-black/40 hover:bg-white/10 border border-white/10 hover:border-brand text-slate-200 hover:text-white font-mono font-medium transition-colors cursor-pointer"
        >
          /vision-disable
        </button>
      </div>
    </div>
  );
}
