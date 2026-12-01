import React, { useState, useEffect, useRef } from 'react';
import { FiMic, FiSquare, FiX, FiCheck, FiRadio, FiLoader } from 'react-icons/fi';
import { useI18n } from '../hooks/useI18n.js';
import { APP_CONFIG } from '../constants/config.js';

// Pure-JS 16kHz Mono 16-bit PCM WAV encoder (works offline/in Electron without WebM/ffmpeg)
function encodePcmToWav16k(chunks, inputRate) {
  let totalLen = 0;
  for (let i = 0; i < chunks.length; i++) totalLen += chunks[i].length;
  const merged = new Float32Array(totalLen);
  let offset = 0;
  for (let i = 0; i < chunks.length; i++) {
    merged.set(chunks[i], offset);
    offset += chunks[i].length;
  }

  const targetRate = 16000;
  let samples = merged;
  if (inputRate && inputRate !== targetRate && totalLen > 0) {
    const ratio = inputRate / targetRate;
    const outLen = Math.max(1, Math.floor(totalLen / ratio));
    const downsampled = new Float32Array(outLen);
    for (let i = 0; i < outLen; i++) {
      const srcIdx = i * ratio;
      const idx0 = Math.floor(srcIdx);
      const idx1 = Math.min(idx0 + 1, totalLen - 1);
      const frac = srcIdx - idx0;
      downsampled[i] = merged[idx0] * (1 - frac) + merged[idx1] * frac;
    }
    samples = downsampled;
  }

  const buffer = new ArrayBuffer(44 + samples.length * 2);
  const view = new DataView(buffer);
  const writeStr = (off, s) => {
    for (let i = 0; i < s.length; i++) view.setUint8(off + i, s.charCodeAt(i));
  };
  writeStr(0, 'RIFF');
  view.setUint32(4, 36 + samples.length * 2, true);
  writeStr(8, 'WAVE');
  writeStr(12, 'fmt ');
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, targetRate, true);
  view.setUint32(28, targetRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  writeStr(36, 'data');
  view.setUint32(40, samples.length * 2, true);
  let byteOffset = 44;
  for (let i = 0; i < samples.length; i++) {
    const s = Math.max(-1, Math.min(1, samples[i]));
    view.setInt16(byteOffset, s < 0 ? s * 0x8000 : s * 0x7FFF, true);
    byteOffset += 2;
  }
  return new Blob([buffer], { type: 'audio/wav' });
}

