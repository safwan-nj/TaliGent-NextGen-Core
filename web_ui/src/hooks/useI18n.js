import { useState, useEffect } from 'react';
import { TRANSLATIONS, getTranslation } from '../i18n/translations.js';
import { APP_CONFIG } from '../constants/config.js';

let lastSyncedLanguage = null;

export function useI18n() {
  const [lang, setLangState] = useState(() => {
    try {
      return localStorage.getItem('taligent_language') || APP_CONFIG.DEFAULT_LANGUAGE;
    } catch {
      return APP_CONFIG.DEFAULT_LANGUAGE;
    }
  });

  const setLanguage = (newLang) => {
    if (TRANSLATIONS[newLang]) {
      setLangState(newLang);
      try {
        localStorage.setItem('taligent_language', newLang);
        window.dispatchEvent(new CustomEvent('taligent:language-changed', { detail: newLang }));
      } catch {
        // ignore
      }
      if (window.electronAPI?.syncLanguage) {
        window.electronAPI.syncLanguage(newLang);
      }
    }
  };

  const changeLanguage = setLanguage;
  const t = (key, vars) => getTranslation(lang, key, vars);
  const dir = TRANSLATIONS[lang]?.dir || TRANSLATIONS.en?.dir || 'ltr';
  const isRtl = dir === 'rtl';

  useEffect(() => {
    document.documentElement.dir = dir;
    document.documentElement.lang = lang;
    if (lastSyncedLanguage !== lang) {
      lastSyncedLanguage = lang;
      if (window.electronAPI?.syncLanguage) {
        window.electronAPI.syncLanguage(lang);
      }
    }
  }, [lang, dir]);

  // Listen to cross-component and Electron language sync
  useEffect(() => {
    const handleCustomChange = (e) => {
      const newLang = e.detail;
      if (newLang && newLang !== lang && TRANSLATIONS[newLang]) {
        setLangState(newLang);
      }
    };

    const handleStorageChange = (e) => {
      if (e.key === 'taligent_language' && e.newValue && e.newValue !== lang) {
        if (TRANSLATIONS[e.newValue]) {
          setLangState(e.newValue);
        }
      }
    };

    window.addEventListener('taligent:language-changed', handleCustomChange);
    window.addEventListener('storage', handleStorageChange);

    let unsubscribeElectron = null;
    if (window.electronAPI?.onLanguageSync) {
      unsubscribeElectron = window.electronAPI.onLanguageSync((newLang) => {
        if (newLang && newLang !== lang && TRANSLATIONS[newLang]) {
          setLangState(newLang);
          try {
            localStorage.setItem('taligent_language', newLang);
          } catch {
            // ignore
          }
        }
      });
    }

    return () => {
      window.removeEventListener('taligent:language-changed', handleCustomChange);
      window.removeEventListener('storage', handleStorageChange);
      if (unsubscribeElectron) unsubscribeElectron();
    };
  }, [lang]);

  return { 
    lang, 
    language: lang, 
    setLanguage, 
    changeLanguage, 
    t, 
    dir, 
    isRtl, 
    supportedLanguages: APP_CONFIG.SUPPORTED_LANGUAGES 
  };
}

export default useI18n;
