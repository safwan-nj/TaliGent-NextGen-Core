import React, { useState, useEffect, useRef } from 'react';
import { FiMic, FiSquare, FiX, FiCheck, FiRadio, FiLoader } from 'react-icons/fi';
import { useI18n } from '../hooks/useI18n.js';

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
  
  const recognitionRef = useRef(null);
  const mediaStreamRef = useRef(null);
  const audioContextRef = useRef(null);
  const analyserRef = useRef(null);
  const animationFrameRef = useRef(null);
  const mediaRecorderRef = useRef(null);
  const audioChunksRef = useRef([]);

  // Initialize and start recording session
  useEffect(() => {
    if (!isOpen) {
      cleanup();
      return;
    }

    setTranscript('');
    setIsRecording(true);
    setIsProcessing(false);
    setStatusText(t('micActiveListening'));

    // 1. Start audio visualizer and audio recorder
    startAudioRecordingAndMetering();

    // 2. Attempt Web Speech recognition as complementary real-time live preview
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (SpeechRecognition) {
      try {
        const recognition = new SpeechRecognition();
        recognition.continuous = true;
        recognition.interimResults = true;
        recognition.lang = sttLang === 'auto'
          ? (lang === 'ar' ? 'ar-SA' : lang === 'de' ? 'de-DE' : 'en-US')
          : sttLang;

        recognition.onresult = (event) => {
          let currentTranscript = '';
          for (let i = event.resultIndex; i < event.results.length; i++) {
            currentTranscript += event.results[i][0].transcript;
          }
          if (currentTranscript) {
            setTranscript(currentTranscript);
          }
        };

        recognition.onerror = (event) => {
          console.log('WebSpeech fallback notice:', event.error);
        };

        recognitionRef.current = recognition;
        recognition.start();
      } catch (err) {
        console.log('SpeechRecognition unavailable:', err);
      }
    }

    return () => {
      cleanup();
    };
  }, [isOpen, lang]);

  const startAudioRecordingAndMetering = async () => {
    try {
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) return;
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      mediaStreamRef.current = stream;

      // Metering & Visualizer
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (AudioCtx) {
        const audioCtx = new AudioCtx();
        audioContextRef.current = audioCtx;
        const analyser = audioCtx.createAnalyser();
        analyser.fftSize = 64;
        analyserRef.current = analyser;
        const source = audioCtx.createMediaStreamSource(stream);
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
      }

      // MediaRecorder for backend high-fidelity audio transcription
      audioChunksRef.current = [];
      const mimeType = MediaRecorder.isTypeSupported('audio/webm') ? 'audio/webm' : '';
      const recorder = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream);
      mediaRecorderRef.current = recorder;

      recorder.ondataavailable = (e) => {
        if (e.data && e.data.size > 0) {
          audioChunksRef.current.push(e.data);
        }
      };

      recorder.start(250); // Collect in slices
    } catch (e) {
      console.warn('Audio metering error:', e);
      setStatusText(t('micAccessDenied'));
    }
  };

  const cleanup = () => {
    if (animationFrameRef.current) {
      cancelAnimationFrame(animationFrameRef.current);
      animationFrameRef.current = null;
    }
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== 'inactive') {
      try { mediaRecorderRef.current.stop(); } catch {}
    }
    if (mediaStreamRef.current) {
      mediaStreamRef.current.getTracks().forEach(track => track.stop());
      mediaStreamRef.current = null;
    }
    if (audioContextRef.current) {
      try { audioContextRef.current.close(); } catch {}
      audioContextRef.current = null;
    }
    if (recognitionRef.current) {
      try { recognitionRef.current.abort(); } catch {}
      recognitionRef.current = null;
    }
    setIsRecording(false);
    setVolumeLevel(0);
  };

  // Encode an AudioBuffer into 16kHz Mono 16-bit PCM WAV Blob so Python SpeechRecognition reads it natively
  const convertBlobToWav = async (blob) => {
    const arrayBuf = await blob.arrayBuffer();
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    const ctx = new AudioCtx();
    try {
      const decoded = await ctx.decodeAudioData(arrayBuf);
      const targetRate = 16000;
      const offline = new OfflineAudioContext(1, Math.max(1, Math.ceil(decoded.duration * targetRate)), targetRate);
      const src = offline.createBufferSource();
      src.buffer = decoded;
      src.connect(offline.destination);
      src.start(0);
      const rendered = await offline.startRendering();
      const samples = rendered.getChannelData(0);
      const buffer = new ArrayBuffer(44 + samples.length * 2);
      const view = new DataView(buffer);
      const writeStr = (off, s) => { for (let i = 0; i < s.length; i++) view.setUint8(off + i, s.charCodeAt(i)); };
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
      let offset = 44;
      for (let i = 0; i < samples.length; i++) {
        const s = Math.max(-1, Math.min(1, samples[i]));
        view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7FFF, true);
        offset += 2;
      }
      return new Blob([buffer], { type: 'audio/wav' });
    } finally {
      try { await ctx.close(); } catch {}
    }
  };

  // Convert WebM/WAV audio blob to standard WAV base64 and transcribe via backend bus WebSocket
  const transcribeAudioViaBackend = async (blob) => {
    setIsProcessing(true);
    setStatusText(t('transcribingAudio'));
    try {
      let wavBlob = blob;
      try {
        wavBlob = await convertBlobToWav(blob);
      } catch (convErr) {
        console.warn('WAV conversion fallback:', convErr);
      }
      const reader = new FileReader();
      const base64Promise = new Promise((resolve, reject) => {
        reader.onloadend = () => {
          const res = reader.result;
          const base64 = res.split(',')[1];
          resolve(base64);
        };
        reader.onerror = reject;
      });
      reader.readAsDataURL(wavBlob);
      const b64Data = await base64Promise;

      const ws = new WebSocket('ws://127.0.0.1:8765');
      const text = await new Promise((resolve) => {
        const timeout = setTimeout(() => {
          try { ws.close(); } catch {}
          resolve('');
        }, 45000);

        ws.onopen = () => {
          ws.send(JSON.stringify({
            type: 'transcribe_audio',
            audio_data: b64Data,
            language: sttLangRef.current || 'auto'
          }));
        };

        ws.onmessage = (event) => {
          try {
            const data = JSON.parse(event.data);
            if (data.type === 'transcription_result') {
              clearTimeout(timeout);
              ws.close();
              if (data.status === 'error' && data.error) {
                setStatusText(t('sttError', { error: data.error }));
              }
              resolve(data.text || '');
            }
          } catch {}
        };

        ws.onerror = () => {
          clearTimeout(timeout);
          resolve('');
        };
      });

      if (text && text.trim()) {
        setTranscript(text.trim());
        setStatusText(t('transcriptionComplete'));
      } else if (!transcript.trim()) {
        setStatusText(t('noClearSpeech'));
      }
    } catch (err) {
      console.warn('Backend STT failed:', err);
    } finally {
      setIsProcessing(false);
    }
  };

  const handleStopRecording = () => {
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== 'inactive') {
      mediaRecorderRef.current.onstop = () => {
        const audioBlob = new Blob(audioChunksRef.current, { type: 'audio/webm' });
        transcribeAudioViaBackend(audioBlob);
      };
      mediaRecorderRef.current.stop();
    }
    if (recognitionRef.current) {
      try { recognitionRef.current.stop(); } catch {}
    }
    setIsRecording(false);
  };

  const handleStopAndSend = () => {
    cleanup();
    if (transcript.trim() && onTranscriptionComplete) {
      onTranscriptionComplete(transcript.trim());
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
