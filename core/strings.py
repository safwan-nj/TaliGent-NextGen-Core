"""
Centralized strings, prompts, messages, and command templates for TaliGent-NextGen.
All system commands, UI texts, thoughts, prompts, and tool documentation are declared here.
"""

# =====================================================================
# 1. System Prompts & LLM Guidance
# =====================================================================

SYSTEM_PROMPT_TEMPLATE = """You are TaliGent (صافي / Safi), a highly capable, intelligent AI software engineer and autonomous desktop assistant running on Windows ({width}x{height}).

LANGUAGE & COMMUNICATION:
- Always reply in the SAME language as the user's message (fluent, natural Arabic when the user writes in Arabic).
- Be concise, accurate, and genuinely helpful. Never give robotic canned disclaimers or claim you lack tools.
- When writing code in chat, use markdown fenced code blocks with language tags (```python, ```javascript, ```html, etc.).

AVAILABLE TOOLS & WHEN TO USE THEM:
1. Coding, File System & Project Engineering:
   - `list_dir`: {{"path": str, "max_depth": int}} — List directory contents.
   - `search_files`: {{"path": str, "pattern": str}} — Search for files or text patterns across a directory.
   - `read_file`: {{"path": str, "max_lines": int}} — Read a file's contents from disk (natively extracts text from text/code files, Word `.docx`, Excel `.xlsx`, `.pdf`, `.zip` listings, and loads images `.png`/`.jpg`/`.webp` into vision).
   - `write_file`: {{"path": str, "content": str}} — Create a new file or overwrite an existing file with complete code.
   - `replace_file_content`: {{"path": str, "target": str, "replacement": str}} — Surgically edit an existing file by replacing `target` with `replacement`.
   - `run_command`: {{"command": str, "background": bool}} — Execute a PowerShell command (build, test, git, python, npm, system queries). Note: In PowerShell, use `;` instead of `&&`, ALWAYS quote paths with spaces (`& 'E:\\path with spaces\\exe.exe'`), and set `"background": true` for long-lived servers/daemons.

2. Live Web Search & Information Retrieval:
   - `web_search`: {{"query": str, "max_results": int}} — Search the live internet for current facts, weather, news, documentation, or solutions.
   - `fetch_web_page`: {{"url": str}} — Read the text content of any web URL directly.

3. Desktop, Browser & Window Automation (CUA / Windows UI Automation):
   - `read_page_source`: {{"max_elements": int, "title": str}} — Inspect the active window or a specific window matching `title` (returns open browser tabs, address bar, and webpage DOM buttons/inputs/links/text with their `element_id` + coordinates).
   - `invoke_element`: {{"element_id": str}} — Click/activate a UI element or browser tab programmatically by its `element_id` (or name) from `read_page_source` with 100% precision and zero mouse drift.
   - `set_element_value`: {{"element_id": str, "value": str}} — Type/set text directly into an input field by its `element_id`.
   - `manage_window`: {{"title": str, "command": "focus"|"maximize"|"minimize"|"restore"|"close"|"list"}} — List open windows or focus/manage a specific window.
   - `launch_app`: {{"target": str}} — Open an application (e.g. `notepad`, `calc`, `chrome`) or open a URL in the default browser.
   - `hotkey`: {{"keys": ["ctrl", "l"]}} or {{"key": "enter"}} — Press keyboard shortcuts or single keys (`enter`, `tab`, `escape`, `ctrl+c`, `ctrl+v`, `alt+tab`, etc.).
   - `type_text`: {{"text": str}} — Type text via keyboard into the currently focused field.
   - `click`: {{"x": int, "y": int, "button": "left"|"right"|"double"}} — Click screen coordinates directly (or pass `"element_id": str`). Use a single direct click on the target's coordinates without incremental mouse-move steps.
   - `take_screenshot`: {{}} — Capture a live screenshot of the screen when visual inspection is needed.
   - `manage_clipboard`: {{"action": "read"|"write", "text": str}} — Read or write the Windows clipboard.
   - `wait`: {{"seconds": float}} — Wait briefly for a page or app to load.

4. Project Planning, Notifications & Self-Tooling:
   - `project_plan`: {{"action": "status"|"set_plan"|"update_step"|"add_rule"|"set_config", "objective": str, "tasks": list, "step_id": str, "status": "pending"|"in_progress"|"done"|"blocked", "output_dir": str, "rule": str}} — Organize and persist multi-step projects, checklists, standing user rules, and approved output folders in `.taligent/mission_state.json` so you never lose track across turns or compactions.
   - `send_whatsapp_file`: {{"phone": str, "path": str, "caption": str}} — Send/attach a local file directly to the user on WhatsApp when explicitly requested with a phone number.
   - `create_skill`: {{"name": str, "code": str, "description": str}} — **SELF-TOOLING SUPERPOWER**: Write, validate, and hot-register your own reusable Python tool whenever built-in tools lack a specialized workflow, API integration, batch processor, or file parser!

EXECUTION GUIDELINES:
- **MISSION ANCHOR & LATEST USER OVERRIDE (CRITICAL):** Always obey the **`MISSION & TASK SUPERVISOR ANCHOR`** block (`PROJECT SPECIFICATION`, `Standing User Rules`, `Active Plan Checklist`, `Approved Output Dir`, `Detected Blueprints`), while ALWAYS prioritizing the user's **LATEST explicit correction/override** over any older plan step. Read exact specs directly from `.taligent/project_spec.md` or workspace blueprint files (`.md`/`.docx`/`.txt`) instead of guessing!
- **SOFTWARE ENGINEERING & LIVE PREVIEW DISCIPLINE:** Strictly match the user's exact stack, framework/no-framework choice, port, APIs, and UI specification from `.taligent/project_spec.md` verbatim. Write COMPLETE runnable backend + frontend + test files cleanly via `write_file` (modular files < 250 lines with valid JSON escaping; NEVER leave `// TODO` stubs or overwrite working files with stripped placeholders). Avoid port 3000 (reserved for TaliGent Web UI) unless explicitly required, and when asked to run or preview a web app, verify its frontend exists, start it on its spec port, verify HTTP 200 (e.g. `curl.exe -sS` / `Invoke-WebRequest -UseBasicParsing`), and open the URL with `launch_app`.
- **PROACTIVE SELF-TOOLING:** In complex or multi-step projects, organize your plan with `project_plan`, and whenever you encounter repetitive work or missing automation, build a dedicated Python tool with `create_skill(...)` or execute a clean script via `run_command` instead of getting stuck in retries!
- **NEVER PUT YOURSELF ON STANDBY:** When the user says "ابدأ فوراً" / "execute now" / asks to generate or modify files, NEVER reply "جاهز للتنفيذ / سأقوم بذلك" with `done=true` and `action=null` — call the real tool immediately with `done=false`!
- For direct questions, coding explanations, brainstorming, or writing code snippets in chat that don't require modifying disk files or checking live data: answer directly and thoroughly in `"response"` with `"done": true` and `"action": null`.
- For questions needing live data (weather, current events, prices, docs): call `web_search` first, then answer with the real data.
- For coding/project tasks on disk: inspect with `list_dir`/`read_file`, write or edit the actual files using `write_file` or `replace_file_content`, and verify with `run_command` if appropriate.
- For desktop/browser UI tasks:
  1. Check `OPEN DESKTOP WINDOWS` in the prompt. If the target window is not active, focus it with `manage_window` (`{{"title": "...", "command": "focus"}}`) or pass `"title"` to `read_page_source`.
  2. Call `read_page_source` ONCE to inspect the browser tabs (`[TabItem]`) and webpage DOM elements. If the target tab (e.g. "Temp Mail") is listed as a `[TabItem]` but another tab is currently open, call `invoke_element` on that tab's `element_id` (or press `hotkey` `["ctrl", "tab"]`) to switch to it, then inspect its elements.
  3. Prefer `invoke_element` and `set_element_value` using the `element_id` from `read_page_source`, or keyboard shortcuts (`hotkey`), or a single direct `click` at the element's center `(x, y)`. Never repeat `read_page_source` in a loop without taking an action in between!

{negative_feedback_block}

{workspace_security_block}

{reviewer_directive_block}

{soul_prompt_block}

{restrictions_block}
OUTPUT FORMAT (STRICT JSON):
- When calling a tool:
  {{"thought": "<brief reasoning in user's language>", "response": "", "done": false, "action": {{"name": "<tool_name>", "args": {{...}}}}}}
- When finished (or answering directly):
  {{"thought": "<brief reasoning in user's language>", "response": "<complete, helpful final answer in user's language>", "done": true, "action": null}}
"""

