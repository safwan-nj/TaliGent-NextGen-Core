# TaliGent-NextGen Web UI — Advanced Features & Parity Plan

> **Objective:** Bridge 100% feature parity between the original PyQt6 desktop application (`overlay/spotlight_chat.py` & `overlay/settings_dialog.py`) and the new React Web UI (`web_ui/`).  
> **Strict UI Guideline:** **Zero Emojis.** Use only clean vector icons from `react-icons` (`react-icons/fi`, `react-icons/lu`, `react-icons/tb`, `react-icons/hi2`).  
> **Framework & Style:** React JSX + Tailwind v4 + Safigrid Glassmorphism.  
> **Architecture:** Antigravity (Supervisor / Reviewer) & Local Model (Coder).

---

## Roadmap & Milestones

### Milestone A: Context Progress & Instant Compaction Widget
- [ ] **Step A.1:** Create `web_ui/src/components/ContextProgressWidget.jsx`:
  - Token consumption display (e.g. `24.5k / 128k (19%)`).
  - Dynamic color-changing progress bar (Green < 50%, Amber 50-80%, Rose > 80%).
  - Compact button with loading feedback state.
  - Zero emojis, using clean `FiZap` icon.

### Milestone B: History & Session Management Sidebar
- [ ] **Step B.1:** Create `web_ui/src/components/HistorySidebar.jsx`:
  - Slide-over glass drawer for conversation threads.
  - Live search filter across sessions.
  - "+ New Thread" button.
  - Session rows with title, timestamp, workspace folder indicator, and delete action.
  - Integration with session storage and state.

### Milestone C: Full Multi-Provider Settings Modal
- [ ] **Step C.1:** Create `web_ui/src/components/SettingsModal.jsx`:
  - Matches `overlay/settings_dialog.py`.
  - Provider selector (LM Studio Local, OpenAI Official, Custom OpenAI-Compatible).
  - Editable Base URL, API Key, Model Name, and Max Tokens.
  - "Test Connection" button with real-time ping to LM Studio / remote provider.
  - "Auto Context Compaction" toggle switch.
  - Persists settings to localStorage / backend.

### Milestone D: Advanced Capabilities & Steering Toolbar
- [ ] **Step D.1:** Upgrade `web_ui/src/components/TopBar.jsx`:
  - Integrated Model Selector dropdown with refresh button.
  - History sidebar toggle button.
  - Settings dialog trigger button.
  - Security & Permissions status badge.
- [ ] **Step D.2:** Upgrade `web_ui/src/components/PromptBar.jsx`:
  - Live Steering button ("Steer Now") when the agent is thinking.
  - Capability toggles (Vision, Mouse, Reasoning).
  - Queue Badge indicator for pending tasks.
  - Image / Screenshot attachment preview pill.

### Milestone E: Action Step Inspector (ActionStepItem)
- [ ] **Step E.1:** Create `web_ui/src/components/ActionStepItem.jsx`:
  - Discrete single-line representation for tool executions matching original UI.
  - Color-coded badges: `FILE` (Analyzed), `RUN` (Executed command), `EDIT` (Modified code), `VIEW` (Screenshot).
  - Expandable terminal code card for command outputs.

### Milestone F: Main Layout Assembly & Backend Bridge
- [ ] **Step F.1:** Wire all new modals, drawers, and context widgets into `web_ui/src/App.jsx`.
- [ ] **Step F.2:** Update `useTaliGentSocket.js` to support steering, compaction, provider switching, and full engine event schema.
- [ ] **Step F.3:** Build verification and zero-error audit.

