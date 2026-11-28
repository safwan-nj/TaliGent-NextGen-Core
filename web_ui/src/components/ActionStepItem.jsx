import React, { useState } from 'react';
import { 
  FiFileText, 
  FiTerminal, 
  FiEdit2, 
  FiCamera, 
  FiZap, 
  FiChevronDown, 
  FiChevronUp, 
  FiCopy, 
  FiCheck 
} from 'react-icons/fi';

const ActionStepItem = ({ name = '', args = '', status = 'Completed', output = '' }) => {
  const [isExpanded, setIsExpanded] = useState(false);
  const [copied, setCopied] = useState(false);

  // Categorization logic matching original desktop UI with accurate live tense
  const isRunning = status === 'Executing...';
  const getActionConfig = () => {
    const actionName = (name || '').toLowerCase();
    
    if (actionName.includes('read_file') || actionName.includes('view_file') || actionName.includes('open_file')) {
      const fpath = typeof args === 'object' ? (args.AbsolutePath || args.TargetFile || args.path || args.file) : String(args);
      const fname = fpath ? fpath.split(/[\\/]/).pop() : 'file';
      const lines = typeof args === 'object' && args.StartLine && args.EndLine ? `#L${args.StartLine}-${args.EndLine}` : '';
      return {
        badge: 'FILE',
        badgeColor: '#38BDF8',
        verb: isRunning ? 'Reading...' : 'Read',
        icon: FiFileText,
        subject: fname,
        lines
      };
    }

    if (actionName.includes('list_dir') || actionName.includes('search_files')) {
      const target = typeof args === 'object' ? (args.path || args.folder || args.query || args.pattern || '') : String(args);
      return {
        badge: 'SCAN',
        badgeColor: '#38BDF8',
        verb: isRunning ? 'Scanning...' : 'Scanned',
        icon: FiFileText,
        subject: target ? (target.length > 40 ? `${target.slice(0, 40)}...` : target) : 'Workspace',
        lines: ''
      };
    }
    
    if (actionName.includes('run_command') || actionName.includes('bash') || actionName.includes('cmd')) {
      const cmd = typeof args === 'object' ? (args.CommandLine || args.command || args.cmd) : String(args);
      return {
        badge: 'RUN',
        badgeColor: '#C084FC',
        verb: isRunning ? 'Running...' : 'Executed',
        icon: FiTerminal,
        subject: cmd ? (cmd.length > 40 ? `${cmd.slice(0, 40)}...` : cmd) : 'Command',
        lines: ''
      };
    }
    
    if (actionName.includes('write_file') || actionName.includes('write_to_file') || actionName.includes('replace_file_content') || actionName.includes('edit_file') || actionName.includes('patch_file')) {
      const fpath = typeof args === 'object' ? (args.TargetFile || args.AbsolutePath || args.path || args.file) : String(args);
      const fname = fpath ? fpath.split(/[\\/]/).pop() : 'file';
      return {
        badge: 'EDIT',
        badgeColor: '#FBBF24',
        verb: isRunning ? 'Editing...' : 'Modified',
        icon: FiEdit2,
        subject: fname,
        lines: ''
      };
    }
    
    if (actionName.includes('take_screenshot') || actionName.includes('vision') || actionName.includes('screen')) {
      return {
        badge: 'VIEW',
        badgeColor: '#34D399',
        verb: isRunning ? 'Capturing...' : 'Captured',
        icon: FiCamera,
        subject: 'Screen',
        lines: ''
      };
    }
    
    // Default Generic Tool
    return {
      badge: 'ACT',
      badgeColor: '#94A3B8',
      verb: isRunning ? 'Running...' : 'Action',
      icon: FiZap,
      subject: name || 'Tool Call',
      lines: ''
    };
  };

  const handleCopy = async (e) => {
    e.stopPropagation();
    const contentToCopy = output || (typeof args === 'string' ? args : JSON.stringify(args, null, 2));
    try {
      await navigator.clipboard.writeText(contentToCopy);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // Fallback
    }
  };

  const config = getActionConfig();
  const IconComponent = config.icon;

  return (
    <div className="my-1.5 transition-all">
      {/* Header Bar */}
      <div 
        onClick={() => setIsExpanded(!isExpanded)}
        className="glass-card px-3 py-2 flex items-center justify-between gap-2.5 cursor-pointer hover:border-[var(--color-brand)]/40 transition-all select-none"
      >
        <div className="flex items-center gap-2 min-w-0">
          {/* Badge */}
          <span 
            className="px-1.5 py-0.5 rounded text-[10px] font-bold tracking-wider font-mono shrink-0"
            style={{ 
              backgroundColor: `${config.badgeColor}20`, 
              color: config.badgeColor,
              border: `1px solid ${config.badgeColor}40`
            }}
          >
            {config.badge}
          </span>

          {/* Verb & Subject */}
          <span className="text-xs text-textSoft font-medium shrink-0">
            {config.verb}
          </span>
          <span className="text-xs font-semibold text-textMain truncate">
            {config.subject}
          </span>

          {/* Lines Badge */}
          {config.lines && (
            <span className="text-[10px] font-mono text-textFaint bg-black/10 dark:bg-white/10 px-1 rounded shrink-0">
              {config.lines}
            </span>
          )}
        </div>

        {/* Status & Chevron */}
        <div className="flex items-center gap-2 shrink-0">
          <span className={`text-[10px] font-bold uppercase tracking-wider ${
            status === 'Executing...' 
              ? 'text-amber-500 animate-pulse' 
              : status === 'Failed' 
              ? 'text-rose-500' 
              : status === 'Stopped'
              ? 'text-slate-400'
              : 'text-emerald-500'
          }`}>
            {status}
          </span>
          {isExpanded ? (
            <FiChevronUp size={14} className="text-textSoft" />
          ) : (
            <FiChevronDown size={14} className="text-textSoft" />
          )}
        </div>
      </div>

      {/* Expanded Terminal Card */}
      {isExpanded && (
        <div className="mt-1 p-3 rounded-xl bg-black/60 dark:bg-black/80 border border-white/10 shadow-inner font-mono text-xs">
          <div className="flex items-center justify-between pb-2 mb-2 border-b border-white/10">
            <span className="text-[10px] font-bold text-textFaint uppercase tracking-wider">
              Tool Output & Arguments
            </span>
            <button 
              onClick={handleCopy}
              className="flex items-center gap-1 px-2 py-0.5 rounded glass-input hover:text-white transition-all text-[10px] cursor-pointer"
              title="Copy to clipboard"
            >
              {copied ? <FiCheck size={12} className="text-emerald-400" /> : <FiCopy size={12} />}
              <span>{copied ? 'Copied' : 'Copy'}</span>
            </button>
          </div>

          <pre className="text-gray-300 whitespace-pre-wrap break-all max-h-56 overflow-y-auto leading-relaxed text-[11px] select-text cursor-text" style={{ userSelect: 'text', WebkitUserSelect: 'text' }}>
            {output || (typeof args === 'string' ? args : JSON.stringify(args, null, 2))}
          </pre>
        </div>
      )}
    </div>
  );
};

export default ActionStepItem;