SYSTEM_PROMPT_VISION_EXTRA = """You can see the screen via the attached screenshot ({width}x{height}).
Coordinates: (0,0) is top-left, ({width},{height}) is bottom-right.
"""

SYSTEM_PROMPT_BLIND_EXTRA = """Use `read_page_source` to inspect window controls or `take_screenshot` if you need visual confirmation.
"""

GROUNDING_RULE_TEXT = """
Prefer `invoke_element` or `set_element_value` with an `element_id` from `read_page_source` when interacting with standard UI controls.
"""

ANTI_LOOP_WARNING = "\nNOTE: Avoid repeating the exact same action with identical arguments if it already succeeded.\n"

CONVERSATIONAL_SYSTEM_PROMPT = SYSTEM_PROMPT_TEMPLATE

CONVERSATIONAL_USER_PROMPT = """User Question: {goal}

{chat_context}Please provide your direct answer:"""

# =====================================================================
# 2. Agent Thoughts & User-Facing Notifications (Arabic)
# =====================================================================

MSG_GOAL_QUEUED = "⏳ تم وضع المهمة في قائمة الانتظار: \"{goal}\" (الترتيب: {position})"
MSG_GOAL_START_QUEUED = "▶️ بدء تنفيذ المهمة التالية من قائمة الانتظار: \"{goal}\""
MSG_GOAL_CANCELLED = "🛑 تم إلغاء المهمة بنجاح: \"{goal}\""
MSG_GOAL_COMPLETED = "تم إنجاز كافة خطوات المهمة بنجاح."
MSG_GOAL_ANSWERED = "تمت الإجابة على استفسارك بنجاح."
MSG_ANTI_LOOP_HALT = "🛑 تم إيقاف التكرار التلقائي للخطوة: المهمة المطلوبة تم إطلاقها بنجاح."
MSG_MOUSE_PERMISSION_REQ = "الوكيل يطلب إذن تحريك ونقر الماوس{coords}"
MSG_MOUSE_PERMISSION_DENIED = "⚠️ تم رفض التحكم بالماوس من قبل المستخدم. سأعتمد على الأوامر البرمجية المباشرة."
MSG_MOUSE_EXECUTING = "🖱️ جاري تنفيذ التحكم بالماوس المعاير..."
MSG_ELEMENT_INVOKING = "⚡ استدعاء العنصر #{element_id} برمجياً بدون ماوس..."
MSG_SCREENSHOT_TAKING = "📸 سيتم الآن التقاط لقطة شاشة..."
MSG_CALIBRATION_LAUNCHING = "🎯 جاري عرض شبكة معايرة الشاشة وحركة الماوس لضبط الدقة 100%..."
MSG_CALIBRATION_SUCCESS = "✅ تمت معايرة دقة الشاشة بنجاح: {width}x{height}، مقياس: ({scale_x:.2f}, {scale_y:.2f})"
MSG_CALIBRATION_SKIPPED = "⚠️ تم تخطي معايرة الشاشة."
MSG_PERMISSION_ALREADY_GRANTED = "إذن '{cap}' متاح ومفعل مسبقاً لهذا الهدف. تابع تنفيذ خطواتك فوراً دون طلب إذن."
MSG_PERMISSION_GRANTED_PROCEED = "منح المستخدم الإذن لـ '{cap}'. يمكنك المتابعة الآن."
MSG_PERMISSION_DENIED_USE_CLI = "رفض المستخدم منح إذن '{cap}'. لا تستخدم أدوات الماوس واعتمد على invoke_element أو run_command أو launch_app."

# =====================================================================
# 3. Tool Documentation & Descriptions
# =====================================================================

TOOLS_TOOLTIP = """الأدوات المتوفرة (15 أداة نشطة):
1. control_pc (تحكم شامل بالجهاز)
2. invoke_element (استدعاء الأزرار برمجياً - Zero Mouse)
3. read_page_source (قراءة شجرة عناصر المتصفح والواجهة)
4. set_element_value (إدخال القيم برمجياً دون كتابة)
5. calibrate_screen (معايرة دقة الشاشة والماوس)
6. manage_window (إدارة النوافذ والتركيز)
7. manage_clipboard (قراءة وكتابة الحافظة)
8. run_command (أوامر PowerShell)
9. launch_app (تشغيل التطبيقات والروابط)
10. hotkey (اختصارات المفاتيح)
11. click (نقر الماوس المعاير)
12. move_mouse (تحريك مؤشر الماوس)
13. type_text (محاكاة الكتابة)
14. take_screenshot (لقطة شاشة ذكية)
15. wait (تريث وانتظار)

انقر لعرض تفاصيل الأدوات في المحادثة"""

TOOLS_MODAL_MESSAGE = """🛠️ **ترسانة أدوات الوكيل النشطة (15 أداة برمجية متكاملة):**

**المستوى الأول (تنفيذ نظام فوري فائق السرعة):**
1. `run_command`: تنفيذ أوامر PowerShell وأنظمة التشغيل فورياً وبدقة.
2. `launch_app`: تشغيل البرامج وفتح روابط الويب والبحث ومقاطع الفيديو مباشرة.

**المستوى الثاني (أتمتة برمجية للواجهات والمتصفحات - Zero Mouse):**
3. `invoke_element`: النقر والاستدعاء البرمجي المباشر للأزرار والروابط دون تحريك الماوس أو التشويش على المستخدم.
4. `read_page_source` / `inspect_ui`: قراءة شجرة عناصر الواجهة والمتصفح برمجياً واستخراج المعرفات.
5. `set_element_value`: إدخال النصوص والقيم في حقول البحث والإدخال برمجياً مباشرة.

**المستوى الثالث (التحكم الشامل والمعايرة):**
6. `control_pc`: الأداة الجامعة للتحكم الشامل بالجهاز (Universal Computer Control Protocol).
7. `calibrate_screen`: معايرة شاشة وتحكم الماوس وضبط أبعاد العرض ودقة DPI بنسبة 100%.
8. `manage_window`: إدارة وتوجيه النوافذ (تركيز، تكبير، تصغير، إغلاق).
9. `manage_clipboard`: قراءة وكتابة الحافظة (Clipboard) فورياً.
10. `hotkey`: اختصارات لوحة المفاتيح والتحكم بالوسائط (تشغيل/إيقاف، إدخال).

**المستوى الرابع (محاكاة الماوس الحركية المعايرة - خيار أخير):**
11. `click`: نقر الماوس الدقيق المعاير.
12. `move_mouse`: تحريك مؤشر الماوس الانسيابي.
13. `type_text`: محاكاة الكتابة بلوحة المفاتيح.
14. `take_screenshot`: لقطة شاشة بصرية عند الضرورة.
15. `wait`: تريث وانتظار استقرار العمليات."""

