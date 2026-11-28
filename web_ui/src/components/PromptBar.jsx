import React, { useState, useRef, useEffect } from 'react';
import { FiSend, FiPaperclip, FiX, FiEye, FiMousePointer, FiCpu, FiTarget, FiSquare } from 'react-icons/fi';
import { Button } from '../safigrid/components';

const PromptBar = ({ onSend, onSteer, isConnected, agentStatus, capabilities, onToggleCapability, queuedGoals }) => {
  const [inputText, setInputText] = useState('');
  const [attachedFiles, setAttachedFiles] = useState([]);
  const textareaRef = useRef(null);
  const fileInputRef = useRef(null);

  // Auto-resize textarea
  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
      const scrollHeight = textareaRef.current.scrollHeight;
      textareaRef.current.style.height = Math.min(scrollHeight, 200) + 'px';
    }
  }, [inputText]);

  // Handle file selection
  const handleFileSelect = (e) => {
    const files = Array.from(e.target.files);
    if (files.length > 0) {
      setAttachedFiles(prev => [...prev, ...files]);
    }
    e.target.value = '';
  };

  // Remove attached file
  const removeFile = (index) => {
    setAttachedFiles(prev => prev.filter((_, i) => i !== index));
  };

  // Trigger file input click
  const triggerFileInput = () => {
    fileInputRef.current?.click();
  };

  // Handle textarea keydown
  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  // Submit handler
  const handleSubmit = () => {
    const trimmedText = inputText.trim();
    if (!trimmedText && attachedFiles.length === 0) return;
    
    onSend(trimmedText, attachedFiles);
    setInputText('');
    setAttachedFiles([]);
  };

  // Capability config with colors and icons
  const capabilitiesConfig = {
    vision: { icon: FiEye, text: 'Vision', activeColor: 'text-emerald-400', bgColor: 'bg-emerald-500/10', borderColor: 'border-emerald-500/30' },
    mouse: { icon: FiMousePointer, text: 'Mouse', activeColor: 'text-blue-400', bgColor: 'bg-blue-500/10', borderColor: 'border-blue-500/30' },
    reasoning: { icon: FiCpu, text: 'Reasoning', activeColor: 'text-purple-400', bgColor: 'bg-purple-500/10', borderColor: 'border-purple-500/30' }
  };

  return (
    <div className="w-full max-w-4xl mx-auto px-4 py-6">
      {/* Capabilities Pills Bar */}
      <div className="flex flex-wrap gap-2 mb-3">
        {Object.entries(capabilitiesConfig).map(([key, config]) => {
          const isActive = capabilities[key];
          const Icon = config.icon;
          return (
            <button
              key={key}
              onClick={() => onToggleCapability(key)}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-xl border transition-all duration-200 text-sm font-medium ${
                isActive 
                  ? `${config.activeColor} ${config.bgColor} ${config.borderColor}`
                  : 'text-textSoft bg-surface/40 dark:bg-slate-800/40 border-borderLight hover:border-white/20'
              }`}
            >
              <Icon className="w-3.5 h-3.5" />
              {config.text}
            </button>
          );
        })}
      </div>

      {/* Attached Files Preview */}
      {attachedFiles.length > 0 && (
        <div className="flex flex-wrap gap-2 mb-3">
          {attachedFiles.map((file, index) => (
            <div key={index} className="relative group inline-flex items-center bg-surface/60 dark:bg-slate-800/60 border border-borderLight rounded-xl px-2 py-1.5">
              {file.type.startsWith('image/') ? (
                <img 
                  src={URL.createObjectURL(file)} 
                  alt="preview" 
                  className="w-10 h-10 object-cover rounded-lg mr-2"
                />
              ) : (
                <div className="w-8 h-8 flex items-center justify-center bg-surfaceSoft dark:bg-white/5 rounded-lg mr-2">
                  <FiPaperclip className="w-4 h-4 text-textSoft" />
                </div>
              )}
              <span className="text-sm text-text truncate max-w-[100px]">{file.name}</span>
              <button 
                onClick={() => removeFile(index)}
                className="ml-2 p-0.5 rounded-lg hover:bg-danger/20 hover:text-danger transition-colors"
              >
                <FiX className="w-3.5 h-3.5 text-textSoft hover:text-danger" />
              </button>
            </div>
          ))}
        </div>
      )}

      {/* Input Container */}
      <div className={`relative flex items-end gap-2 rounded-2xl border ${agentStatus === 'thinking' || agentStatus === 'executing' ? 'border-brand/50 bg-brand/5' : 'border-borderLight dark:border-white/10'} bg-surface/50 dark:bg-slate-900/50 p-2 transition-all duration-300`}>
        {/* File Attachment Button */}
        <button 
          onClick={triggerFileInput}
          className="flex-shrink-0 rounded-xl p-2.5 text-textSoft hover:text-brand hover:bg-surfaceSoft transition-colors"
        >
          <FiPaperclip className="w-5 h-5" />
        </button>

        {/* Hidden File Input */}
        <input 
          type="file" 
          ref={fileInputRef} 
          onChange={handleFileSelect} 
          multiple 
          accept="image/*,.txt,.py,.js,.jsx,.json,.md,.pdf" 
          className="hidden" 
        />

        {/* Textarea */}
        <textarea
          ref={textareaRef}
          value={inputText}
          onChange={(e) => setInputText(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Type your prompt..."
          rows={1}
          className="flex-1 bg-transparent border-none outline-none resize-none text-text font-normal placeholder:text-placeholder min-h-[44px] py-2 px-1 max-h-[80px]"
        />

        {/* Action Buttons */}
        {(agentStatus === 'thinking' || agentStatus === 'executing') ? (
          <div className="flex items-center gap-2 flex-shrink-0">
            <Button 
              variant="brand" 
              onClick={() => onSteer(inputText)}
              className="rounded-xl min-w-[140px]"
            >
              <FiTarget className="w-4 h-4 mr-1.5" />
              Steer Now
            </Button>
            <Button 
              variant="danger" 
              onClick={() => onSteer('STOP')}
              className="rounded-xl min-w-[80px]"
            >
              <FiSquare className="w-4 h-4 mr-1.5" />
              Stop
            </Button>
          </div>
        ) : (
          <Button 
            variant="primary" 
            onClick={handleSubmit}
            disabled={!inputText.trim() && attachedFiles.length === 0}
            className="rounded-xl min-w-[80px]"
          >
            <FiSend className="w-4 h-4 mr-1.5" />
            Send
          </Button>
        )}
      </div>

      {/* Status Indicator */}
      {queuedGoals && queuedGoals.length > 0 && (
        <div className="mt-2 text-xs text-textSoft flex items-center gap-1">
          <span className="w-1.5 h-1.5 rounded-full bg-brand animate-pulse" />
          {queuedGoals.length} goal(s) in queue
        </div>
      )}
    </div>
  );
};

export default PromptBar;