import React, { useState, useRef, useEffect } from 'react';
import { FiCopy, FiRefreshCw, FiRotateCw, FiCornerUpLeft, FiThumbsUp, FiThumbsDown, FiCpu, FiX, FiChevronDown, FiChevronUp, FiMessageSquare } from 'react-icons/fi';

// Import Safigrid components
import { Button, Badge, Toggle } from '../safigrid/components';
import { useI18n } from '../hooks/useI18n.js';

const ChatArea = ({
  messages = [],
  thoughts = [],
  activeThought = '',
  agentStatus = 'idle',
  activeAssistant = {},
  onSelectSuggestion,
  onRetryMessage,
  onReplyMessage
}) => {
  const { t } = useI18n();
  const [likedMessages, setLikedMessages] = useState(new Set());
  const [dislikedMessages, setDislikedMessages] = useState(new Set());
  const [copiedId, setCopiedId] = useState(null);
  const [expandedThoughts, setExpandedThoughts] = useState(true);
  const messagesEndRef = useRef(null);

  // Auto-scroll to bottom on new message
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  // Handle copy with temporary state
  const handleCopy = async (content, messageId) => {
    try {
      await navigator.clipboard.writeText(content);
      setCopiedId(messageId);
      setTimeout(() => setCopiedId(null), 2000);
    } catch (err) {
      console.error('Failed to copy:', err);
    }
  };

  // Toggle like/dislike
  const toggleLike = (messageId, isLike) => {
    if (isLike) {
      setLikedMessages(prev => {
        const newSet = new Set(prev);
        if (newSet.has(messageId)) newSet.delete(messageId);
        else newSet.add(messageId);
        return newSet;
      });
      // Remove from disliked if liked
      setDislikedMessages(prev => {
        const newSet = new Set(prev);
        newSet.delete(messageId);
        return newSet;
      });
    } else {
      setDislikedMessages(prev => {
        const newSet = new Set(prev);
        if (newSet.has(messageId)) newSet.delete(messageId);
        else newSet.add(messageId);
        return newSet;
      });
      // Remove from liked if disliked
      setLikedMessages(prev => {
        const newSet = new Set(prev);
        newSet.delete(messageId);
        return newSet;
      });
    }
  };

  // Format timestamp
  const formatTime = (timestamp) => {
    if (!timestamp) return '';
    try {
      const date = new Date(timestamp);
      return date.toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit' });
    } catch {
      return String(timestamp);
    }
  };

  // Safe content renderer for messages
  const renderMessageContent = (content) => {
    if (!content) return '';
    
    if (typeof content === 'object') {
      // Handle object content safely
      const textContent = content?.text || content?.content || JSON.stringify(content);
      return <span className="whitespace-pre-wrap">{textContent}</span>;
    }
    
    // String content - check for code blocks
    const strContent = String(content);
    const parts = strContent.split(/(```[\s\S]*?```)/g);
    
    return (
      <div>
        {parts.map((part, index) => {
          if (part.startsWith('```') && part.endsWith('```')) {
            // Code block
            const codeContent = part.slice(3, -3).trim();
            const langMatch = part.match(/^```\w*/);
            const language = langMatch ? langMatch[0].slice(3) : 'text';
            
            return (
              <div key={index} className="my-3 rounded-xl overflow-hidden bg-slate-950 border border-white/10">
                <div className="flex items-center justify-between px-4 py-2 bg-slate-900/80 text-xs text-gray-400 font-mono">
                  <span>{language.toUpperCase()}</span>
                  <button 
                    onClick={() => handleCopy(codeContent, `code-${index}`)}
                    className="flex items-center gap-1 hover:text-white transition-colors"
                  >
                    {copiedId === `code-${index}` ? t('copied') : (
                      <>
                        <FiCopy size={12} />
                        {t('copy')}
                      </>
                    )}
                  </button>
                </div>
                <pre className="p-4 overflow-x-auto text-sm font-mono text-gray-300">
                  {codeContent}
                </pre>
              </div>
            );
          }
          return <span key={index} className="whitespace-pre-wrap">{part}</span>;
        })}
      </div>
    );
  };

  // Message action toolbar component
  const MessageActions = ({ messageId, content, role }) => {
    const isAssistant = role === 'assistant';
    
    return (
      <div className="flex items-center gap-1 mt-1.5 opacity-0 group-hover:opacity-100 focus-within:opacity-100 transition-opacity duration-150">
        {/* Copy Button */}
        <button
          onClick={() => handleCopy(content, messageId)}
          className={`p-1.5 rounded-xl transition-all ${copiedId === messageId ? 'bg-green-500/20 text-green-400' : 'hover:bg-white/10 text-gray-400 hover:text-white'}`}
          title={t('copy')}
        >
          {copiedId === messageId ? <FiCheck size={15} /> : <FiCopy size={15} />}
        </button>

        {/* Retry/Resend Button */}
        {isAssistant && onRetryMessage && (
          <button
            onClick={() => onRetryMessage(messageId)}
            className="p-1.5 rounded-xl hover:bg-white/10 text-gray-400 hover:text-yellow-400 transition-all"
            title={t('regenerate')}
          >
            <FiRefreshCw size={15} />
          </button>
        )}
        
        {!isAssistant && (
          <button
            onClick={() => onRetryMessage?.(messageId)}
            className="p-1.5 rounded-xl hover:bg-white/10 text-gray-400 hover:text-blue-400 transition-all"
            title={t('resend')}
          >
            <FiRotateCw size={15} />
          </button>
        )}

        {/* Reply Button */}
        {onReplyMessage && (
          <button
            onClick={() => onReplyMessage(messageId)}
            className="p-1.5 rounded-xl hover:bg-white/10 text-gray-400 hover:text-purple-400 transition-all"
            title={t('reply')}
          >
            <FiCornerUpLeft size={15} />
          </button>
        )}

        {/* Like Button */}
        <button
          onClick={() => toggleLike(messageId, true)}
          className={`p-1.5 rounded-xl transition-all ${likedMessages.has(messageId) ? 'bg-green-500/20 text-green-400' : 'hover:bg-white/10 text-gray-400 hover:text-green-400'}`}
          title={t('like')}
        >
          <FiThumbsUp size={15} />
        </button>

        {/* Dislike Button */}
        <button
          onClick={() => toggleLike(messageId, false)}
          className={`p-1.5 rounded-xl transition-all ${dislikedMessages.has(messageId) ? 'bg-red-500/20 text-red-400' : 'hover:bg-white/10 text-gray-400 hover:text-red-400'}`}
          title={t('dislike')}
        >
          <FiThumbsDown size={15} />
        </button>
      </div>
    );
  };

  // Import FiCheck for copy confirmation
  const FiCheck = ({ size }) => (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <polyline points="20 6 9 17 4 12" />
    </svg>
  );

  return (
    <div className="flex-1 flex flex-col min-h-0 bg-gradient-to-b from-slate-50 to-white dark:from-slate-950 dark:to-slate-900">
      {/* Chat Messages Container */}
      <div className="flex-1 overflow-y-auto px-4 py-6 space-y-6 scroll-smooth">
        
        {/* Welcome Message if no messages */}
        {messages.length === 0 && (
          <div className="flex flex-col items-center justify-center min-h-[300px] text-center px-4">
            <FiMessageSquare size={48} className="text-brand opacity-50 mb-4" />
            <h3 className="text-lg font-semibold text-textMain mb-2">{t('welcomeChatTitle')}</h3>
            <p className="text-sm text-gray-500 dark:text-gray-400 max-w-md">
              {t('welcomeChatSubtitle')}
            </p>
          </div>
        )}

        {/* Messages List */}
        {messages.map((msg, index) => {
          const isAssistant = msg.role === 'assistant';
          
          // Safe content extraction
          let displayContent;
          if (typeof msg.content === 'object') {
            displayContent = msg.content?.text || msg.content?.content || JSON.stringify(msg.content);
          } else {
            displayContent = String(msg.content || '');
          }

          return (
            <div 
              key={msg.id} 
              className={`flex ${isAssistant ? 'justify-start' : 'justify-end'} group`}
            >
              {/* Assistant Avatar for assistant messages */}
              {isAssistant && activeAssistant?.avatar_file && (
                <div className="mr-3 mt-1 flex-shrink-0">
                  <img 
                    src={`/characters/${activeAssistant.avatar_file || 'char_11_origammy.png'}`} 
                    alt={activeAssistant.name || t('assistantFallbackName')}
                    className="w-10 h-10 rounded-full object-cover border-2 border-white/20 shadow-lg"
                  />
                </div>
              )}

              {/* Message Bubble */}
              <div className={`max-w-[85%] md:max-w-[75%] relative ${isAssistant ? 'mr-16' : 'ml-4'}`}>
                
                {/* Assistant Name Header */}
                {isAssistant && (
                  <div className="flex items-center gap-2 mb-2">
                    <Badge variant="brand" size="sm">{activeAssistant.name || t('assistantFallbackName')}</Badge>
                    {agentStatus === 'thinking' && index === messages.length - 1 && (
                      <span className="text-xs text-gray-500 flex items-center gap-1">
                        <FiCpu size={12} />
                        {t('thinkingNow')}
                      </span>
                    )}
                  </div>
                )}

                {/* Bubble Content */}
                <div 
                  className={`relative p-4 shadow-lg ${
                    isAssistant 
                      ? 'rounded-[24px] rounded-tl-md bg-surface/90 dark:bg-slate-900/90 backdrop-blur-2xl border border-borderLight dark:border-white/10 text-textMain shadow-glass'
                      : 'rounded-[24px] rounded-tr-md p-4 bg-brand text-white shadow-lg shadow-brand/20'
                  }`}
                >
                  {/* Message Content */}
                  <div className="text-base leading-relaxed">
                    {renderMessageContent(displayContent)}
                  </div>

                  {/* Timestamp */}
                  {msg.timestamp && (
                    <span className={`text-xs mt-2 block ${isAssistant ? 'text-gray-400' : 'text-white/60 text-right'}`}>
                      {formatTime(msg.timestamp)}
                    </span>
                  )}
                </div>

                {/* Action Toolbar placed cleanly below the bubble so it never overlaps content */}
                <MessageActions 
                  messageId={msg.id} 
                  content={displayContent} 
                  role={msg.role} 
                />
              </div>
            </div>
          );
        })}

        {/* Scroll anchor */}
        <div ref={messagesEndRef} />
      </div>

      {/* Thoughts/Reasoning Panel */}
      {thoughts && thoughts.length > 0 && (
        <div className="border-t border-borderLight dark:border-white/10 bg-slate-50/50 dark:bg-slate-900/50 backdrop-blur-sm">
          {/* Thoughts Header - Collapsible */}
          <button 
            onClick={() => setExpandedThoughts(!expandedThoughts)}
            className="w-full flex items-center justify-between px-4 py-3 hover:bg-white/50 dark:hover:bg-slate-800/50 transition-colors"
          >
            <div className="flex items-center gap-2">
              <FiCpu size={18} className="text-brand" />
              <span className="text-sm font-medium text-textMain">{t('thinkingAndLogic')}</span>
              {agentStatus === 'thinking' && (
                <Badge variant="outline" size="xs">{t('processingBadge')}</Badge>
              )}
            </div>
            {expandedThoughts ? <FiChevronUp size={16} /> : <FiChevronDown size={16} />}
          </button>

          {/* Thoughts Content */}
          {expandedThoughts && (
            <div className="px-4 pb-4 pt-2 space-y-2 max-h-[300px] overflow-y-auto">
              {thoughts.map((t, idx) => {
                // Safe content extraction for thoughts
                const text = typeof t === 'object' ? (t.content || JSON.stringify(t)) : t;
                
                return (
                  <div 
                    key={idx} 
                    className="flex items-start gap-2 p-3 rounded-xl bg-white/50 dark:bg-slate-800/50 border border-borderLight/50"
                  >
                    <FiCpu size={14} className="text-brand mt-0.5 flex-shrink-0" />
                    <div className="flex-1 min-w-0">
                      <p className="text-xs text-textMain/80 font-mono break-words">{text}</p>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}
    </div>
  );
};

export default ChatArea;