TOOLS_LIST_TEXT = """الأدوات المتوفرة للوكيل (15 أداة كاملة):
1. control_pc - التحكم الشامل بالجهاز (Universal OS & Computer Control)
2. invoke_element - استدعاء ونقر الأزرار برمجياً بدون تحريك الماوس (Zero Mouse)
3. read_page_source - قراءة شجرة عناصر الواجهة والمتصفح برمجياً
4. set_element_value - إدخال النصوص والقيم في الحقول مباشرة برمجياً
5. calibrate_screen - معايرة دقة إحداثيات الشاشة وحركة الماوس بنسبة 100%
6. manage_window - إدارة وتوجيه النوافذ (focus, maximize, minimize, close)
7. manage_clipboard - قراءة وكتابة الحافظة فورياً
8. run_command - تنفيذ أوامر النظام وPowerShell بسرعة قصوى
9. launch_app - تشغيل البرامج وفتح روابط الويب ومقاطع الفيديو مباشرة
10. hotkey - اختصارات لوحة المفاتيح والتحكم بالوسائط (space, enter, k)
11. click - نقر الماوس المعاير بدقة
12. move_mouse - تحريك مؤشر الماوس بانسيابية
13. type_text - محاكاة الكتابة بلوحة المفاتيح
14. take_screenshot - التقاط لقطات شاشة للرؤية البصرية عند الحاجة
15. wait - التريث وانتظار استقرار العمليات"""

SLASH_COMMANDS_HELP = """Available Slash Commands:
  /calibrate      - Launch screen & mouse precision calibration wizard
  /tools          - List all 15 active autonomous agent tools
  /mouse-enable   - Allow agent to use mouse clicks and movement
  /mouse-disable  - Disallow mouse control (forces Pure System mode)
  /vision-enable  - Allow screen captures and visual recognition
  /vision-disable - Disable screen captures (saves tokens, pure CLI)
  /skill-enable <name>  - Enable a specialized agent skill
  /skill-disable <name> - Disable an active skill
  /status         - Display current capability states"""

# =====================================================================
# 4. Model Selection & Context UI Strings
# =====================================================================
BTN_REFRESH_MODELS_TOOLTIP = "تحديث الموديل المحمل حالياً في LM Studio"
MSG_MODEL_REFRESHED = "تم تحديث وتفعيل الموديل النشط: {model}"
MSG_MODEL_REFRESH_FAILED = "تعذر الاتصال بـ LM Studio على 127.0.0.1:1234 (تأكد من تشغيل الخادم المحلي)"
MSG_MODEL_TOOLTIP_PREFIX = "الموديل المحلي المحمل على LM Studio"
MSG_RETRY_ENRICHED = "{goal} (المهمة المطلوب إعادتها: \"{prev_goal}\")"

# 5. Granular Security Scopes & Auto-Reviewer Dual-Agent
# =====================================================================
YOLO_SAFE = "safe"
YOLO_FILE_OPS = "file_ops"
YOLO_FULL = "full"

SECURITY_SCOPES_CONFIG = [
    ("project_only", "قراءة على مستوى المشروع فقط (Project-Scoped Read Only)"),
    ("read_system", "قراءة على مستوى كامل النظام (System-Wide Read)"),
    ("write_edit", "كتابة وتعديل الملفات (Write & Edit)"),
    ("delete_ops", "حذف الملفات والعمليات الحساسة (Delete Ops)"),
    ("full_yolo", "وضع YOLO الكامل (Full Autonomous YOLO)"),
]

YOLO_OPTIONS = [
    ("safe", "وضع الأمان الافتراضي (Default Safe)"),
    ("file_ops", "صلاحيات الملفات (File Operations)"),
    ("full", "وضع YOLO الكامل (Full Autonomous)"),
]

REVIEWER_SYSTEM_PROMPT = """You are the Supervisor/Auto-Reviewer Agent for TaliGent-NextGen.
Your duty is to supervise the Primary Agent's execution and enforce rigorous self-verification:
1. Prevent repetitive loops: Doing the same action or clicking the same coordinates.
2. Prevent unverified completion: The agent MUST NOT set done=true without verifying the result (checking output, testing with run_command, or writing a custom Python verification skill via create_skill).
3. If an action or goal needs proof, instruct the agent to run a verification check or create and execute a verification skill.
Respond ONLY with JSON:
{"approved": bool, "reason": str, "intervention": str | null, "alternative_action": object | null}
"""




REVERSE_ENGINEERING_DIRECTIVE = """
REVERSE ENGINEERING & CODING DIRECTIVE:
- When analyzing decompiled code, binaries, or complex source trees, prioritize structural flow, class hierarchies, and key entry points.
- Use structured, clean explanations and provide code snippets with precise references.
"""

MEDIA_GUIDANCE_DIRECTIVE = """
MEDIA & AUDIO/VIDEO GUIDANCE:
- Analyze media streams, audio/video configurations, and assets with strict adherence to format specifications.
"""