export default function VoiceInputModal({ isOpen, onClose, onTranscriptionComplete }) {
  const { t, lang } = useI18n();
  const [isRecording, setIsRecording] = useState(false);
  const [isProcessing, setIsProcessing] = useState(false);
  const [transcript, setTranscript] = useState('');
  const [statusText, setStatusText] = useState('');
  const [volumeLevel, setVolumeLevel] = useState(0);
  const [sttLang, setSttLang] = useState('auto');
  const sttLangRef = useRef('auto');
  sttLangRef.current = sttLang;

  const isRecordingRef = useRef(false);
  const transcriptRef = useRef('');
  transcriptRef.current = transcript;
  const isMountedRef = useRef(true);

  const mediaStreamRef = useRef(null);
  const audioContextRef = useRef(null);
  const analyserRef = useRef(null);
  const sourceNodeRef = useRef(null);
  const processorRef = useRef(null);
  const silentGainRef = useRef(null);
  const animationFrameRef = useRef(null);
  const sampleRateRef = useRef(48000);

  const pcmChunksRef = useRef([]);
  const totalSamplesRef = useRef(0);
  const silenceSamplesRef = useRef(0);
  const hasSpeechRef = useRef(false);

  const pendingBlobsRef = useRef([]);
  const isDrainingRef = useRef(false);

  useEffect(() => {
    isMountedRef.current = true;
    return () => {
      isMountedRef.current = false;
    };
  }, []);

  // Initialize and start recording session when modal opens
  useEffect(() => {
    if (!isOpen) {
      cleanup();
      return;
    }

    setTranscript('');
    transcriptRef.current = '';
    setIsProcessing(false);
    startAudioRecordingAndMetering();

    return () => {
      cleanup();
    };
  }, [isOpen]);

  const cleanupAudioOnly = () => {
    if (animationFrameRef.current) {
      cancelAnimationFrame(animationFrameRef.current);
      animationFrameRef.current = null;
    }
    if (processorRef.current) {
      try { processorRef.current.onaudioprocess = null; } catch {}
      try { processorRef.current.disconnect(); } catch {}
      processorRef.current = null;
    }
    if (silentGainRef.current) {
      try { silentGainRef.current.disconnect(); } catch {}
      silentGainRef.current = null;
    }
    if (sourceNodeRef.current) {
      try { sourceNodeRef.current.disconnect(); } catch {}
      sourceNodeRef.current = null;
    }
    analyserRef.current = null;
    if (mediaStreamRef.current) {
      mediaStreamRef.current.getTracks().forEach((track) => track.stop());
      mediaStreamRef.current = null;
    }
    if (audioContextRef.current) {
      try { audioContextRef.current.close(); } catch {}
      audioContextRef.current = null;
    }
    isRecordingRef.current = false;
    setIsRecording(false);
    setVolumeLevel(0);
  };

  const cleanup = () => {
    cleanupAudioOnly();
    pendingBlobsRef.current = [];
    pcmChunksRef.current = [];
    totalSamplesRef.current = 0;
    silenceSamplesRef.current = 0;
    hasSpeechRef.current = false;
  };

  const sendWavToBackend = async (wavBlob) => {
    const reader = new FileReader();
    const base64Promise = new Promise((resolve, reject) => {
      reader.onloadend = () => {
        const res = reader.result || '';
        const base64 = String(res).split(',')[1] || '';
        resolve(base64);
      };
      reader.onerror = reject;
    });
    reader.readAsDataURL(wavBlob);
    const b64Data = await base64Promise;
    if (!b64Data) return { text: '', status: 'empty' };

    const ws = new WebSocket(APP_CONFIG.WS_URL);
    return await new Promise((resolve) => {
      let settled = false;
      const finish = (res) => {
        if (settled) return;
        settled = true;
        clearTimeout(timeout);
        try { ws.close(); } catch {}
        resolve(res);
      };

      const timeout = setTimeout(() => {
        finish({ text: '', status: 'timeout' });
      }, 45000);

      ws.onopen = () => {
        ws.send(JSON.stringify({
          type: 'transcribe_audio',
          audio_data: b64Data,
          language: sttLangRef.current || 'auto',
        }));
      };

      ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          if (data.type === 'transcription_result') {
            finish({
              text: data.text || '',
              status: data.status || 'success',
              error: data.error || '',
            });
          }
        } catch {}
      };

      ws.onerror = () => {
        finish({ text: '', status: 'error', error: 'WebSocket connection failed' });
      };

      ws.onclose = () => {
        finish({ text: '', status: 'closed' });
      };
    });
  };

  const enqueueTranscription = (wavBlob) => {
    pendingBlobsRef.current.push(wavBlob);
    if (isDrainingRef.current) return;

    const drainQueue = async () => {
      isDrainingRef.current = true;
      if (isMountedRef.current) {
        setIsProcessing(true);
        if (!isRecordingRef.current) {
          setStatusText(t('transcribingAudio'));
        }
      }
      try {
        while (pendingBlobsRef.current.length > 0 && isMountedRef.current) {
          const nextBlob = pendingBlobsRef.current.shift();
          const res = await sendWavToBackend(nextBlob);
          if (!isMountedRef.current) break;

          const cleanText = (res.text || '').trim();
          if (cleanText) {
            setTranscript((prev) => {
              const updated = prev && prev.trim() ? `${prev.trim()} ${cleanText}` : cleanText;
              transcriptRef.current = updated;
              return updated;
            });
            setStatusText(isRecordingRef.current ? t('micActiveListening') : t('transcriptionComplete'));
          } else if (res.status === 'error' && res.error) {
            setStatusText(t('sttError', { error: res.error }));
          }
        }
      } catch (err) {
        console.warn('Backend STT failed:', err);
      } finally {
        isDrainingRef.current = false;
        if (isMountedRef.current) {
          setIsProcessing(false);
          if (!isRecordingRef.current && !transcriptRef.current.trim()) {
            setStatusText((prev) => (prev && prev.includes(':')) ? prev : t('noClearSpeech'));
          } else if (!isRecordingRef.current && transcriptRef.current.trim()) {
            setStatusText(t('transcriptionComplete'));
          }
        }
      }
    };

    drainQueue();
  };

  const startAudioRecordingAndMetering = async () => {
    cleanupAudioOnly();
    pcmChunksRef.current = [];
    totalSamplesRef.current = 0;
    silenceSamplesRef.current = 0;
    hasSpeechRef.current = false;
    isRecordingRef.current = true;
    setIsRecording(true);
    setStatusText(t('micActiveListening'));

    try {
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        setStatusText(t('micAccessDenied'));
        isRecordingRef.current = false;
        setIsRecording(false);
        return;
      }

      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
      });
      if (!isRecordingRef.current) {
        stream.getTracks().forEach((track) => track.stop());
        return;
      }
      mediaStreamRef.current = stream;

      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) {
        setStatusText(t('micAccessDenied'));
        return;
      }

      const audioCtx = new AudioCtx();
      if (audioCtx.state === 'suspended') {
        try { await audioCtx.resume(); } catch {}
      }
      audioContextRef.current = audioCtx;
      const sr = audioCtx.sampleRate || 48000;
      sampleRateRef.current = sr;

      const source = audioCtx.createMediaStreamSource(stream);
      sourceNodeRef.current = source;

      // Metering & Visualizer
      const analyser = audioCtx.createAnalyser();
      analyser.fftSize = 64;
      analyserRef.current = analyser;
      source.connect(analyser);

      const dataArray = new Uint8Array(analyser.frequencyBinCount);
      const updateVolume = () => {
        if (!analyserRef.current) return;
        analyserRef.current.getByteFrequencyData(dataArray);
        let sum = 0;
        for (let i = 0; i < dataArray.length; i++) sum += dataArray[i];
        const avg = sum / dataArray.length;
        setVolumeLevel(Math.min(100, Math.round(avg * 1.5)));
        animationFrameRef.current = requestAnimationFrame(updateVolume);
      };
      updateVolume();

      // Direct PCM capture + live VAD auto-chunking (routed via zero-gain node to avoid speaker echo)
      const processor = audioCtx.createScriptProcessor(4096, 1, 1);
      processorRef.current = processor;
      const silentGain = audioCtx.createGain();
      silentGain.gain.value = 0;
      silentGainRef.current = silentGain;

      processor.onaudioprocess = (e) => {
        if (!isRecordingRef.current) return;
        const ch = e.inputBuffer.getChannelData(0);
        const copy = new Float32Array(ch.length);
        copy.set(ch);

        let sumSq = 0;
        for (let i = 0; i < copy.length; i++) {
          sumSq += copy[i] * copy[i];
        }
        const rms = Math.sqrt(sumSq / copy.length);
        const isSpeech = rms > 0.015;

        pcmChunksRef.current.push(copy);
        totalSamplesRef.current += copy.length;

        if (isSpeech) {
          hasSpeechRef.current = true;
          silenceSamplesRef.current = 0;
        } else {
          silenceSamplesRef.current += copy.length;
        }

        if (hasSpeechRef.current) {
          const pauseFlush = silenceSamplesRef.current >= sr * 1.3 && totalSamplesRef.current >= sr * 0.45;
          const maxDurationFlush = totalSamplesRef.current >= sr * 10;
          if (pauseFlush || maxDurationFlush) {
            const chunksToSend = pcmChunksRef.current;
            pcmChunksRef.current = [];
            totalSamplesRef.current = 0;
            silenceSamplesRef.current = 0;
            hasSpeechRef.current = false;
            const wavBlob = encodePcmToWav16k(chunksToSend, sr);
            enqueueTranscription(wavBlob);
          }
        } else if (totalSamplesRef.current > sr * 1.5) {
          // Trim older silent pre-roll chunks down to ~0.5s
          const maxPreRollSamples = Math.floor(sr * 0.5);
          while (pcmChunksRef.current.length > 1 && totalSamplesRef.current - pcmChunksRef.current[0].length >= maxPreRollSamples) {
            const dropped = pcmChunksRef.current.shift();
            totalSamplesRef.current -= dropped.length;
          }
        }
      };

      source.connect(processor);
      processor.connect(silentGain);
      silentGain.connect(audioCtx.destination);
    } catch (e) {
      console.warn('Audio capture error:', e);
      isRecordingRef.current = false;
      setIsRecording(false);
      setStatusText(t('micAccessDenied'));
    }
  };

  const handleStopRecording = () => {
    const sr = sampleRateRef.current || 48000;
    const remainingChunks = pcmChunksRef.current;
    const remainingSamples = totalSamplesRef.current;
    const spokeInTail = hasSpeechRef.current || remainingSamples >= sr * 0.25;

    pcmChunksRef.current = [];
    totalSamplesRef.current = 0;
    silenceSamplesRef.current = 0;
    hasSpeechRef.current = false;

    cleanupAudioOnly();

    if (remainingChunks.length > 0 && spokeInTail) {
      const wavBlob = encodePcmToWav16k(remainingChunks, sr);
      enqueueTranscription(wavBlob);
    } else if (!isDrainingRef.current && pendingBlobsRef.current.length === 0) {
      if (!transcriptRef.current.trim()) {
        setStatusText(t('noClearSpeech'));
      } else {
        setStatusText(t('transcriptionComplete'));
      }
    }
  };

  const handleStopAndSend = () => {
    const finalTxt = transcriptRef.current.trim();
    cleanup();
    if (finalTxt && onTranscriptionComplete) {
      onTranscriptionComplete(finalTxt);
    }
    onClose();
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 select-none">
      <div 
        className="absolute inset-0 bg-black/60 backdrop-blur-sm" 
        onClick={onClose}
        onPointerDown={onClose}
        style={{ WebkitAppRegion: 'no-drag' }}
      />

      <div 
        className="relative w-full max-w-sm rounded-2xl win7-glass win7-window-active p-6 text-center animate-in fade-in zoom-in-95 duration-200 overflow-hidden shadow-2xl"
        style={{ WebkitAppRegion: 'no-drag' }}
      >
        <button 
          type="button"
          onClick={onClose}
          className="absolute top-4 right-4 w-7 h-5 flex items-center justify-center win-btn-close text-white transition-all shadow-md cursor-pointer active:scale-95"
          title="Close"
        >
          <FiX size={13} />
        </button>

        {/* Dynamic Pulsing / Reactive Sound Visualizer */}
        <div className="relative mx-auto my-3 w-20 h-20 flex items-center justify-center">
          <div 
            style={{ 
              backgroundColor: 'var(--color-brand)',
              transform: `scale(${1 + (volumeLevel / 100) * 0.4})`,
              opacity: isRecording ? Math.max(0.2, volumeLevel / 100) : 0.1
            }} 
            className="absolute inset-0 rounded-full transition-transform duration-75 ease-out" 
          />
          <button 
            type="button"
            onClick={isRecording ? handleStopRecording : () => startAudioRecordingAndMetering()}
            style={{ 
              background: 'linear-gradient(135deg, var(--color-brand) 0%, var(--color-brand-dark) 100%)',
              boxShadow: '0 0 25px var(--color-brand-glow)' 
            }} 
            className="relative w-14 h-14 rounded-full flex items-center justify-center text-white cursor-pointer active:scale-95 transition-transform"
            title={isRecording ? t('clickToStopRecording') : t('clickToRecord')}
          >
            {isProcessing ? (
              <FiLoader size={22} className="animate-spin text-white" />
            ) : isRecording ? (
              <FiSquare size={18} className="text-white" />
            ) : (
              <FiMic size={24} className="text-white" />
            )}
          </button>
        </div>

        {/* Live Audio Spectrum Bar */}
        <div className="flex items-center justify-center gap-1 h-3 mb-2">
          {[...Array(9)].map((_, i) => {
            const barHeight = Math.max(3, (volumeLevel / 100) * (i % 2 === 0 ? 12 : 8) + (isRecording ? Math.sin(Date.now() / 200 + i) * 3 : 0));
            return (
              <div 
                key={i}
                style={{ 
                  height: `${barHeight}px`,
                  backgroundColor: 'var(--color-brand-light)'
                }}
                className="w-1 rounded-full transition-all duration-75"
              />
            );
          })}
        </div>

        <h3 className="text-base font-bold text-white mb-1 drop-shadow">
          {t('voiceDictationTitle')}
        </h3>

        {/* Language selector pill: Auto (AR+EN+DE mixed speech) or specific language */}
        <div className="flex items-center justify-center gap-1.5 mb-2">
          {[
            { id: 'auto', label: 'Auto 🌐 (AR+EN+DE)' },
            { id: 'ar-SA', label: 'عربي' },
            { id: 'en-US', label: 'EN' },
            { id: 'de-DE', label: 'DE' },
          ].map((opt) => (
            <button
              key={opt.id}
              type="button"
              onClick={() => setSttLang(opt.id)}
              className={`px-2 py-0.5 rounded-full text-[10px] font-semibold border cursor-pointer transition-colors ${
                sttLang === opt.id
                  ? 'bg-cyan-500/25 text-cyan-200 border-cyan-400/60'
                  : 'bg-white/5 text-slate-300 border-white/10 hover:bg-white/10'
              }`}
            >
              {opt.label}
            </button>
          ))}
        </div>
        
        <p className="text-xs text-slate-300 mb-3 px-2">
          {isRecording 
            ? t('speakNowHint') 
            : t('reviewTextHint')}
        </p>

        {/* Editable Transcript Textarea */}
        <div className="mb-4">
          <textarea
            value={transcript}
            onChange={(e) => setTranscript(e.target.value)}
            placeholder={t('dictationPlaceholder')}
            className="w-full min-h-[90px] max-h-[140px] p-3 rounded-xl bg-black/40 border border-white/10 text-xs text-slate-100 rtl:text-right ltr:text-left leading-relaxed outline-none focus:border-brand resize-none custom-scrollbar"
            autoFocus
          />
          {statusText && (
            <p className="text-[11px] mt-1 text-center font-medium text-slate-300">
              {statusText}
            </p>
          )}
        </div>

        {/* Action Controls */}
        <div className="flex items-center justify-center gap-3">
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-2 rounded-xl bg-white/10 hover:bg-white/15 border border-white/10 text-xs text-slate-200 font-medium transition-colors cursor-pointer"
          >
            {t('cancelQuit')}
          </button>
          
          <button
            type="button"
            onClick={handleStopAndSend}
            disabled={!transcript.trim()}
            style={{ 
              background: 'linear-gradient(135deg, var(--color-brand) 0%, var(--color-brand-dark) 100%)',
              boxShadow: '0 4px 15px var(--color-brand-glow)'
            }}
            className="px-5 py-2 rounded-xl disabled:opacity-40 disabled:cursor-not-allowed text-xs text-white font-semibold shadow-lg transition-all cursor-pointer flex items-center gap-1.5 active:scale-95 hover:brightness-110"
          >
            <FiCheck size={14} />
            <span>{t('insertIntoChat')}</span>
          </button>
        </div>
      </div>
    </div>
  );
}
