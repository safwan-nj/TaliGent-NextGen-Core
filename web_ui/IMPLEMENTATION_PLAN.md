# TaliGent-NextGen Web UI — Master Implementation Plan

> **Target Directory:** `web_ui/`  
> **Framework:** React 19 + Vite  
> **Language Rule:** Strictly JavaScript / JSX (`.js`, `.jsx`). **NO TypeScript (`.ts`, `.tsx`).**  
> **Design Foundation:** `safigrid` component library (`web_ui/src/safigrid`).  
> **Backend Integration:** WebSocket `ws://127.0.0.1:8765`.  
> **Desktop App Guarantee:** Zero modifications to `droplet_launcher.py` and `overlay/spotlight_chat.py`.

---

## 🏗️ Architecture & Philosophy
1. **Single Source of Truth for Design:** Re-use and adapt components from `safigrid` (`Button`, `Card`, `Input`, `CodeBlock`, `Toast`, `Badge`, `ThemeContext`).
2. **Resilience & Fault Isolation:** If any step fails, progress can be resumed from the exact completed step using `PROGRESS.md`.
3. **Local LLM Delegation:** Code generation tasks will be handed to the local model (`qwen3.5-27b-claude-4.6-opus-reasoning-distilled` via LM Studio at `http://localhost:1234/v1`), with Antigravity acting as reviewer and verifier.

---

## 📋 Phased Roadmap

### Phase 1: Environment & Scaffolding
- [ ] **Step 1.1:** Create `web_ui/package.json` with matching dependencies (`react`, `react-dom`, `react-icons`, `axios`, `clsx`, `tailwind-merge`, `vite`, `tailwindcss`, `postcss`, `autoprefixer`).
- [ ] **Step 1.2:** Create `web_ui/vite.config.js` with React plugin and alias/port configuration (`port: 3000`).
- [ ] **Step 1.3:** Configure Tailwind & PostCSS:
  - Copy/adapt `tailwind.config.js` from `safigrid`.
  - Create `postcss.config.js`.
- [ ] **Step 1.4:** Create `web_ui/index.html` with title "TaliGent NextGen" and root container.
- [ ] **Step 1.5:** Run `npm install` inside `web_ui` to ensure all dependencies resolve cleanly.

### Phase 2: Theme, Global Styles & Core Safigrid Adaptation
- [ ] **Step 2.1:** Copy and adapt `safigrid/src/index.css` to `web_ui/src/index.css` (Glassmorphism classes, CSS theme variables).
- [ ] **Step 2.2:** Import/Adapt `ThemeContext.jsx` into `web_ui/src/context/ThemeContext.jsx` for dark/light switching.
- [ ] **Step 2.3:** Import essential `safigrid` components into `web_ui/src/components/`:
  - `Form/Button.jsx` & `Form/Input.jsx` & `Form/Toggle.jsx`
  - `Card/Card.jsx` & `Modal/GlassContainer.jsx`
  - `Notification/Badge.jsx`, `Notification/Toast.jsx`, `Notification/Alert.jsx`
  - `CodeBlock/CodeBlock.jsx` (for syntax highlighting in agent responses).

### Phase 3: WebSocket Hook & State Management
- [ ] **Step 3.1:** Implement `web_ui/src/hooks/useTaliGentSocket.js`:
  - Connect to `ws://127.0.0.1:8765`.
  - Automatic reconnect with exponential backoff.
  - Event listeners:
    - `thought`: Live stream of agent inner thoughts & plan reasoning.
    - `state`: Status (`idle`, `thinking`, `executing`, `responding`).
    - `response`: Final response chunks or complete answers.
    - `error`: Error notifications.
  - Outgoing message dispatcher:
    - Send prompt: `{ "type": "prompt", "text": "...", "session_id": "..." }`.
    - Stop/cancel execution: `{ "type": "stop" }`.

### Phase 4: UI Assembly & Experience
- [ ] **Step 4.1:** **Header Component (`src/components/TopBar.jsx`):**
  - TaliGent branding + "By : SAFI".
  - Connection status badge (Connected / Disconnected / Reconnecting).
  - Current model indicator (LM Studio Local).
  - Theme toggle switch.
- [ ] **Step 4.2:** **Thought Stream Panel (`src/components/ThoughtStream.jsx`):**
  - Collapsible/accordion glass card showing live agent steps and reasoning.
  - Subtle pulsing animation when the agent is `thinking` or `executing`.
- [ ] **Step 4.3:** **Chat History & Message Area (`src/components/ChatArea.jsx`):**
  - User and Assistant message bubbles.
  - Code rendering via `CodeBlock` component with copy-to-clipboard.
  - Auto-scroll to latest message.
- [ ] **Step 4.4:** **Prompt Input Bar (`src/components/PromptBar.jsx`):**
  - Glassmorphic textarea/input supporting Shift+Enter for new line.
  - Send button with loading state indicator.
- [ ] **Step 4.5:** Main `App.jsx` integration combining all panels into a responsive, polished layout.

### Phase 5: Verification & Launch
- [ ] **Step 5.1:** Start Vite development server (`npm run dev`) and verify zero console errors.
- [ ] **Step 5.2:** Test end-to-end WebSocket round-trip with running TaliGent backend.
- [ ] **Step 5.3:** Validate light and dark mode appearance across all components.
- [ ] **Step 5.4:** Final code audit ensuring strict JSX compliance and preservation of desktop PyQt6 files.