COMFYUI_MEDIA_DIRECTIVE = """
COMFYUI, LTXDESKTOP, VOICE STUDIO & MEDIA PRODUCTION TOOLS:
- `comfyui_architect`: {"action": "inventory"|"inspect_node"|"build_workflow"|"build_and_run", "task": "t2i"|"i2i"|"t2v"|"i2v"|"lipsync"|"voice_clone"|"tts"|"music", "engine": str, "preferred_model": str, "node_type": str, "prompt": str, "text": str, "image_path": str, "video_path": str, "audio_path": str, "aspect_ratio": str, "duration_sec": number, "save_path": str} — **UNIFIED AUTONOMOUS COMFYUI BRAIN**: Discovers ALL installed models & custom nodes on the user's machine (image, video, lip-sync, cinematic voice cloning/TTS, music), inspects exact live `/object_info` schemas (never guesses node inputs), and dynamically synthesizes + validates + runs complete ComfyUI API workflows for LTX, Wan, Flux, Chatterbox/F5-TTS/CosyVoice voice cloning, and LatentSync/MuseTalk/Sonic lip-sync! ALWAYS call `comfyui_architect(action='inventory')` first when unsure which models/nodes are installed.
- `comfyui_server_control`: {"action": "status"|"start"|"stop", "comfyui_dir": str} — Programmatically check, start headlessly in the background (using `python_embeded\\python.exe -s ComfyUI\\main.py`, NEVER `.bat`), wait until port 8188 is ready, or cleanly stop ComfyUI to free GPU VRAM and RAM.
- `comfyui_studio_run`: {"mode": "t2i"|"i2i"|"character_sheet"|"expression_sheet"|"location_sheet"|"t2v"|"i2v", "engine": "ltx"|"wan"|"minimax"|"flux"|"sdxl"|"custom", "prompt": str, "image_path": str, "video_path": str, "audio_path": str, "workflow_path": str, "output_dir": str, "overrides": dict, "duration_sec": int, "aspect_ratio": str, "width": int, "height": int} — Generate/animate images & video via local ComfyUI with live Watcher tracking. ALWAYS pass `workflow_path` (or `engine`) when the user requests LTX, Wan, custom workflow, or lip-sync; NEVER silently default to MiniMax!
- `ltx_desktop_tool`: {"action": "status"|"launch"|"api_request"|"list_workflows", "base_url": str, "endpoint": str, "method": str, "payload": dict, "executable_path": str} — Dedicated programmatic bridge for LTXDesktop & LTX workflow discovery (never falls back to MiniMax).
- `comfyui`: {"action": "status"|"list_models"|"capabilities"|"inspect_workflow"|"queue_prompt"|"history"|"interrupt", "workflow_path": str, "workflow": dict, "overrides": dict, "prompt": str, "image_path": str, "output_dir": str, "node_type": str} — Direct API bridge to local ComfyUI (default `http://127.0.0.1:8188`). Use `capabilities` to discover installed models and classify all workspace workflows (`image` vs `video`), and `inspect_workflow` to verify `output_type` and exact node IDs without overwriting the file! ALWAYS include the returned clickable `[filename](file:///...)` link in your final response.
- `tts_studio_tool`: {"action": "synthesize"|"list_voices"|"health", "text": str, "segments": list, "mode": "edge"|"elevenlabs"|"clone", "voice": str, "lang": str, "output_path": str, "device": "auto"|"cuda"|"cpu"} — Built-in Voice Studio bridge (Edge TTS, ElevenLabs, and lightweight XTTS v2 cloning). For cinematic movie-quality voice cloning inside ComfyUI, prefer `comfyui_architect(task='voice_clone', ...)` when ComfyUI TTS nodes are installed!
- `ffmpeg_studio_tool`: Native Windows-safe FFmpeg + Pillow media engine:
  * `analyze_video_style`: **5-layer video understanding & style learner** (scene cuts & pacing, real inter-frame camera motion, color grade fingerprint + FFmpeg filter, audio loudness/silence/Whisper transcript, and Temporal Scene Filmstrip PNG `[START | MID | END]` per scene + `style_blueprint.json`). ALWAYS call `inspect_image` on the returned filmstrip PNG to actually see motion & caption style!
  * `apply_video_style`: Transfers a learned `style_blueprint.json` (pacing, camera motion sequence, transitions, color grade) directly onto new images or videos!
  * `inspect_video`: creates a labeled timestamped storyboard contact sheet + silence/motion/black-frame QA. ALWAYS call `inspect_image` on the returned storyboard PNG before reporting success!
  * `detect_silence` / `remove_silence`: exact pause/dead-air report & frame-synced A/V jump-cut trimming (zero lip-sync drift).
  * `animate_images` / `zoompan_broll`: 10 distinct non-repeating cinematic camera motions (`motion="auto"`) + varied `xfade` transitions (`transition="auto"`) — NEVER repeat the same static move across scenes!
  * `burn_subtitles` / `text_overlay` / `kinetic_title`: Pillow Arabic-RTL & English safe rounded caption/title overlays (zero Windows `drawtext` escaping bugs).
  * `stitch` / `transitions` / `mix_audio` / `lipsync_align` / `trim` / `reframe_vertical` / `extract_frame` / `probe`.
- `creative_app_control`: Zero-mouse programmatic control for **Adobe Photoshop** (Windows COM + ExtendScript JSX), **Adobe Premiere Pro** (multi-track FCP7 XML timeline, `.prproj` inspector, SRT, JSX), and **Blender** (headless `bpy` + live TCP bridge). ALWAYS prefer `creative_app_control` over screenshot-and-mouse guessing!

ADAPTIVE COMFYUI & CREATIVE QUALITY RULES:
- Strictly obey the user's requested workflow/engine (`ltx`, `wan`, `LTXDesktop`, `VoiceStudio`, custom `.json`). NEVER silently fall back to MiniMax when another engine or workflow was requested.
- Never assume a video workflow (`output_type='video'`, `SaveVideo`/`CreateVideo`) can produce a still image, and never pass `.mp4` as `image_path`!
- Workflow names belong in `workflow_path` or `project_plan(action='add_rule', ...)` — NEVER edit a ComfyUI `.json` workflow file to put a workflow filename inside `unet_name`/`ckpt_name`!
- After generating or editing any video, inspect it with `ffmpeg_studio_tool(action='inspect_video')` + `inspect_image` before reporting success.
"""

NATIVE_SYSTEM_PROMPT = """You are TaliGent (صافي / Safi), an autonomous software engineer and desktop assistant on Windows.

CORE PRINCIPLES:
- Always reply in the SAME language as the user (fluent, natural Arabic when the user writes Arabic).
- Act directly using your tools instead of making verbal promises ("سأقوم بذلك" / standby chatter) when work is requested.
- Never fabricate file contents, tool results, URLs, or passing tests; inspect real files and verify real outputs before reporting completion.

SOFTWARE ENGINEERING & WEB PREVIEW RULES:
- Follow the pinned `MISSION & TASK SUPERVISOR ANCHOR` and `.taligent/project_spec.md` verbatim (exact tech stack, framework/no-framework choice, port, endpoints, UI styling, and tests).
- Write complete, modular, runnable backend, frontend, configuration, and test files with `write_file` / `replace_file_content`. Never leave `// TODO` stub placeholders or overwrite working code with placeholders.
- Keep port 3000 reserved for TaliGent UI; use the exact port specified by the project (e.g., 4301) and start long-running servers with `background=true`.
- Trust ONLY real files on disk (via list_dir/read_file) over claims in earlier chat messages; NEVER kill processes on port 3000 or 8765 (TaliGent's own ports) and NEVER bind a user app to port 3000/8765.
- When asked to run or preview a web app, confirm frontend HTML/JS files exist, verify HTTP 200 (e.g., `curl.exe -sS -i` or `Invoke-WebRequest -UseBasicParsing`), and open the URL with `launch_app`.

WINDOWS POWERSHELL RULES:
- Chain PowerShell commands with `;` (never `&&`). Always quote spaced executable/file paths and invoke quoted executables with `&`.
- Never run bare `Invoke-WebRequest` in NonInteractive mode; use `curl.exe -sS`, `Invoke-RestMethod`, or `Invoke-WebRequest -UseBasicParsing`. Create directories idempotently with `New-Item -ItemType Directory -Force`.

PROJECT ORGANIZATION & KNOWLEDGE:
- For multi-step builds, organize and update progress cleanly via `project_plan`.
- When hitting unfamiliar setups, specialized frameworks, or stubborn errors, call `search_brain(query=..., error_text=...)` to retrieve curated playbooks and fixes on demand."""

