import React, { useState, useEffect, useRef } from 'react';
import { 
  FiCopy, FiRefreshCw, FiSend, FiCornerUpLeft, 
  FiThumbsUp, FiThumbsDown, FiCpu, FiChevronDown, FiCheck, FiEdit2, FiX, FiAlertTriangle,
  FiClock, FiZap, FiTrash2
} from 'react-icons/fi';
import { useI18n } from '../../hooks/useI18n.js';
import ActionStepItem from '../ActionStepItem.jsx';
import CodeBlock from '../CodeBlock.jsx';

export default function MessageFeed({ 
  messages, 
  isThinking, 
  isExecuting = false,
  watcherStatus = null,
  onStopExecution,
  thoughts, 
  onRetryMessage, 
  onReplyMessage,
  onEditMessage,
  onSendMessage,
  onSendScheduledImmediately,
  onEditScheduledGoal,
  onCancelScheduledGoal
}) {
  const { t, isRtl } = useI18n();
  const [copiedId, setCopiedId] = useState(null);
  const [editingId, setEditingId] = useState(null);
  const [editText, setEditText] = useState('');
  const [isReasoningOpen, setIsReasoningOpen] = useState(true);
  const [expandedThoughtKeys, setExpandedThoughtKeys] = useState({});
  const [expandedPromptKeys, setExpandedPromptKeys] = useState({});
  const [copiedPromptKey, setCopiedPromptKey] = useState(null);
  const [customChoiceOpenKey, setCustomChoiceOpenKey] = useState(null);
  const [customChoiceText, setCustomChoiceText] = useState('');
  const [answeredChoices, setAnsweredChoices] = useState({});
  const feedEndRef = useRef(null);
  const liveThoughtScrollRef = useRef(null);
  const isUserScrolledUpRef = useRef(false);

  const toPlayableMediaUrl = (src) => {
    const raw = String(src || '').trim();
    if (/^file:\/\//i.test(raw) || /^[A-Za-z]:[\\/]/.test(raw)) {
      return `http://127.0.0.1:8765/local-media?path=${encodeURIComponent(raw)}`;
    }
    return raw;
  };

  const getCanonicalMediaKey = (rawSrc, fallbackLabel = '') => {
    let val = String(rawSrc || '').trim();
    try { val = decodeURIComponent(val); } catch {}
    if (!val && fallbackLabel) val = String(fallbackLabel).trim();
    const fnMatch = val.match(/[?&]filename=([^&#]+)/i);
    if (fnMatch) {
      return fnMatch[1].replace(/^.*[\\/]/, '').toLowerCase();
    }
    const localMatch = val.match(/[?&]path=([^&#]+)/i);
    if (localMatch) {
      let decoded = localMatch[1];
      try { decoded = decodeURIComponent(decoded); } catch {}
      val = decoded;
    }
    val = val.split(/[?#]/)[0];
    const base = val.replace(/^.*[\\/]/, '').replace(/^video:\s*/i, '').trim().toLowerCase();
    if (base && /\.(?:mp4|webm|mov|m4v|mkv|png|jpe?g|webp|gif|bmp|avif)$/i.test(base)) {
      return base;
    }
    const lblBase = String(fallbackLabel || '').replace(/^video:\s*/i, '').replace(/^.*[\\/]/, '').trim().toLowerCase();
    if (lblBase && /\.(?:mp4|webm|mov|m4v|mkv|png|jpe?g|webp|gif|bmp|avif)$/i.test(lblBase)) {
      return lblBase;
    }
    return val.toLowerCase();
  };

  const isOtherChoice = (s) => /^(?:غير\s*ذلك|أخرى|خيار\s*(?:آخر|مخصص)|تخصيص|other\b|custom\b)/i.test(String(s || '').trim());

  const extractInteractiveChoices = (text) => {
    if (!text || typeof text !== 'string') return [];
    // Path A: Explicit [CHOICES]...[/CHOICES] tag has highest priority
    const blockMatch = text.match(/\[\s*CHOICES\s*\]([\s\S]*?)(?:\[\s*\/\s*CHOICES\s*\]|$)/i);
    if (blockMatch) {
      return blockMatch[1]
        .split('\n')
        .map(l => l.replace(/^\s*(?:[-*•+]|\d+[.)\]])\s*/, '').replace(/\*\*/g, '').trim())
        .filter(l => l.length >= 2 && l.length <= 500 && !/^!\[/.test(l) && !isOtherChoice(l))
        .slice(0, 8);
    }

    // Path B: Strict fallback only for genuine option-selection lists (never status checklists or yes/no confirmations)
    const textNoCode = text.replace(/```[\s\S]*?```/g, '');
    const choiceCueRe = /(?:اختر|اختار|تختار|اختيارك|أيهما|أيّ?\s+(?:خيار|سيناريو|أسلوب|نمط|مقاس|حجم|مدة|شخصية|واحد|منها|منهم)|حدد\s+(?:الخيار|الأسلوب|المقاس|المدة|السيناريو)|إليك\s+(?:الخيارات|المقترحات|البدائل|السيناريوهات)|الخيارات\s+المتاحة|ما\s+(?:تفضل|اختيارك)|بأيّ?\s+(?:خيار|شخصية|أسلوب|سيناريو))|\b(?:choose|select|pick\s+(?:one|an?\s+option)|which\s+(?:one|option|style|scenario|format|size|aspect)|what\s+do\s+you\s+prefer|available\s+options|options\s*:|alternatives\s*:)/i;
    if (!choiceCueRe.test(textNoCode)) return [];

    const isStatusOrNonChoiceLine = (clean) => (
      /^(?:\[\s*[✅✓✔xX×\-]?\s*\]|[✅✔️☑️❌⚠️🛑📁📄🎯📌💡🔹▪️🚀])/.test(clean) ||
      /^(?:تم\s|لقد\s|اكتمل|تمت\s|يجري\s|جاري\s|الحالة\s*:|النتيجة\s*:|المسار\s*:|الهدف\s*:|الوضع\s|التحقق\s|Done\b|Completed\b|Status\b|Result\b|Verified\b|Found\b|Path\b)/i.test(clean) ||
      /[:：]\s*$/.test(clean) ||
      /^(?:https?:\/\/|file:\/\/|[A-Za-z]:[\\/]|\/)/.test(clean) ||
      /\]\(/.test(clean)
    );
    const isStatusHeading = (line) =>
      /^(?:#+\s*)?(?:\*\*)?(?:الوضع\s+الحالي|التحقق\s+من|النتيجة|النتائج|ملخص|ما\s+تم|المفقودات|التفاصيل|الخطوات\s+المنفذة|الحالة|Status|Summary|Results?|Verified|Current\s+State|Completed)/i.test(
        String(line || '').replace(/\*\*/g, '').trim()
      );

    const lines = textNoCode.split('\n');
    const blocks = [];
    let currentBlock = null;
    const nonEmptyBefore = [];

    for (let idx = 0; idx < lines.length; idx++) {
      const raw = lines[idx];
      const trimmed = raw.trim();
      const m = raw.match(/^\s*(?:[-*•+]|\d+[.)\]]|[أابجدهـ][.)-])\s+(.+)$/);
      if (m) {
        if (!currentBlock) {
          currentBlock = { items: [], introLines: nonEmptyBefore.slice(-2), endIdx: idx };
        }
        const clean = m[1].replace(/\*\*/g, '').replace(/`/g, '').trim();
        const isOther = isOtherChoice(clean);
        const statusRejected = !clean || clean.length < 2 || clean.length > 500 || isStatusOrNonChoiceLine(clean);
        currentBlock.items.push({ clean, isOther, statusRejected });
        currentBlock.endIdx = idx;
      } else if (trimmed) {
        if (currentBlock) {
          blocks.push(currentBlock);
          currentBlock = null;
        }
        nonEmptyBefore.push(trimmed);
      }
    }
    if (currentBlock) blocks.push(currentBlock);

    for (let bi = blocks.length - 1; bi >= 0; bi--) {
      const b = blocks[bi];
      const prevNonEmpty = b.introLines[b.introLines.length - 1] || '';
      if (isStatusHeading(prevNonEmpty)) continue;
      if (b.items.some(it => it.statusRejected)) continue;
      const opts = b.items.filter(it => !it.isOther).map(it => it.clean);
      if (opts.length < 2 || opts.length > 8) continue;
      const afterLines = lines.slice(b.endIdx + 1).map(s => s.trim()).filter(Boolean).slice(0, 3);
      const hasCueNearBlock = choiceCueRe.test([...b.introLines, ...afterLines].join('\n'));
      if (hasCueNearBlock) return opts;
    }
    return [];
  };
  const isThoughtScrolledUpRef = useRef(false);
  const prevMsgCountRef = useRef(0);

  // Track user manual scroll position on the actual scrollable ancestor (overflowY auto/scroll)
  useEffect(() => {
    const endEl = feedEndRef.current;
    let scrollContainer = null;
    let el = endEl?.parentElement;
    while (el) {
      const ov = window.getComputedStyle(el).overflowY;
      if (ov === 'auto' || ov === 'scroll') {
        scrollContainer = el;
        break;
      }
      el = el.parentElement;
    }
    if (!scrollContainer) return;

    const handleScroll = () => {
      const distanceFromBottom =
        scrollContainer.scrollHeight - scrollContainer.scrollTop - scrollContainer.clientHeight;
      isUserScrolledUpRef.current = distanceFromBottom > 24;
    };

    scrollContainer.addEventListener('scroll', handleScroll, { passive: true });
    return () => scrollContainer.removeEventListener('scroll', handleScroll);
  }, []);

  // Track user manual scroll inside the live thought box
  useEffect(() => {
    const box = liveThoughtScrollRef.current;
    if (!box) return;
    const handleThoughtScroll = () => {
      const dist = box.scrollHeight - box.scrollTop - box.clientHeight;
      isThoughtScrolledUpRef.current = dist > 20;
    };
    box.addEventListener('scroll', handleThoughtScroll, { passive: true });
    return () => box.removeEventListener('scroll', handleThoughtScroll);
  }, [thoughts]);

  // Only auto-scroll if the user hasn't scrolled up (or just sent a new user message)
  useEffect(() => {
    const curCount = Array.isArray(messages) ? messages.length : 0;
    const lastMsg = curCount > 0 ? messages[curCount - 1] : null;
    if (curCount > prevMsgCountRef.current && lastMsg?.role === 'user') {
      isUserScrolledUpRef.current = false;
      isThoughtScrolledUpRef.current = false;
    }
    prevMsgCountRef.current = curCount;

    if (!isUserScrolledUpRef.current) {
      feedEndRef.current?.scrollIntoView({ behavior: 'auto' });
    }
  }, [messages, thoughts]);

  useEffect(() => {
    if (liveThoughtScrollRef.current && !isThoughtScrolledUpRef.current) {
      liveThoughtScrollRef.current.scrollTop = liveThoughtScrollRef.current.scrollHeight;
    }
  }, [thoughts]);

  const togglePastThought = (key) => {
    setExpandedThoughtKeys(prev => ({ ...prev, [key]: !prev[key] }));
  };

  const handleCopy = (text, id) => {
    navigator.clipboard.writeText(text);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 2000);
  };

  const renderInlineMarkdown = (textStr, keyPrefix = 'in', seenMedia = null) => {
    if (!textStr) return null;
    const tokenRegex = /(`[^`\n]+`|\*\*\*[\s\S]+?\*\*\*|\*\*[\s\S]+?\*\*|__[\s\S]+?__|~~[\s\S]+?~~|\*[^*\n]+\*|!\[[^\]]*\]\([^)]+\)|\[[^\]]+\]\([^)]+\))/g;
    const parts = [];
    let lastIdx = 0;
    let m;
    let tokIdx = 0;

    while ((m = tokenRegex.exec(textStr)) !== null) {
      if (m.index > lastIdx) {
        parts.push(textStr.slice(lastIdx, m.index));
      }
      const token = m[0];
      const k = `${keyPrefix}-${tokIdx++}`;

      if (token.startsWith('`') && token.endsWith('`')) {
        parts.push(
          <code
            key={k}
            dir="auto"
            className="px-1.5 py-0.5 mx-0.5 rounded-md bg-black/50 border border-white/15 font-mono text-[12px] text-sky-300"
          >
            {token.slice(1, -1)}
          </code>
        );
      } else if (token.startsWith('***') && token.endsWith('***')) {
        parts.push(
          <strong key={k} className="font-bold italic text-white">
            {token.slice(3, -3)}
          </strong>
        );
      } else if ((token.startsWith('**') && token.endsWith('**')) || (token.startsWith('__') && token.endsWith('__'))) {
        parts.push(
          <strong key={k} className="font-bold text-white">
            {renderInlineMarkdown(token.slice(2, -2), k, seenMedia)}
          </strong>
        );
      } else if (token.startsWith('~~') && token.endsWith('~~')) {
        parts.push(
          <del key={k} className="line-through text-slate-400">
            {token.slice(2, -2)}
          </del>
        );
      } else if (token.startsWith('*') && token.endsWith('*')) {
        parts.push(
          <em key={k} className="italic text-slate-100">
            {token.slice(1, -1)}
          </em>
        );
      } else if (token.startsWith('![')) {
        const imgMatch = token.match(/^!\[([^\]]*)\]\(([^)]+)\)$/);
        if (imgMatch) {
          const altText = imgMatch[1] || 'Generated media';
          const imgSrc = imgMatch[2];
          const canon = getCanonicalMediaKey(imgSrc, altText);
          if (seenMedia && canon && seenMedia.has(canon)) {
            lastIdx = m.index + token.length;
            continue;
          }
          if (seenMedia && canon) seenMedia.add(canon);
          const playableSrc = toPlayableMediaUrl(imgSrc);
          const isVideo =
            /^video:/i.test(altText) ||
            /\.(mp4|webm|mov|m4v|mkv)(?:[?&#]|$)/i.test(imgSrc) ||
            /\.(mp4|webm|mov|m4v|mkv)(?:\b|$)/i.test(altText);
          if (isVideo) {
            parts.push(
              <span key={k} className="block my-2">
                <video
                  src={playableSrc}
                  controls
                  playsInline
                  preload="metadata"
                  className="max-w-full max-h-[360px] rounded-xl border border-white/15 bg-black/60 shadow-lg block"
                />
              </span>
            );
          } else {
            parts.push(
              <span key={k} className="block my-2">
                <a
                  href={playableSrc}
                  target="_blank"
                  rel="noopener noreferrer"
                  title={altText}
                  className="inline-block rounded-xl overflow-hidden border border-white/15 hover:border-sky-400/60 transition shadow-lg"
                >
                  <img
                    src={playableSrc}
                    alt={altText}
                    className="max-w-full max-h-[340px] object-contain bg-black/40 block"
                  />
                </a>
              </span>
            );
          }
        } else {
          parts.push(token);
        }
      } else if (token.startsWith('[')) {
        const linkMatch = token.match(/^\[([^\]]+)\]\(([^)]+)\)$/);
        if (linkMatch) {
          const href = linkMatch[2];
          const canon = getCanonicalMediaKey(href, linkMatch[1]);
          const alreadyRenderedMedia = Boolean(seenMedia && canon && seenMedia.has(canon));
          const isLocalFile = /^file:\/\//i.test(href) || /^[A-Za-z]:[\\/]/.test(href);
          const isVideoLink = /\.(mp4|webm|mov|m4v|mkv)(?:[?&#]|$)/i.test(href) || /\.(mp4|webm|mov|m4v|mkv)$/i.test(linkMatch[1]);
          const linkEl = (
            <a
              key={isVideoLink ? `${k}-lnk` : k}
              href={href}
              target={isLocalFile ? undefined : '_blank'}
              rel={isLocalFile ? undefined : 'noopener noreferrer'}
              onClick={isLocalFile ? (e) => {
                e.preventDefault();
                if (window.electronAPI?.openPathInExplorer) {
                  window.electronAPI.openPathInExplorer(href);
                }
              } : undefined}
              className="text-sky-400 hover:text-sky-300 underline underline-offset-2 cursor-pointer"
            >
              {linkMatch[1]}
            </a>
          );
          if (isVideoLink && !alreadyRenderedMedia) {
            if (seenMedia && canon) seenMedia.add(canon);
            parts.push(
              <span key={k} className="block my-2 space-y-1">
                <video
                  src={toPlayableMediaUrl(href)}
                  controls
                  playsInline
                  preload="metadata"
                  className="max-w-full max-h-[360px] rounded-xl border border-white/15 bg-black/60 shadow-lg block"
                />
                <span className="block text-xs">{linkEl}</span>
              </span>
            );
          } else {
            parts.push(linkEl);
          }
        } else {
          parts.push(token);
        }
      } else {
        parts.push(token);
      }

      lastIdx = m.index + token.length;
    }

    if (lastIdx < textStr.length) {
      parts.push(textStr.slice(lastIdx));
    }

    return parts.length > 0 ? parts : textStr;
  };

  const renderFormattedTextSegment = (segmentText, segIdx = 0, seenMedia = null) => {
    if (!segmentText) return null;
    const lines = segmentText.split('\n');
    const elements = [];
    let i = 0;

    while (i < lines.length) {
      const line = lines[i];
      const trimmed = line.trim();

      // Skip pure empty lines or orphan bullet markers left when [USED_PROMPT] / duplicate tags are extracted
      if (!trimmed || /^[-*•]$/.test(trimmed)) {
        i++;
        continue;
      }

      // 1. Horizontal Rule (---, ***, ___)
      if (/^(\*{3,}|-{3,}|_{3,})$/.test(trimmed)) {
        elements.push(<hr key={`hr-${segIdx}-${i}`} className="border-white/10 my-2.5" />);
        i++;
        continue;
      }

      // 2. Headings (# to ####)
      const headingMatch = trimmed.match(/^(#{1,4})\s+(.+)$/);
      if (headingMatch) {
        const level = headingMatch[1].length;
        const headingText = headingMatch[2];
        const sizeClass =
          level === 1
            ? 'text-base font-bold text-white mt-2.5 mb-1.5 pb-1 border-b border-white/10'
            : level === 2
              ? 'text-sm font-bold text-white mt-2 mb-1'
              : 'text-[13px] font-bold text-sky-300 mt-1.5 mb-0.5';
        elements.push(
          <div
            key={`h-${segIdx}-${i}`}
            dir="auto"
            style={{ unicodeBidi: 'plaintext', textAlign: 'start' }}
            className={sizeClass}
          >
            {renderInlineMarkdown(headingText, `h-${segIdx}-${i}`, seenMedia)}
          </div>
        );
        i++;
        continue;
      }

      // 3. Blockquotes (> ...)
      if (trimmed.startsWith('>')) {
        const quoteLines = [];
        const startIdx = i;
        while (i < lines.length && lines[i].trim().startsWith('>')) {
          quoteLines.push(lines[i].trim().replace(/^>\s?/, ''));
          i++;
        }
        elements.push(
          <blockquote
            key={`q-${segIdx}-${startIdx}`}
            dir="auto"
            style={{ unicodeBidi: 'plaintext', textAlign: 'start' }}
            className="border-s-2 border-sky-400/60 bg-white/[0.04] ps-3 pe-2 py-1.5 my-1.5 rounded-e-xl text-slate-300 space-y-1"
          >
            {quoteLines.map((ql, qi) => (
              <div key={`ql-${qi}`}>{renderInlineMarkdown(ql, `q-${segIdx}-${startIdx}-${qi}`, seenMedia)}</div>
            ))}
          </blockquote>
        );
        continue;
      }

      // 4. Markdown Tables (| col1 | col2 |)
      if (trimmed.startsWith('|') && trimmed.endsWith('|')) {
        const tableLines = [];
        const startIdx = i;
        while (i < lines.length && lines[i].trim().startsWith('|') && lines[i].trim().endsWith('|')) {
          tableLines.push(lines[i].trim());
          i++;
        }
        const rows = tableLines
          .filter(tl => !/^\|[\s\-:|]+\|$/.test(tl))
          .map(tl => tl.slice(1, -1).split('|').map(c => c.trim()));
        if (rows.length > 0) {
          const headerRow = rows[0];
          const bodyRows = rows.slice(1);
          elements.push(
            <div key={`tbl-${segIdx}-${startIdx}`} className="overflow-x-auto my-2 rounded-xl border border-white/10 bg-black/30">
              <table className="w-full text-xs border-collapse">
                <thead>
                  <tr className="bg-white/5 border-b border-white/10">
                    {headerRow.map((cell, ci) => (
                      <th key={ci} dir="auto" className="px-3 py-2 font-bold text-white text-start">
                        {renderInlineMarkdown(cell, `th-${segIdx}-${startIdx}-${ci}`, seenMedia)}
                      </th>
                    ))}
                  </tr>
                </thead>
                {bodyRows.length > 0 && (
                  <tbody className="divide-y divide-white/5">
                    {bodyRows.map((row, ri) => (
                      <tr key={ri} className="hover:bg-white/[0.02]">
                        {row.map((cell, ci) => (
                          <td key={ci} dir="auto" className="px-3 py-2 text-slate-200 text-start">
                            {renderInlineMarkdown(cell, `td-${segIdx}-${startIdx}-${ri}-${ci}`, seenMedia)}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                )}
              </table>
            </div>
          );
          continue;
        }
      }

      // 5. Ordered or Unordered Lists (1. ..., - ..., * ..., • ...)
      const orderedMatch = trimmed.match(/^(\d+|[٠-٩]+)[\.\)]\s+(.+)$/);
      const bulletMatch = !orderedMatch ? trimmed.match(/^[-*•]\s+(.+)$/) : null;
      if (orderedMatch || bulletMatch) {
        const listItems = [];
        const startIdx = i;
        while (i < lines.length) {
          const lTrim = lines[i].trim();
          const oM = lTrim.match(/^(\d+|[٠-٩]+)[\.\)]\s+(.+)$/);
          const bM = !oM ? lTrim.match(/^[-*•]\s+(.+)$/) : null;
          if (oM) {
            listItems.push({ ordered: true, marker: `${oM[1]}.`, text: oM[2] });
            i++;
          } else if (bM) {
            listItems.push({ ordered: false, marker: '•', text: bM[1] });
            i++;
          } else {
            break;
          }
        }
        elements.push(
          <div key={`lst-${segIdx}-${startIdx}`} className="space-y-2 my-1.5">
            {listItems.map((item, li) => (
              <div
                key={`li-${segIdx}-${startIdx}-${li}`}
                dir="auto"
                style={{
                  fontSize: "var(--chat-font-size, 13px)",
                  unicodeBidi: "plaintext",
                  textAlign: "start"
                }}
                className="flex items-start gap-2 leading-relaxed"
              >
                <span
                  style={{ color: "var(--color-brand-light)" }}
                  className="font-bold select-none shrink-0 mt-0.5 min-w-[18px]"
                >
                  {item.marker}
                </span>
                <div className="flex-1 min-w-0 break-words">
                  {renderInlineMarkdown(item.text, `li-${segIdx}-${startIdx}-${li}`, seenMedia)}
                </div>
              </div>
            ))}
          </div>
        );
        continue;
      }

      // 6. Standard Paragraph Line
      elements.push(
        <div
          key={`p-${segIdx}-${i}`}
          dir="auto"
          style={{
            fontSize: "var(--chat-font-size, 13px)",
            unicodeBidi: "plaintext",
            textAlign: "start",
            userSelect: "text",
            WebkitUserSelect: "text"
          }}
          className="leading-relaxed font-sans break-words select-text cursor-text"
        >
          {renderInlineMarkdown(line, `p-${segIdx}-${i}`, seenMedia)}
        </div>
      );
      i++;
    }

    return (
      <div className="space-y-2 select-text" style={{ userSelect: "text", WebkitUserSelect: "text" }}>
        {elements}
      </div>
    );
  };

  const renderContentWithCodeBlocks = (content, msgKey = 'msg') => {
    if (!content) return null;
    let text = typeof content === 'string' ? content : (content.text || JSON.stringify(content, null, 2));
    // Clean any accidental trailing JSON quote-comma artifact (e.g. `",`)
    text = text.replace(/"\s*,\s*$/, '');
    // Strip leading list bullet before [USED_PROMPT] so it does not leave a floating empty dot
    text = text.replace(/(^|\n)\s*[-*•]\s*(?=\[\s*USED_PROMPT\s*\])/gi, '$1');

    const seenMedia = new Set();
    const seenPrompts = new Set();
    const parts = [];
    const blockRegex = /```([a-zA-Z0-9_-]*)\n([\s\S]*?)```|\[\s*USED_PROMPT\s*\]([\s\S]*?)\[\s*\/\s*USED_PROMPT\s*\]/gi;
    let lastIndex = 0;
    let match;

    while ((match = blockRegex.exec(text)) !== null) {
      if (match.index > lastIndex) {
        parts.push({
          type: 'text',
          content: text.slice(lastIndex, match.index)
        });
      }
      if (match[3] !== undefined) {
        const promptBody = match[3].trim();
        if (promptBody && !seenPrompts.has(promptBody)) {
          seenPrompts.add(promptBody);
          parts.push({
            type: 'used_prompt',
            prompt: promptBody
          });
        }
      } else {
        parts.push({
          type: 'code',
          language: match[1] || 'javascript',
          code: (match[2] || '').trimEnd()
        });
      }
      lastIndex = match.index + match[0].length;
    }

    if (lastIndex < text.length) {
      parts.push({
        type: 'text',
        content: text.slice(lastIndex)
      });
    }

    if (parts.length === 0) {
      return renderFormattedTextSegment(text, 0, seenMedia);
    }

    return (
      <div className="space-y-2.5 select-text" style={{ userSelect: "text", WebkitUserSelect: "text" }}>
        {parts.map((p, idx) => {
          if (p.type === 'code') {
            return <CodeBlock key={`cb-${idx}`} code={p.code} language={p.language} />;
          }
          if (p.type === 'used_prompt') {
            const pKey = `${msgKey}-prompt-${idx}`;
            const isPromptOpen = Boolean(expandedPromptKeys[pKey]);
            return (
              <div
                key={pKey}
                className="rounded-xl border border-white/10 bg-black/35 backdrop-blur-md overflow-hidden"
              >
                <div
                  role="button"
                  tabIndex={0}
                  onClick={() => setExpandedPromptKeys(prev => ({ ...prev, [pKey]: !prev[pKey] }))}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' || e.key === ' ') {
                      e.preventDefault();
                      setExpandedPromptKeys(prev => ({ ...prev, [pKey]: !prev[pKey] }));
                    }
                  }}
                  className="w-full flex items-center justify-between gap-2 px-3 py-1.5 text-[11px] text-slate-300 hover:text-white hover:bg-white/5 transition-colors cursor-pointer"
                >
                  <div className="flex items-center gap-1.5 min-w-0 flex-1">
                    <FiZap size={12} style={{ color: 'var(--color-brand-light)' }} className="shrink-0" />
                    <span className="font-semibold shrink-0 text-sky-300">
                      {t('usedPrompt')}:
                    </span>
                    <span dir="auto" className="truncate text-slate-300 font-mono text-[11px]">
                      {p.prompt.replace(/\s+/g, ' ')}
                    </span>
                  </div>
                  <div className="flex items-center gap-1.5 shrink-0">
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        navigator.clipboard?.writeText(p.prompt);
                        setCopiedPromptKey(pKey);
                        setTimeout(() => setCopiedPromptKey(null), 1800);
                      }}
                      title={copiedPromptKey === pKey ? t('promptCopied') : t('copyPrompt')}
                      className="p-1 rounded-md hover:bg-white/10 text-slate-400 hover:text-white transition-colors cursor-pointer"
                    >
                      {copiedPromptKey === pKey ? <FiCheck size={12} className="text-emerald-400" /> : <FiCopy size={12} />}
                    </button>
                    <FiChevronDown size={13} className={`transition-transform duration-200 ${isPromptOpen ? 'rotate-180' : ''}`} />
                  </div>
                </div>
                {isPromptOpen && (
                  <div
                    dir="auto"
                    style={{ userSelect: 'text', WebkitUserSelect: 'text' }}
                    className="px-3 py-2 text-[11px] font-mono text-slate-200 bg-black/45 border-t border-white/10 whitespace-pre-wrap break-words select-text cursor-text"
                  >
                    {p.prompt}
                  </div>
                )}
              </div>
            );
          }
          return (
            <React.Fragment key={`txt-${idx}`}>
              {renderFormattedTextSegment(p.content, idx, seenMedia)}
            </React.Fragment>
          );
        })}
      </div>
    );
  };

  const activeMessages = Array.isArray(messages) ? messages.filter(m => !m.scheduled) : [];
  const scheduledMessages = Array.isArray(messages) ? messages.filter(m => m.scheduled) : [];

  return (
    <div className="flex flex-col gap-4 pt-11 px-4 pb-2 select-text">
      <div className="flex flex-col gap-4">
        {activeMessages.map((msg, index) => {
          const msgId = msg.id ? `${msg.id}-${index}` : `idx-${index}`;
          const isUser = msg.role === 'user';
          const actions = Array.isArray(msg.actions) ? msg.actions : [];
          const rawContentStr = typeof msg.content === 'string' ? msg.content.trim() : '';
          const isErrorNotice = !isUser && (
            rawContentStr.startsWith('⚠️') ||
            rawContentStr.includes('حدث خطأ أثناء التفكير') ||
            rawContentStr.includes('تعذر الاتصال بخادم')
          );

          return (
            <div 
              key={msgId} 
              className={`flex flex-col ${isUser ? 'items-end' : 'items-start'} group relative`}
            >
              {/* 0. Collapsed Past Reasoning Steps for this assistant turn */}
              {!isUser && Array.isArray(msg.thoughts) && msg.thoughts.length > 0 && (
                <div className="w-full max-w-[92%] mb-1.5 space-y-1">
                  {msg.thoughts.map((th, thIdx) => {
                    const thText = typeof th === 'string' ? th : (th?.text || th?.content || '');
                    if (!thText.trim()) return null;
                    const thKey = `${msgId}-th-${thIdx}`;
                    const isOpen = Boolean(expandedThoughtKeys[thKey]);
                    const firstLine = thText.trim().split('\n')[0];
                    return (
                      <div
                        key={thKey}
                        className="rounded-xl border border-white/10 bg-black/30 backdrop-blur-md overflow-hidden transition-all"
                      >
                        <button
                          type="button"
                          onClick={() => togglePastThought(thKey)}
                          className="w-full flex items-center justify-between gap-2 px-3 py-1.5 text-[11px] text-slate-300 hover:text-white hover:bg-white/5 transition-colors cursor-pointer"
                        >
                          <div className="flex items-center gap-1.5 min-w-0">
                            <FiCpu size={12} style={{ color: 'var(--color-brand-light)' }} className="shrink-0" />
                            <span className="font-semibold shrink-0 text-slate-400">
                              {t('thoughtNumber', { num: thIdx + 1 })}
                            </span>
                            <span className="truncate text-slate-300 font-mono text-[11px]">{firstLine}</span>
                          </div>
                          <FiChevronDown size={13} className={`shrink-0 transition-transform duration-200 ${isOpen ? 'rotate-180' : ''}`} />
                        </button>
                        {isOpen && (
                          <div
                            dir="auto"
                            className="px-3 py-2 text-[11px] font-mono text-slate-200 bg-black/35 border-t border-white/10 max-h-40 overflow-y-auto custom-scrollbar whitespace-pre-wrap break-words select-text cursor-text"
                            style={{ userSelect: 'text', WebkitUserSelect: 'text' }}
                          >
                            {thText.trim()}
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}

              {/* 1. Tool Execution Action Steps (if any occurred before or during this message) */}
              {!isUser && actions.length > 0 && (
                <div className="w-full max-w-[92%] mb-2 space-y-1.5 animate-in fade-in duration-150">
                  {actions.map((act, actIdx) => (
                    <ActionStepItem 
                      key={`${msgId}-act-${actIdx}`}
                      name={act.name}
                      args={act.args}
                      status={act.status}
                      output={act.output}
                    />
                  ))}
                </div>
              )}

              {/* 2. Message Bubble */}
              {Boolean(typeof msg.content === 'string' ? msg.content.trim() : msg.content) && (
                <div
                  style={
                    isUser
                      ? { backgroundColor: "var(--color-brand)" }
                      : isErrorNotice
                        ? {}
                        : {
                            background: "linear-gradient(145deg, var(--win-glass-bg, rgba(24,20,36,0.85)), var(--win-glass-bg-dark, rgba(16,14,26,0.92)))",
                            borderColor: "var(--win-glass-border, rgba(255,255,255,0.12))"
                          }
                  }
                  className={`w-full rounded-3xl p-4 shadow-lg relative transition-all ${
                    isUser
                      ? 'taligent-user-bubble text-white rounded-tr-md shadow-md'
                      : isErrorNotice
                        ? 'bg-rose-950/80 border border-rose-500/40 text-rose-100 rounded-tl-md backdrop-blur-md shadow-[0_4px_20px_rgba(244,63,94,0.15)]'
                        : 'taligent-assistant-bubble border text-slate-100 rounded-tl-md backdrop-blur-md'
                  }`}
                >
                  {/* Live Steering Badge when user clicked Send Immediately on a scheduled message */}
                  {isUser && msg.isSteer && (
                    <div className="flex items-center gap-1.5 pb-2 mb-2 border-b border-white/20 text-[11px] font-bold text-emerald-200">
                      <FiZap size={13} className="text-emerald-300 shrink-0" />
                      <span>{t('immediateSteering')}</span>
                    </div>
                  )}

                  {/* Styled Error Banner Header when message is a Server/LLM Error */}
                  {isErrorNotice && (
                    <div className="flex items-center justify-between gap-2 pb-2.5 mb-2.5 border-b border-rose-500/25">
                      <div className="flex items-center gap-2 text-rose-300 font-bold text-xs">
                        <FiAlertTriangle size={15} className="text-rose-400 shrink-0" />
                        <span>{t('aiServerNotice')}</span>
                      </div>
                      <button
                        type="button"
                        onClick={() => onRetryMessage && onRetryMessage(msg)}
                        className="flex items-center gap-1.5 px-2.5 py-1 rounded-xl bg-rose-500/20 hover:bg-rose-500/35 border border-rose-400/30 text-rose-200 text-[11px] font-semibold transition-colors cursor-pointer"
                      >
                        <FiRefreshCw size={11} />
                        <span>{t('retry')}</span>
                      </button>
                    </div>
                  )}

                  {/* Message Text or Inline Edit Mode */}
                  {isUser && editingId === msgId ? (
                    <div className="space-y-2.5">
                      <textarea
                        value={editText}
                        onChange={(e) => setEditText(e.target.value)}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter' && !e.shiftKey) {
                            e.preventDefault();
                            if (editText.trim()) {
                              setEditingId(null);
                              if (onEditMessage) onEditMessage(msg, editText.trim(), index);
                            }
                          } else if (e.key === 'Escape') {
                            setEditingId(null);
                          }
                        }}
                        rows={3}
                        autoFocus
                        dir="auto"
                        className="w-full rounded-xl bg-black/35 border border-white/25 p-2.5 text-sm text-white placeholder-white/50 focus:outline-none focus:border-white resize-none font-sans leading-relaxed"
                      />
                      <div className="flex items-center justify-end gap-2">
                        <button
                          type="button"
                          onClick={() => setEditingId(null)}
                          className="flex items-center gap-1 px-3 py-1 rounded-xl bg-black/30 hover:bg-black/50 text-white/90 text-xs font-medium transition-colors cursor-pointer"
                        >
                          <FiX size={12} />
                          <span>{t('cancel')}</span>
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            if (editText.trim()) {
                              setEditingId(null);
                              if (onEditMessage) onEditMessage(msg, editText.trim(), index);
                            }
                          }}
                          className="flex items-center gap-1.5 px-3.5 py-1 rounded-xl bg-white text-slate-900 hover:bg-slate-100 text-xs font-bold shadow-md transition-all cursor-pointer active:scale-95"
                        >
                          <FiSend size={12} />
                          <span>{t('sendEdit')}</span>
                        </button>
                      </div>
                    </div>
                  ) : (
                    renderContentWithCodeBlocks(
                      (isErrorNotice ? rawContentStr.replace(/^⚠️\s*/, '') : (msg.content || msg.text || ''))
                        .replace(/\[\s*CHOICES\s*\][\s\S]*?(?:\[\s*\/\s*CHOICES\s*\]|$)/gi, '')
                        .trim(),
                      msgId
                    )
                  )}
                  {msg.timestamp && (() => {
                    const d = new Date(msg.timestamp);
                    if (Number.isNaN(d.getTime())) return null;
                    const pad = (n) => String(n).padStart(2, '0');
                    const formatted = `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
                    return (
                      <div dir="ltr" className={`mt-2 text-[10px] font-mono select-none ${isUser ? 'text-white/70 text-end' : 'text-slate-400/80 text-end'}`}>
                        {formatted}
                      </div>
                    );
                  })()}
                </div>
              )}

              {/* Action Toolbar on Hover (positioned cleanly below the bubble so it never covers message text) */}
              {Boolean(typeof msg.content === 'string' ? msg.content.trim() : msg.content) && (
                <div className={`taligent-hover-toolbar mt-1 flex items-center gap-1 opacity-0 group-hover:opacity-100 focus-within:opacity-100 transition-opacity duration-150 ${isUser ? 'self-end' : 'self-start'} bg-[#120f1e]/90 border border-white/10 rounded-xl px-2 py-0.5 shadow-lg`}>
                  <button
                    type="button"
                    onClick={() => handleCopy(typeof msg.content === 'string' ? msg.content : JSON.stringify(msg.content), msgId)}
                    style={{ color: "inherit" }} className="p-1 hover:text-brand text-slate-400 transition-colors cursor-pointer"
                    title={copiedId === msgId ? t('copied') : t('copy')}
                  >
                    {copiedId === msgId ? (
                      <span key="copied"><FiCheck size={13} className="text-emerald-400" /></span>
                    ) : (
                      <span key="copy"><FiCopy size={13} /></span>
                    )}
                  </button>

                  {isUser ? (
                    <>
                      <button
                        type="button"
                        onClick={() => {
                          const rawText = typeof msg.content === 'string' ? msg.content : JSON.stringify(msg.content);
                          setEditText(rawText);
                          setEditingId(msgId);
                          try {
                            window.dispatchEvent(new CustomEvent('taligent:populate-input', { detail: { text: rawText } }));
                          } catch {}
                        }}
                        className="p-1 hover:text-amber-400 text-slate-400 transition-colors cursor-pointer"
                        title={t('editAndResend')}
                      >
                        <FiEdit2 size={13} />
                      </button>
                      <button
                        type="button"
                        onClick={() => onRetryMessage && onRetryMessage(msg)}
                        className="p-1 hover:text-cyan-400 text-slate-400 transition-colors cursor-pointer"
                        title={t('retry')}
                      >
                        <FiRefreshCw size={13} />
                      </button>
                    </>
                  ) : (
                    <>
                      <button
                        type="button"
                        onClick={() => onRetryMessage && onRetryMessage(msg)}
                        className="p-1 hover:text-cyan-400 text-slate-400 transition-colors cursor-pointer"
                        title={t('retry')}
                      >
                        <FiRefreshCw size={13} />
                      </button>
                      <button
                        type="button"
                        onClick={() => onReplyMessage && onReplyMessage(msg)}
                        className="p-1 hover:text-indigo-400 text-slate-400 transition-colors cursor-pointer"
                        title={t('reply')}
                      >
                        <FiCornerUpLeft size={13} />
                      </button>
                      <button
                        type="button"
                        className="p-1 hover:text-green-400 text-slate-400 transition-colors cursor-pointer"
                        title={t('like')}
                      >
                        <FiThumbsUp size={13} />
                      </button>
                      <button
                        type="button"
                        className="p-1 hover:text-red-400 text-slate-400 transition-colors cursor-pointer"
                        title={t('dislike')}
                      >
                        <FiThumbsDown size={13} />
                      </button>
                    </>
                  )}
                </div>
              )}

              {/* Interactive Choice List (when last assistant message asks options) */}
              {msg.role !== 'user' && index === activeMessages.length - 1 && !isThinking && onSendMessage && (() => {
                const msgKey = msg.id || `m-${index}`;
                const rawChoiceSrc = msg.content || msg.text || '';
                const choices = extractInteractiveChoices(rawChoiceSrc);
                if (!choices.length) return null;
                const chosen = answeredChoices[msgKey];
                if (chosen) {
                  return (
                    <div
                      dir={isRtl ? 'rtl' : 'ltr'}
                      className="mt-2 px-3 py-1.5 rounded-xl bg-emerald-500/15 border border-emerald-500/35 text-emerald-200 text-xs flex items-center gap-2"
                    >
                      <FiCheck size={13} className="text-emerald-400 shrink-0" />
                      <span dir="auto">{t('selectedPrefix')} {chosen}</span>
                    </div>
                  );
                }
                const submitChoice = (val) => {
                  const cleanVal = String(val || '').trim();
                  if (!cleanVal) return;
                  setAnsweredChoices(prev => ({ ...prev, [msgKey]: cleanVal }));
                  setCustomChoiceOpenKey(null);
                  setCustomChoiceText('');
                  onSendMessage(cleanVal);
                };
                return (
                  <div
                    dir={isRtl ? 'rtl' : 'ltr'}
                    className="mt-2.5 p-2.5 rounded-2xl bg-white/[0.04] border border-white/15 space-y-2 max-w-[92%]"
                  >
                    <div className="text-[11px] font-bold text-sky-300">
                      {t('chooseOptionPrompt')}
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {choices.map((opt, oi) => (
                        <button
                          key={oi}
                          type="button"
                          dir="auto"
                          onClick={() => submitChoice(opt)}
                          className="px-3 py-1.5 rounded-xl bg-sky-500/15 hover:bg-sky-500/30 border border-sky-400/35 hover:border-sky-300 text-slate-100 text-xs font-medium transition-all cursor-pointer text-start active:scale-95"
                        >
                          {opt}
                        </button>
                      ))}
                      <button
                        type="button"
                        onClick={() => {
                          setCustomChoiceOpenKey(prev => prev === msgKey ? null : msgKey);
                          setCustomChoiceText('');
                        }}
                        className="px-3 py-1.5 rounded-xl bg-amber-500/15 hover:bg-amber-500/30 border border-amber-400/40 text-amber-200 text-xs font-semibold transition-all cursor-pointer active:scale-95"
                      >
                        {t('otherWriteCustom')}
                      </button>
                    </div>
                    {customChoiceOpenKey === msgKey && (
                      <form
                        onSubmit={(e) => { e.preventDefault(); submitChoice(customChoiceText); }}
                        className="flex items-center gap-2 pt-1"
                      >
                        <input
                          type="text"
                          autoFocus
                          dir="auto"
                          value={customChoiceText}
                          onChange={(e) => setCustomChoiceText(e.target.value)}
                          placeholder={t('typeCustomChoice')}
                          className="flex-1 px-3 py-1.5 rounded-xl bg-black/50 border border-white/20 focus:border-amber-400 outline-none text-white text-xs"
                        />
                        <button
                          type="submit"
                          disabled={!customChoiceText.trim()}
                          className="px-3 py-1.5 rounded-xl bg-amber-600 hover:bg-amber-500 disabled:opacity-40 text-white text-xs font-bold cursor-pointer flex items-center gap-1"
                        >
                          <FiSend size={12} />
                          <span>{t('send')}</span>
                        </button>
                      </form>
                    )}
                  </div>
                );
              })()}

            </div>
          );
        })}
      </div>

      {/* Watcher Subagent Live Guard Card (Active during long ComfyUI/GPU background jobs) */}
      {watcherStatus?.active && (
        <div className="mx-2 my-1 rounded-2xl border border-emerald-400/45 bg-emerald-950/40 backdrop-blur-xl p-3 space-y-2 shadow-[0_4px_20px_rgba(16,185,129,0.2)] animate-in fade-in">
          <div className="flex items-center justify-between gap-2 text-xs">
            <div className="flex items-center gap-2 font-bold text-emerald-300">
              <span className="w-2.5 h-2.5 rounded-full bg-emerald-400 animate-pulse shrink-0" />
              <span>{t('longTaskWatcher')}</span>
            </div>
            <div className="flex items-center gap-2">
              {Number(watcherStatus.elapsedSec) >= 0 && (
                <span dir="ltr" className="px-2 py-0.5 rounded-md bg-black/40 border border-emerald-400/30 font-mono text-[11px] text-emerald-200">
                  {Math.floor(watcherStatus.elapsedSec / 60)}m {watcherStatus.elapsedSec % 60}s
                </span>
              )}
              {typeof onStopExecution === 'function' && (
                <button
                  type="button"
                  onClick={onStopExecution}
                  className="px-2 py-0.5 rounded-md bg-red-500/20 hover:bg-red-500/40 border border-red-400/40 text-red-200 text-[11px] font-semibold cursor-pointer transition-colors"
                  title={t('stopExecution') || 'Stop'}
                >
                  ⏹ {t('stopExecution') || 'إيقاف'}
                </button>
              )}
            </div>
          </div>
          <div dir="auto" className="text-xs text-slate-100 leading-relaxed">
            {watcherStatus.statusText}
          </div>
          <div className="space-y-1">
            <div className="w-full h-1.5 rounded-full bg-black/50 overflow-hidden border border-white/10">
              {typeof watcherStatus.progressPct === 'number' ? (
                <div
                  style={{ width: `${Math.max(4, Math.min(100, watcherStatus.progressPct))}%` }}
                  className="h-full bg-gradient-to-r from-emerald-400 to-cyan-400 transition-all duration-300"
                />
              ) : (
                <div
                  style={{ width: '40%' }}
                  className="h-full bg-gradient-to-r from-emerald-400 to-cyan-400 animate-pulse"
                />
              )}
            </div>
            {watcherStatus.stepInfo && (
              <div className="text-[11px] text-emerald-200/80 font-mono text-end">{watcherStatus.stepInfo}</div>
            )}
          </div>
        </div>
      )}

      {/* Live Reasoning / Execution Progress Accordion (Matches Active Theme & hides immediately when idle) */}
      <div className={(isThinking || (isExecuting && Boolean(typeof thoughts === 'string' ? thoughts.trim() : thoughts?.content?.trim()))) ? 'mx-2 my-1 animate-in fade-in' : 'hidden'}>
        <div
          style={{
            background: "linear-gradient(145deg, var(--win-glass-bg, rgba(21,17,34,0.85)), var(--win-glass-bg-dark, rgba(15,12,26,0.92)))",
            borderColor: "var(--win-glass-border-active, var(--color-brand-border))",
            boxShadow: "0 4px 20px var(--color-brand-glow)"
          }}
          className="border rounded-2xl overflow-hidden transition-all duration-300 backdrop-blur-xl"
        >
          <button
            type="button"
            onClick={() => setIsReasoningOpen(prev => !prev)}
            style={{ color: "var(--color-brand-light)" }}
            className="w-full flex items-center justify-between p-3 cursor-pointer select-none text-xs font-semibold hover:brightness-110 transition-colors"
          >
            <div className="flex items-center gap-2">
              <FiCpu size={15} className="animate-spin" />
              <span>{(isExecuting && !isThinking) ? t('executingLiveProgress') : t('thinkingAndLogic')}</span>
            </div>
            <FiChevronDown className={`transition-transform duration-300 ${isReasoningOpen ? 'rotate-180' : ''}`} size={14} />
          </button>
          {isReasoningOpen && (
            <div
              ref={liveThoughtScrollRef}
              dir="auto"
              className="px-4 py-2.5 text-xs text-slate-100 font-mono border-t leading-relaxed select-text cursor-text max-h-36 overflow-y-auto custom-scrollbar whitespace-pre-wrap break-words"
              style={{
                backgroundColor: "var(--color-brand-bg-dark, rgba(255,255,255,0.06))",
                borderColor: "var(--win-glass-border, rgba(255,255,255,0.1))",
                userSelect: "text",
                WebkitUserSelect: "text"
              }}
            >
              {(typeof thoughts === 'string' ? thoughts.trim() : thoughts?.content?.trim()) || t('analyzingAndPlanning')}
            </div>
          )}
        </div>
      </div>

      {/* Scheduled / Queued User Messages with Direct Action Controls (Send Immediately / Steer, Edit, Cancel) */}
      <div className={scheduledMessages.length > 0 ? "flex flex-col gap-3 mt-1" : "hidden"}>
        {scheduledMessages.map((sMsg, sIdx) => {
          const sKey = sMsg.id ? `sched-${sMsg.id}` : `sched-${sIdx}`;
          return (
            <div
              key={sKey}
              className="w-full rounded-2xl bg-[#241a12]/90 border-2 border-dashed border-amber-500/55 p-3.5 shadow-lg backdrop-blur-md animate-in fade-in duration-150 space-y-2.5"
            >
              {/* Header Row: Queue Status Badge + 3 Interactive Action Buttons */}
              <div className="flex items-center justify-between gap-2 flex-wrap pb-2 border-b border-amber-500/20">
                <div className="flex items-center gap-2 text-amber-300 text-xs font-bold">
                  <FiClock size={14} className="text-amber-400 animate-pulse shrink-0" />
                  <span>{t('scheduledInQueue')}</span>
                  {scheduledMessages.length > 1 && (
                    <span className="px-1.5 py-0.5 rounded-md bg-amber-500/20 text-[10px] font-mono text-amber-200">
                      #{sIdx + 1}
                    </span>
                  )}
                </div>

                <div className="flex items-center gap-1.5 flex-wrap">
                  {/* 1. Send Immediately / Steer Now */}
                  <button
                    type="button"
                    onClick={() => onSendScheduledImmediately && onSendScheduledImmediately(sMsg)}
                    title={t('sendNowTooltip')}
                    className="flex items-center gap-1 px-2.5 py-1 rounded-lg bg-emerald-500/20 hover:bg-emerald-500/35 border border-emerald-500/45 text-emerald-300 hover:text-white text-[11px] font-bold transition-colors cursor-pointer"
                  >
                    <FiZap size={12} />
                    <span>{t('sendNow')}</span>
                  </button>

                  {/* 2. Edit in Input Box */}
                  <button
                    type="button"
                    onClick={() => onEditScheduledGoal && onEditScheduledGoal(sMsg)}
                    title={t('editScheduledTooltip')}
                    className="flex items-center gap-1 px-2.5 py-1 rounded-lg bg-blue-500/20 hover:bg-blue-500/35 border border-blue-500/45 text-blue-300 hover:text-white text-[11px] font-bold transition-colors cursor-pointer"
                  >
                    <FiEdit2 size={12} />
                    <span>{t('edit')}</span>
                  </button>

                  {/* 3. Cancel / Remove from Queue */}
                  <button
                    type="button"
                    onClick={() => onCancelScheduledGoal && onCancelScheduledGoal(sMsg)}
                    title={t('cancelScheduledTooltip')}
                    className="flex items-center gap-1 px-2.5 py-1 rounded-lg bg-rose-500/20 hover:bg-rose-500/35 border border-rose-500/45 text-rose-300 hover:text-white text-[11px] font-bold transition-colors cursor-pointer"
                  >
                    <FiTrash2 size={12} />
                    <span>{t('cancel')}</span>
                  </button>
                </div>
              </div>

              {/* Scheduled Message Content */}
              <div className="text-slate-100 text-sm leading-relaxed select-text">
                {renderContentWithCodeBlocks(sMsg.content, sKey)}
              </div>
            </div>
          );
        })}
      </div>

      <div ref={feedEndRef} />
    </div>
  );
}
