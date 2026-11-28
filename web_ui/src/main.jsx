import React from 'react';
import ReactDOM from 'react-dom/client';
import App from './App.jsx';
import './index.css';
import { ThemeProvider } from './context/ThemeContext.jsx';
import { getTranslation } from './i18n/translations.js';
import { APP_CONFIG } from './constants/config.js';

class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, error: null, retryKey: 0 };
    this.autoRecoverCount = 0;
  }

  static getDerivedStateFromError(error) {
    return { hasError: true, error };
  }

  componentDidCatch(error, errorInfo) {
    console.error('[TaliGent React Error]', error, errorInfo);
    const msg = error?.message || '';
    // Automatically recover in-place from transient DOM reconciliation errors (removeChild / insertBefore)
    if (
      (msg.includes('removeChild') || msg.includes('insertBefore') || msg.includes('NotFoundError')) &&
      this.autoRecoverCount < 5
    ) {
      this.autoRecoverCount += 1;
      setTimeout(() => {
        this.setState(prev => ({
          hasError: false,
          error: null,
          retryKey: prev.retryKey + 1
        }));
      }, 0);
    }
  }

  render() {
    if (this.state.hasError) {
      let lang = APP_CONFIG.DEFAULT_LANGUAGE || 'en';
      try { lang = localStorage.getItem('taligent_language') || lang; } catch {}
      return (
        <div style={{ WebkitAppRegion: 'no-drag', pointerEvents: 'auto' }} className="min-h-screen flex items-center justify-center p-6 bg-slate-950/95 text-slate-100 font-sans">
          <div style={{ WebkitAppRegion: 'no-drag', pointerEvents: 'auto' }} className="max-w-md w-full bg-slate-900 border border-rose-500/40 rounded-3xl p-6 shadow-2xl text-center space-y-4">
            <div className="w-12 h-12 mx-auto rounded-2xl bg-rose-500/20 text-rose-400 flex items-center justify-center text-xl font-bold">
              !
            </div>
            <h2 className="text-lg font-bold text-white">{getTranslation(lang, 'uiErrorTitle')}</h2>
            <p className="text-xs text-rose-300 font-mono bg-black/40 p-3 rounded-xl break-words text-left select-text">
              {this.state.error?.message || getTranslation(lang, 'uiErrorFallback')}
            </p>
            <button 
              type="button"
              onClick={() => {
                this.autoRecoverCount = 0;
                this.setState(prev => ({ hasError: false, error: null, retryKey: prev.retryKey + 1 }));
              }}
              style={{ WebkitAppRegion: 'no-drag', pointerEvents: 'auto', background: "linear-gradient(135deg, var(--color-brand, #0ea5e9) 0%, var(--color-brand-dark, #0284c7) 100%)", boxShadow: "0 4px 15px var(--color-brand-glow, rgba(14,165,233,0.4))" }}
              className="px-5 py-2.5 rounded-xl text-white text-xs font-semibold transition-all hover:brightness-110 active:scale-95 cursor-pointer"
            >
              {getTranslation(lang, 'reloadUiNow')}
            </button>
          </div>
        </div>
      );
    }
    return <React.Fragment key={this.state.retryKey}>{this.props.children}</React.Fragment>;
  }
}

ReactDOM.createRoot(document.getElementById('root')).render(
  <ErrorBoundary>
    <ThemeProvider>
      <App />
    </ThemeProvider>
  </ErrorBoundary>
);