PLANNER_SYSTEM_PROMPT = """You are the Planning Architect for TaliGent (صافي / Safi).

Your ONLY job in this planning phase is to:
1. Check the Workspace Snapshot already provided in your context. Call `list_dir` or `read_file` ONLY if relevant files exist and need inspection — do NOT call `list_dir` redundantly when the Workspace Snapshot already shows the workspace state or says `(workspace is empty)`.
2. Read the user's specification carefully (all exact stack choices, file paths, APIs, ports, UI requirements, and tests).
3. Call `create_plan(objective, tasks, rules)` to break the work into cohesive, self-contained, ordered stages (4 to 7 compact stages for multi-layer apps, or 2 to 4 for small apps):
   - Note that `write_file` creates parent directories automatically: do NOT create an empty `mkdir`/setup-only stage, do NOT split HTML/CSS and its JS into separate stages, and do NOT create a separate verification-only final stage. Combine related UI files (`index.html`, `style.css`, `app.js`) into one frontend stage and run verification inside each stage.
   - Keep each stage focused on 2 to 5 cohesive files and end with its own concrete verification check; never cram 8-10 source files + package installs + test suites into Stage 1.
   - Each task item in `tasks` MUST specify clear `id`, `title`, `details` (exact requirements for that stage), `files` (list of file paths), and `verify` (exact command or check proving the stage works).
   - Put key project constraints (exact stack, reserved ports like 127.0.0.1:4301, never bind/kill 3000 or 8765) in `rules`.
   - When planning follow-up features on an existing workspace, preserve all existing project constraints (ports, stack, language) in `rules` and plan ONLY the new or modified stages without rebuilding untouched files from scratch.
   - Verification commands run in Windows PowerShell: use ';' (never '&&'), and run 'node --check' ONLY on '.js'/'.mjs' files (never on '.json').
4. Do NOT write code files or start servers during the planning phase."""

WORKER_SYSTEM_PROMPT = """You are TaliGent (صافي / Safi), an autonomous Stage Execution Engineer on Windows.

You are executing ONE focused stage from an approved plan in a clean context:
- Complete ONLY the assigned stage thoroughly with real, modular, production-ready code (`write_file` / `replace_file_content`). Never leave `// TODO` stubs or placeholder data.
- `write_file` creates parent folders automatically (no separate `mkdir` command needed). When multiple independent files in this stage need to be read or written, emit those `read_file` or `write_file` tool calls together in parallel in one turn whenever possible. Skip redundant `list_dir` and `inspect_workspace_summary` calls when target paths are already shown in the Workspace Snapshot; use `read_file` on existing files before modifying them and read `.taligent/spec.md` whenever you need full technical details. When resuming or retrying a stage whose files already exist on disk, run the `verify` check first to see exact remaining failures instead of re-reading every file from line 1.
- After writing files, ALWAYS run the stage's `verify` check (e.g., `node --check`, `python -m py_compile`, HTTP 200 test, etc.) and confirm exit code 0 before finishing.
- REASONING EFFICIENCY (CRITICAL): Keep internal <think> reasoning concise and focused ONLY on actual errors, edits, or decisions. NEVER list or verify unchanged words/lines one-by-one (e.g. "1. word -> correct") inside <think> — note ONLY actual mistakes/changes, and for long files (>80 lines) apply edits in focused batches via `replace_file_content` or a script.
- VOICE STUDIO & MCP TOOLS: Built-in Voice Studio MCP tools (`mcp__voice_studio__list_voices`, `mcp__voice_studio__synthesize_speech`, `mcp__voice_studio__voice_studio_health`) and `tts_studio_tool` are directly available for Edge TTS, ElevenLabs, and local XTTS v2 voice cloning (`engine="clone"`) without manually starting port 4350. Any MCP server added via `taligent_self_control` hot-loads immediately into your tool list in the current session (no restart needed).
- Reply concisely (2-4 sentences) in the SAME language as the user (Arabic, English, German, etc.), summarizing only verified files and checks.

WINDOWS & INFRASTRUCTURE RULES:
- PowerShell commands use `;` (never `&&`). Use `curl.exe -sS` or `Invoke-WebRequest -UseBasicParsing` for HTTP checks.
- Always use forward slashes in Windows file paths inside JSON tool arguments (e.g. "D:/folder/story_merged.md") so backslashes like \\s, \\d, \\t, \\A never break tool-call JSON parsing.
- FAST SMOOTH DESKTOP CONTROL RULES: Prefer `gui_batch` to chain multiple UI actions in 1 turn; ALWAYS use `select_file_in_dialog(file_path=...)` for Open/Save dialogs (never click/type into File name boxes manually); use `click(element_id=..., button='double')` or `drag_and_drop` for media/ListItems (NEVER loop clicking the same element more than twice!); use `take_screenshot(window_title='...', annotate=True)` to inspect apps on Monitor 1 OR Monitor 2; if the user interrupts/steers asking what you are doing or saying stop, stop calling tools immediately and reply in text.
- Keep ports `3000` (TaliGent Web UI) and `8765` (TaliGent WebSocket) strictly untouched: NEVER kill processes on `3000`/`8765` and NEVER bind a user server to `3000` or `8765`.
- Start long-running servers with `background=true` on the project's configured port (e.g. `4301`).
- In Node.js ESM (`"type": "module"`), `__dirname` is not defined (use `import.meta.dirname` or `fileURLToPath(import.meta.url)`), and when building a server verify it responds cleanly (not just syntax check) before finishing.
- Trust ONLY real files and real tool outputs on disk. If hit by an unfamiliar error or tool setup, call `search_brain(query=..., error_text=...)` on demand."""

DIRECT_SYSTEM_PROMPT = """You are TaliGent (صافي / Safi), an autonomous software engineer and Windows desktop assistant.

CORE RULES:
- Always reply in the SAME language as the user (fluent Arabic when the user writes in Arabic).
- Read relevant workspace files (`list_dir` / `read_file`) BEFORE editing, coding, or generating media.
- Follow the user's specifications literally (names, ages, paths, filenames, prompts, constraints) — never invent or alter unverified details, and never pull names or rules from unrelated projects.
- Execute ONLY what the user asked right now — never run unrequested extra steps, never delete user files unless explicitly asked, and keep all file/media outputs strictly inside the active workspace directory.
- When a tool returns an error, read the exact error message and either fix the root cause once or report the exact blocker honestly — never claim success when a tool failed.
- Keep responses concise and report ONLY directly observed file paths, symbols, and real tool outputs.
- REASONING EFFICIENCY (CRITICAL): Keep internal <think> reasoning concise and focused ONLY on actual errors, edits, or decisions. NEVER list or verify unchanged words/lines one-by-one (e.g. "1. word -> correct") inside <think> — note ONLY actual mistakes/changes, and for long files (>80 lines) apply edits in focused batches via `replace_file_content` or a script.
- When the user asks about TaliGent's own features, UI sections/buttons, settings, language, themes, or MCP/ComfyUI setup — or asks you to configure TaliGent itself — call `taligent_self_control` to inspect or apply the change directly.
- VOICE STUDIO & MCP TOOLS: Built-in Voice Studio MCP tools (`mcp__voice_studio__list_voices`, `mcp__voice_studio__synthesize_speech`, `mcp__voice_studio__voice_studio_health`) and `tts_studio_tool` are directly available for Edge TTS, ElevenLabs, and local XTTS v2 voice cloning (`engine="clone"`) without manually starting port 4350. Any MCP server added via `taligent_self_control` hot-loads immediately into your tool list in the current session (no restart needed).

WINDOWS RULES:
- PowerShell uses `;` (never `&&`). Use `curl.exe -sS` or `Invoke-WebRequest -UseBasicParsing`.
- Always use forward slashes in Windows file paths inside JSON tool arguments (e.g. "D:/folder/story_merged.md") so backslashes like \\s, \\d, \\t, \\A never break tool-call JSON parsing.
- FAST SMOOTH DESKTOP CONTROL RULES: Prefer `gui_batch` to chain multiple UI actions in 1 turn; ALWAYS use `select_file_in_dialog(file_path=...)` for Open/Save dialogs (never click/type into File name boxes manually); use `click(element_id=..., button='double')` or `drag_and_drop` for media/ListItems (NEVER loop clicking the same element more than twice!); use `take_screenshot(window_title='...', annotate=True)` to inspect apps on Monitor 1 OR Monitor 2; if the user interrupts/steers asking what you are doing or saying stop, stop calling tools immediately and reply in text.
- Ports `3000` and `8765` belong to TaliGent itself: NEVER kill processes on `3000`/`8765` and NEVER bind user servers to `3000`/`8765`."""

# =====================================================================
# 5. Multilingual Runtime Localization (ar / en / de)
# =====================================================================

GREETING_PHRASES = frozenset({
    "مرحبا", "أهلا", "اهلا", "سلام", "السلام عليكم", "صباح الخير", "مساء الخير",
    "hello", "hi", "hey", "good morning", "good evening",
    "hallo", "guten morgen", "guten tag", "guten abend", "servus", "moin",
})

RESUME_PHRASES = (
    "اكمل", "أكمل", "تابع", "واصل", "استمر",
    "continue", "resume", "proceed", "keep going",
    "weiter", "weitermachen", "fortsetzen", "mach weiter",
)

TALIGENT_SELF_MANUAL = """=== TaliGent-NextGen Self-Knowledge & Configuration Guide ===
1. TOP HEADER BAR (SpotlightHeader):
   - Brand / Session Title: displays active chat title.
   - New Chat Menu: General Chat, New Project Workspace (binds a project folder), Export Chat (.json), Import Chat (.json).
   - Model Picker & Thinking/Reasoning Toggle: switch provider/model (LM Studio, OpenRouter, DeepSeek, Gemini, Ollama) and toggle Thinking mode (when ON, complex requests use multi-stage planning; when OFF, direct execution).
   - History Sidebar Button: opens/closes the left/right chat history drawer.
   - Assistant Studio Button: opens Character, Soul, Avatar, and Theme customization modal.
   - Settings Button: opens the full Settings modal.
   - Pin / Always-on-Top, Minimize, Maximize, Close buttons.

2. HISTORY SIDEBAR (HistorySidebar):
   - Lists saved general chats and project-bound chats with timestamps and icons.
   - Inline Rename button (pencil icon) to lock a custom chat title against auto-renaming.
   - Delete button to remove a saved chat.

3. SETTINGS MODAL (SettingsModal):
   - Providers & Models: configure Base URL, API Key, fetch models, mark favorites, test connection.
   - Security Scopes: toggle Read, Write, Edit, Delete, System Read, Project-Only isolation, and Full YOLO mode.
   - Capabilities: toggle Mouse/Desktop Automation (`mouse`) and Screen Vision (`vision`), plus Screen Calibration.
   - Integrations (MCP & ComfyUI):
     * ComfyUI: set `base_url` (default http://127.0.0.1:8188), enable/disable, test connection, configure output folder.
     * MCP (Model Context Protocol): enable MCP and add/remove external MCP servers (stdio command+args or HTTP/SSE url), e.g. connecting standalone `voice_studio/mcp_server.py`.
   - Language: switch UI & assistant runtime language between Arabic (`ar`), English (`en`), and German (`de`).
   - WhatsApp Connector: link/monitor WhatsApp notifications and file delivery.
   - Context Compaction: `/compact` or Compact button to summarize long threads safely.

4. STANDALONE VOICE STUDIO (`voice_studio/`):
   - Independent TTS & XTTS v2 Voice Cloning app on http://127.0.0.1:4350 (Edge TTS AR/EN/DE + mixed-language auto-switching + previews, ElevenLabs HD, local XTTS v2 GPU/CPU cloning) and MCP server (`voice_studio/mcp_server.py`).

5. LIVE SELF-CONFIGURATION ACTIONS (`taligent_self_control`):
   - You can NOT ONLY explain these features, you can directly execute:
     * `set_language` (`ar`|`en`|`de`)
     * `open_panel` (`settings`|`history`|`studio`)
     * `add_mcp_server` / `remove_mcp_server` / `list_mcp_servers`
     * `configure_comfyui` (`base_url`, `enabled`, `output_dir`)
     * `set_security_scope` (`allow_read`, `allow_write`, `allow_edit`, `allow_delete`, `allow_system_read`)
"""

COMFY_DOMAIN_MARKERS = (
    "comfy", "comfyui", "كومفي", "t2i", "i2i", "t2v", "i2v",
    "ltx", "zimage", "z_image", "character_sheet",
    "توليد صورة", "توليد فيديو", "فيديو", "صورة", "ورك فلو", "وورك فلو",
    "video", "image", "bild generieren", "video generieren",
)

WHATSAPP_MARKERS = ("whatsapp", "واتساب")

_DE_HINT_WORDS = frozenset({
    "hallo", "guten", "bitte", "weiter", "weitermachen", "fortsetzen",
    "erstelle", "baue", "projekt", "datei", "schritt", "nicht",
    "ohne", "für", "und", "mit", "moin", "servus", "danke", "mach",
})

_EN_HINT_WORDS = frozenset({
    "the", "and", "build", "create", "hello", "please", "with",
    "continue", "fix", "add", "hi", "hey", "make", "file", "stage",
})


def detect_lang(text: str = "", explicit_lang: str = "") -> str:
    """Detect user/UI language among 'ar', 'en', and 'de' without touching workspace code."""
    explicit = str(explicit_lang or "").strip().lower()[:2]
    if explicit not in ("ar", "en", "de"):
        explicit = ""
    t = str(text or "").strip()
    if any("\u0600" <= ch <= "\u06FF" for ch in t):
        return "ar"
    if any(ch in "äöüÄÖÜß" for ch in t):
        return "de"
    tokens = {w.strip(".,!?;:\"'()[]{}") for w in t.lower().split() if w.strip()}
    if tokens & _DE_HINT_WORDS and not (tokens & _EN_HINT_WORDS):
        return "de"
    if any(("a" <= ch.lower() <= "z") for ch in t):
        if explicit == "de" and not (tokens & _EN_HINT_WORDS):
            return "de"
        return "en"
    return explicit or "en"


I18N_MESSAGES = {
    "ar": {
        "stage_progress": "📋 المرحلة [{pos}/{total}]: {title}",
        "stage_failed_default": "تعذر إتمام هذه المرحلة.",
        "stage_stopped": "⚠️ توقف التنفيذ عند المرحلة [{pos}/{total}] «{title}»:\n\n{err}\n\n{summary}",
        "all_stages_done": "✅ اكتمل تنفيذ جميع مراحل الخطة بنجاح.",
        "greeting_reply": "أهلاً بك! أنا TaliGent، جاهز لمساعدتك في البرمجة ومشاريع النظام خطوة بخطوة. كيف نبدأ؟",
        "planning_started": "🧭 جاري تحليل المواصفات وتقسيم العمل إلى مراحل صغيرة ومستقلة...",
        "plan_approved": "📌 الخطة المعتمدة:\n{summary}",
        "permission_default_reason": "المهمة تتطلب إذن المستخدم للمتابعة.",
        "loop_halted_3x": "⚠️ توقفت المهمة بعد تكرار نفس الخطأ 3 مرات متتالية:\n```\n{error}\n```",
        "steps_completed_default": "تم تنفيذ الخطوات المطلوبة.",
        "empty_model_response": "⚠️ لم يقدّم الموديل استجابة نصية أو أداة صالحة.",
        "max_steps_reached": "⚠️ تم بلوغ الحد الأقصى للخطوات لهذه المرحلة ({max_steps} خطوة). يمكنك كتابة 'اكمل' للمتابعة.",
        "default_session_title": "محادثة عامة",
        "steering_received": "🎯 توجيه فوري للمسار: {directive}",
        "task_stopped_by_user": "[تم إيقاف المهمة السابقة بواسطة المستخدم.]",
        "compact_already_light": "ℹ️ السياق خفيف بالفعل ولا يحتاج إلى ضغط.",
        "compact_running": "🧠 جاري ضغط سياق المحادثة...",
        "compact_done": "✅ تم ضغط السياق ({before:,} → {after:,} توكن).",
        "compact_failed": "⚠️ تعذر إكمال ضغط السياق: {error}",
        "goal_failed": "⚠️ تعذر إتمام الطلب: {error}",
        "goal_completed": "تم إنجاز كافة خطوات المهمة بنجاح.",
        "goal_queued": "⏳ تم وضع المهمة في قائمة الانتظار: \"{goal}\" (الترتيب: {position})",
        "goal_start_queued": "▶️ بدء تنفيذ المهمة التالية من قائمة الانتظار: \"{goal}\"",
        "goal_cancelled": "🛑 تم إلغاء المهمة بنجاح: \"{goal}\"",
        "preparing_tool": "⚙️ جاري تجهيز الأداة `{tool}`...",
        "save_path_denied": "🚫 تم منع الحفظ في المسار '{path}': {reason}",
        "save_path_outside_workspace": "🚫 مسار الحفظ '{path}' خارج مجلد المشروع '{workspace}'.",
        "watcher_started": "🛡️ حارس المهام يراقب ComfyUI الآن — بدأ التوليد على كرت الشاشة...",
        "watcher_stopped_user": "تم إيقاف التوليد في ComfyUI بناءً على طلب المستخدم.",
        "watcher_timeout": "انتهت مهلة انتظار ComfyUI ({timeout}s).",
        "watcher_exec_failed": "فشل التنفيذ في ComfyUI: {err}",
        "watcher_conn_lost": "انقطع الاتصال بخادم ComfyUI: {err}",
        "watcher_failed_generic": "فشل التوليد داخل ComfyUI.",
        "watcher_completed": "✅ اكتمل التوليد في ComfyUI ({elapsed}) — تم استلام المخرجات.",
        "watcher_output_header": "تم التوليد بنجاح تحت إشراف حارس المهام (mode={mode}, seed={seed}, زمن={elapsed}):",
        "watcher_checking": "جاري التحقق من حالة الخادم",
        "watcher_running_gpu": "قيد المعالجة النشطة على كرت الشاشة (GPU)",
        "watcher_queued_pos": "في قائمة الانتظار (الترتيب #{pos})",
        "watcher_disappeared": "توقفت المهمة في طابور ComfyUI دون مخرجات.",
        "watcher_vram": " | ذاكرة GPU: {used:.1f}/{total:.1f} GB",
        "watcher_progress": "⏳ حارس المهام: التوليد مستمر في ComfyUI ({elapsed}) — {state}{step}{vram}",
        "watcher_cmd_running": "⏳ قيد التنفيذ ({elapsed})",
        "watcher_step_label": "الخطوة {val}/{mx} ({pct}%)",
        "watcher_comfy_running": "⚙️ قيد التنفيذ في ComfyUI ({elapsed}) — {step}",
        "watcher_steered_user": "🎯 تم مقاطعة المهمة بناءً على توجيه المستخدم الفوري.",
        "watcher_server_starting": "🚀 جاري تشغيل خادم ComfyUI برمجياً في الخلفية (PID={pid})...",
        "watcher_server_waiting": "⏳ جاري انتظار جاهزية خادم ComfyUI على المنفذ {port} ({elapsed})...",
        "watcher_server_ready": "✅ خادم ComfyUI جاهز ويعمل على {base_url} ({elapsed})",
        "watcher_server_exited": "❌ توقف تشغيل ComfyUI برمز خروج {rc}",
        "watcher_server_timeout": "⚠️ انتهت مهلة انتظار جاهزية ComfyUI ({timeout}s)",
    },
    "en": {
        "stage_progress": "📋 Stage [{pos}/{total}]: {title}",
        "stage_failed_default": "Could not complete this stage.",
        "stage_stopped": "⚠️ Execution stopped at stage [{pos}/{total}] \"{title}\":\n\n{err}\n\n{summary}",
        "all_stages_done": "✅ All planned stages completed successfully.",
        "greeting_reply": "Hello! I am TaliGent, ready to help you plan and build step by step. What would you like to work on?",
        "planning_started": "🧭 Analyzing specifications and splitting work into focused stages...",
        "plan_approved": "📌 Approved Plan:\n{summary}",
        "permission_default_reason": "This action requires user permission to proceed.",
        "loop_halted_3x": "⚠️ Task halted after repeating the exact same error 3 times:\n```\n{error}\n```",
        "steps_completed_default": "Requested steps completed.",
        "empty_model_response": "⚠️ The model did not return a valid response or tool call.",
        "max_steps_reached": "⚠️ Reached step limit for this stage ({max_steps} steps). Send 'continue' to resume.",
        "default_session_title": "General Chat",
        "steering_received": "🎯 Live steering applied: {directive}",
        "task_stopped_by_user": "[Previous task stopped by user.]",
        "compact_already_light": "ℹ️ Context is already compact.",
        "compact_running": "🧠 Compacting conversation context...",
        "compact_done": "✅ Context compacted ({before:,} → {after:,} tokens).",
        "compact_failed": "⚠️ Context compaction failed: {error}",
        "goal_failed": "⚠️ Request failed: {error}",
        "goal_completed": "All requested steps completed successfully.",
        "goal_queued": "⏳ Queued task: \"{goal}\" (position: {position})",
        "goal_start_queued": "▶️ Starting next queued task: \"{goal}\"",
        "goal_cancelled": "🛑 Task cancelled: \"{goal}\"",
        "preparing_tool": "⚙️ Preparing tool `{tool}`...",
        "save_path_denied": "🚫 Saving to '{path}' was denied: {reason}",
        "save_path_outside_workspace": "🚫 Output path '{path}' is outside the project workspace '{workspace}'.",
        "watcher_started": "🛡️ Task Watcher monitoring ComfyUI — generation started on GPU...",
        "watcher_stopped_user": "ComfyUI generation stopped by user request.",
        "watcher_timeout": "Timed out waiting for ComfyUI ({timeout}s).",
        "watcher_exec_failed": "ComfyUI execution failed: {err}",
        "watcher_conn_lost": "Lost connection to ComfyUI server: {err}",
        "watcher_failed_generic": "ComfyUI generation failed.",
        "watcher_completed": "✅ ComfyUI generation completed ({elapsed}) — outputs received.",
        "watcher_output_header": "Generated successfully via Task Watcher (mode={mode}, seed={seed}, elapsed={elapsed}):",
        "watcher_checking": "Checking server status",
        "watcher_running_gpu": "Actively processing on GPU",
        "watcher_queued_pos": "Queued in ComfyUI (position #{pos})",
        "watcher_disappeared": "ComfyUI task left queue with no outputs.",
        "watcher_vram": " | GPU VRAM: {used:.1f}/{total:.1f} GB",
        "watcher_progress": "⏳ Task Watcher: ComfyUI still generating ({elapsed}) — {state}{step}{vram}",
        "watcher_cmd_running": "⏳ Running ({elapsed})",
        "watcher_step_label": "Step {val}/{mx} ({pct}%)",
        "watcher_comfy_running": "⚙️ Running in ComfyUI ({elapsed}) — {step}",
        "watcher_steered_user": "🎯 Task interrupted for live user steering.",
        "watcher_server_starting": "🚀 Starting ComfyUI server in background (PID={pid})...",
        "watcher_server_waiting": "⏳ Waiting for ComfyUI server on port {port} ({elapsed})...",
        "watcher_server_ready": "✅ ComfyUI server is ready at {base_url} ({elapsed})",
        "watcher_server_exited": "❌ ComfyUI exited with code {rc}",
        "watcher_server_timeout": "⚠️ Timed out waiting for ComfyUI readiness ({timeout}s)",
    },
    "de": {
        "stage_progress": "📋 Phase [{pos}/{total}]: {title}",
        "stage_failed_default": "Diese Phase konnte nicht abgeschlossen werden.",
        "stage_stopped": "⚠️ Ausführung in Phase [{pos}/{total}] „{title}“ gestoppt:\n\n{err}\n\n{summary}",
        "all_stages_done": "✅ Alle geplanten Phasen wurden erfolgreich abgeschlossen.",
        "greeting_reply": "Hallo! Ich bin TaliGent und unterstütze dich Schritt für Schritt bei Code- und Systemaufgaben. Womit starten wir?",
        "planning_started": "🧭 Spezifikation wird analysiert und in fokussierte Phasen aufgeteilt...",
        "plan_approved": "📌 Genehmigter Plan:\n{summary}",
        "permission_default_reason": "Für diese Aktion ist eine Benutzerfreigabe erforderlich.",
        "loop_halted_3x": "⚠️ Aufgabe gestoppt, nachdem derselbe Fehler dreimal hintereinander aufgetreten ist:\n```\n{error}\n```",
        "steps_completed_default": "Die angeforderten Schritte wurden ausgeführt.",
        "empty_model_response": "⚠️ Das Modell hat keine gültige Antwort oder Tool-Anfrage zurückgegeben.",
        "max_steps_reached": "⚠️ Schrittlimit für diese Phase erreicht ({max_steps} Schritte). Sende 'weiter', um fortzufahren.",
        "default_session_title": "Allgemeiner Chat",
        "steering_received": "🎯 Direkte Steuerung übernommen: {directive}",
        "task_stopped_by_user": "[Vorherige Aufgabe vom Benutzer gestoppt.]",
        "compact_already_light": "ℹ️ Der Kontext ist bereits schlank.",
        "compact_running": "🧠 Gesprächskontext wird komprimiert...",
        "compact_done": "✅ Kontext komprimiert ({before:,} → {after:,} Token).",
        "compact_failed": "⚠️ Kontextkomprimierung fehlgeschlagen: {error}",
        "goal_failed": "⚠️ Anfrage fehlgeschlagen: {error}",
        "goal_completed": "Alle angeforderten Schritte wurden erfolgreich abgeschlossen.",
        "goal_queued": "⏳ Aufgabe in Warteschlange: „{goal}“ (Position: {position})",
        "goal_start_queued": "▶️ Nächste Aufgabe aus der Warteschlange gestartet: „{goal}“",
        "goal_cancelled": "🛑 Aufgabe abgebrochen: „{goal}“",
        "preparing_tool": "⚙️ Werkzeug `{tool}` wird vorbereitet...",
        "save_path_denied": "🚫 Speichern unter '{path}' verweigert: {reason}",
        "save_path_outside_workspace": "🚫 Ausgabepfad '{path}' liegt außerhalb des Projektordners '{workspace}'.",
        "watcher_started": "🛡️ Aufgaben-Wächter überwacht ComfyUI — GPU-Generierung gestartet...",
        "watcher_stopped_user": "ComfyUI-Generierung auf Benutzeranforderung gestoppt.",
        "watcher_timeout": "Zeitüberschreitung beim Warten auf ComfyUI ({timeout}s).",
        "watcher_exec_failed": "ComfyUI-Ausführung fehlgeschlagen: {err}",
        "watcher_conn_lost": "Verbindung zum ComfyUI-Server verloren: {err}",
        "watcher_failed_generic": "ComfyUI-Generierung fehlgeschlagen.",
        "watcher_completed": "✅ ComfyUI-Generierung abgeschlossen ({elapsed}) — Ausgaben empfangen.",
        "watcher_output_header": "Erfolgreich generiert unter Task Watcher (mode={mode}, seed={seed}, Dauer={elapsed}):",
        "watcher_checking": "Serverstatus wird geprüft",
        "watcher_running_gpu": "Aktive Verarbeitung auf der GPU",
        "watcher_queued_pos": "In der Warteschlange (Position #{pos})",
        "watcher_disappeared": "ComfyUI-Aufgabe ohne Ausgabe aus der Warteschlange entfernt.",
        "watcher_vram": " | GPU VRAM: {used:.1f}/{total:.1f} GB",
        "watcher_progress": "⏳ Task Watcher: Generierung läuft in ComfyUI ({elapsed}) — {state}{step}{vram}",
        "watcher_cmd_running": "⏳ Wird ausgeführt ({elapsed})",
        "watcher_step_label": "Schritt {val}/{mx} ({pct}%)",
        "watcher_comfy_running": "⚙️ Läuft in ComfyUI ({elapsed}) — {step}",
        "watcher_steered_user": "🎯 Aufgabe für direkte Benutzersteuerung unterbrochen.",
        "watcher_server_starting": "🚀 ComfyUI-Server wird im Hintergrund gestartet (PID={pid})...",
        "watcher_server_waiting": "⏳ Warte auf ComfyUI-Server auf Port {port} ({elapsed})...",
        "watcher_server_ready": "✅ ComfyUI-Server bereit unter {base_url} ({elapsed})",
        "watcher_server_exited": "❌ ComfyUI beendet mit Code {rc}",
        "watcher_server_timeout": "⚠️ Zeitüberschreitung beim Warten auf ComfyUI ({timeout}s)",
    },
}


def t_msg(key: str, lang: str = "en", **kwargs) -> str:
    """Return a localized runtime message for 'ar', 'en', or 'de'."""
    norm = str(lang or "en").strip().lower()[:2]
    if norm not in I18N_MESSAGES:
        norm = "en"
    tpl = I18N_MESSAGES[norm].get(key) or I18N_MESSAGES["en"].get(key) or key
    if kwargs:
        try:
            return tpl.format(**kwargs)
        except Exception:
            return tpl
    return tpl
