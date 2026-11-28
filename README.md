# 🌟 TaliGent NextGen — الدليل الهندسي الشامل والتوثيق المرجعي الكامل
> **النظام السيبراني المستقل للتحكم بالحاسوب، أتمتة المهام، الذكاء الاصطناعي متعدد المزودين، التطور الذاتي للأدوات، والمساعد الرقمي التفاعلي.**  
> **الإصدار المعماري:** NextGen 2027 (Pure Web UI & Electron Overlay Engine)  
> **المطور والمهندس:** SAFI (Safwan Al Najjar)

---

## 📑 فهرس المحتويات الشامل
1. [المعمارية العامة وفلسفة التصميم المفصول](#1-المعمارية-العامة-وفلسفة-التصميم-المفصول)
2. [المخططات الهندسية وسير البيانات (Flowcharts & Architecture)](#2-المخططات-الهندسية-وسير-البيانات)
3. [دليل شجرة الملفات والمكونات البرمجية بالتفصيل](#3-دليل-شجرة-الملفات-والمكونات-البرمجية-بالتفصيل)
4. [كتالوج مزودات الذكاء الاصطناعي (AI Providers & Models Catalog)](#4-كتالوج-مزودات-الذكاء-الاصطناعي)
5. [قدرات المساعد وصلاحيات الأمان الحبيبية (Capabilities & Security Scopes)](#5-قدرات-المساعد-وصلاحيات-الأمان-الحبيبية)
6. [محرك التطور الذاتي للأدوات والمهارات (Self-Evolving Skill Engine)](#6-محرك-التطور-الذاتي-للأدوات-والمهارات)
7. [سجل الأدوات الـ 15 المدمجة وآلية تنفيذها (ToolRegistry & Execution)](#7-سجل-الأدوات-الـ-15-المدمجة-وآلية-تنفيذها)
8. [بروتوكول الناقل المركزي والرسائل (Bus Protocol & WebSocket Messages)](#8-بروتوكول-الناقل-المركزي-والرسائل)
9. [محرك اتخاذ القرار وحلقة التنفيذ الذاتية (CoreEngine & ReAct Loop)](#9-محرك-اتخاذ-القرار-وحلقة-التنفيذ-الذاتية)
10. [منظومة الصوت الثلاثية واستنساخ البصمة محلياً (Voice Engines & XTTS-v2)](#10-منظومة-الصوت-الثلاثية-واستنساخ-البصمة-محليا)
11. [موصل واتساب والوسائط الذكية (WhatsApp Bot & Connector Bridge)](#11-موصل-واتساب-والوسائط-الذكية)
12. [تخصيص الواجهة: الثيمات، الألوان، الشخصيات، والأرواح (Customization Matrix)](#12-تخصيص-الواجهة-الثيمات-الألوان-الشخصيات-والأرواح)
13. [معالج التشغيل التفاعلي متعدد اللغات (Interactive Desktop Launcher)](#13-معالج-التشغيل-التفاعلي-متعدد-اللغات)
14. [مصفوفة مسارات الحفظ، التخزين، والإعدادات (Paths & Storage Matrix)](#14-مصفوفة-مسارات-الحفظ-التخزين-والإعدادات)
15. [دليل الصيانة وحل المشاكل الشائعة (Troubleshooting & Maintenance)](#15-دليل-الصيانة-وحل-المشاكل-الشائعة)

---

## 1. المعمارية العامة وفلسفة التصميم المفصول

يعتمد **TaliGent NextGen** على معمارية معاصرة مفصولة كلياً (**Decoupled Architecture**):
1. **الطرف الخلفي المستقل (Headless Python Backend):** خادم بايثون غير متزامن فائق الكفاءة يعمل عبر `asyncio`، يدير حلقة اتخاذ القرار، رؤية الحاسوب، تنفيذ الأوامر، استنساخ الصوت، وربط الواتساب، ويبث كافة الأحداث عبر **WebSocket Bus** على المنفذ `8765`.
2. **الطرف الأمامي السريع (React Web UI + Electron Overlays):** واجهة ويب مبنية بـ React 18 و Vite على المنفذ `3000` تمتاز بخفة مطلقة، وتعمل إما كواجهة ويب عادية أو كنوافذ سطح مكتب شفافة بنظام **Windows 7 Aero Glassmorphism** عبر غلاف Electron خفيف يدير شخصية المساعد العائمة (`Droplet`) ونافذة الأوامر السريعة (`Spotlight`).

> [!NOTE]
> تم إلغاء واجهات بايثون المكتبية الثقيلة (PyQt6 / Tkinter) لضمان سرعة فائقة في المعالجة وانعدام أي تجميد للنظام وتقليص استهلاك الذاكرة (RAM & CPU).

---

## 2. المخططات الهندسية وسير البيانات

### أ. مخطط تدفق الاتصال بين مكونات النظام
```mermaid
graph TD
    User["👤 المستخدم"] -->|أوامر صوتية / كتابية| WebUI["💻 واجهة الويب (React / Vite: 3000)"]
    User -->|رسائل واتساب / فويسات| WA_Bridge["📱 جسر Baileys Node.js"]

    subgraph Frontend["الطرف الأمامي وسطح المكتب"]
        WebUI <--> Electron["🖥️ غلاف Electron (Droplet + Spotlight)"]
        WebUI <--> Socket["⚡ useTaliGentSocket.js (WebSocket Client)"]
    end

    subgraph Backend["الخادم الخلفي المستقل (headless_server.py: 8765)"]
        Socket <-->|JSON Messages ws://127.0.0.1:8765| Bus["🔌 Core Bus (core/bus.py)"]
        WA_Bridge <-->|IPC Process Pipe| WAManager["📲 WhatsApp Manager"]
        WAManager <--> Bus
        Bus <--> Engine["🧠 المحرك المستقل (CoreEngine)"]
        Engine <--> Vision["👁️ نظام الرؤية وتحليل الشاشة (SafiGrid)"]
        Engine <--> ToolReg["🛠️ سجل الأدوات (ToolRegistry)"]
        ToolReg <--> SkillEng["🧬 محرك التطور الذاتي (SkillManager)"]
        Engine <--> LLMClient["🤖 عميل الذكاء الاصطناعي (LLM Client)"]
        WAManager <--> XTTS["🎙️ بيئة استنساخ الصوت (voices_env / XTTS-v2)"]
    end

    subgraph AI_Providers["🌐 مزودات الذكاء الاصطناعي الخارجية والمحلية"]
        LLMClient <--> LMStudio["LM Studio (127.0.0.1:1234)"]
        LLMClient <--> Ollama["Ollama (127.0.0.1:11434)"]
        LLMClient <--> Gemini["Google Gemini API"]
        LLMClient <--> OpenAI["OpenAI API"]
        LLMClient <--> Claude["Anthropic Claude API"]
        LLMClient <--> OpenRouter["OpenRouter / DeepSeek / Groq"]
    end
```

### ب. خوارزمية حلقة اتخاذ القرار والتطور الذاتي
```mermaid
flowchart TD
    NewGoal["استلام الهدف الجديد (New Goal)"] --> InspectScreen["📸 تحليل الشاشة واستخراج شجرة العناصر (SafiGrid)"]
    InspectScreen --> BuildCtx["تجميع السياق: الهدف + العناصر + الأدوات المتاحة + التفكير"]
    BuildCtx --> CallLLM["إرسال الطلب إلى مزود الذكاء الاصطناعي المختار"]
    CallLLM --> Parse["استخراج التفكير (Thought) والأداة المطلوبة (Action)"]
    Parse --> CheckNeedSkill{"هل يحتاج لأداة غير موجودة؟"}
    CheckNeedSkill -- نعم --> SelfEvolve["🧬 كتابة أداة Python جديدة فوراً وفحص صحتها (create_skill)"]
    SelfEvolve --> RegisterNew["تسجيل الأداة ديناميكياً في الذاكرة دون إعادة تشغيل"]
    RegisterNew --> ExecuteTool
    CheckNeedSkill -- لا --> CheckPerm{"فحص صلاحيات الأمان الحبيبية"}
    CheckPerm -- يتطلب موافقة --> PromptPerm["طلب إذن المستخدم عبر الواجهة"]
    PromptPerm --> ExecuteTool["تنفيذ الأداة المحددة (Tool Execution)"]
    CheckPerm -- موافقة مسبقة/YOLO --> ExecuteTool
    ExecuteTool --> Obs["تسجيل نتيجة التنفيذ (Observation)"]
    Obs --> Done{"هل تحقق الهدف كاملاً؟"}
    Done -- لا --> InspectScreen
    Done -- نعم --> Finish["🎯 إشعار المستخدم باكتمال الهدف بنجاح"]
```

---

## 3. دليل شجرة الملفات والمكونات البرمجية بالتفصيل

```
TaliGent-NextGen/
├── run_desktop.bat                  # مشغل سطح المكتب التفاعلي متعدد اللغات (EN, DE, AR)
├── run_desktop.py                   # سكريبت إطلاق وفحص العمليات والمنافذ
├── headless_server.py               # الخادم الخلفي الشامل للـ Bus ومحرك الـ Engine
├── README.md                        # هذا الملف المرجعي الشامل
├── config/
│   └── default.yaml                 # إعدادات النظام الافتراضية، المنافذ، والموديل
├── core/                            # قلب النظام والمحركات الأساسية
│   ├── engine.py                    # محرك التفكير والتنفيذ الذاتي ReAct
│   ├── bus.py                       # خادم الناقل المركزي WebSocket وموزع الرسائل
│   ├── capabilities.py              # مدير الصلاحيات الحبيبية، المهارات، وعزل المجلدات
│   ├── tools.py                     # سجل الأدوات (15 أداة إنتاجية) والتنفيذ
│   ├── llm_client.py                # عميل المزودات والتواصل مع الـ LLMs وحساب السياق
│   ├── vision.py                    # معالجة الرؤية الحاسوبية والتقاط الشاشة
│   ├── ui_automation.py             # التحكم البرمجي بالعناصر دون فأرة (Zero Mouse)
│   ├── calibration.py               # نظام معايرة دقة الشاشة والفأرة
│   ├── sessions.py                  # إدارة وتخزين الجلسات التاريخية
│   └── state.py                     # إدارة حالة المحرك وأقفال التجميد
├── tools/                           # أدوات التحكم بالعتاد والأنظمة والمهارات
│   ├── pc_control.py                # الماستر الشامل للتحكم بالحاسوب ونظام التشغيل
│   ├── mouse.py                     # محاكي حركة ونقر الفأرة الدقيق
│   ├── keyboard.py                  # محاكي كتابة واختصارات لوحة المفاتيح
│   ├── window_manager.py            # إدارة النوافذ (تركيز، تكبير، تصغير، إغلاق)
│   ├── clipboard_manager.py         # قراءة وتعديل الحافظة
│   └── skill_creator.py             # محرك التطور الذاتي وكتابة الأدوات ديناميكياً
├── connectors/                      # منصات الاتصال والتواصل الخارجي
│   └── whatsapp/
│       ├── whatsapp_manager.py      # مدير واتساب والوسائط وتوليد الصوتيات الذكية
│       ├── whatsapp_connector.py    # مشغل جسر Node.js ومعالجة الرسائل
│       └── bridge/                  # جسر بروتوكول واتساب المبني بـ Baileys
│           ├── bridge.mjs           # وسيط الاتصال المباشر وتوليد QR
│           └── package.json         # مكتبات جسر واتساب
├── data/                            # مجلد التخزين الدائم والبيئات الخاصة
│   ├── connectors_config.json       # إعدادات موصل واتساب والأصوات
│   ├── tools_config.json            # إعدادات الأدوات المعطلة والمفعلة
│   ├── edge_voices.json             # قاعدة بيانات أصوات Edge-TTS (89 صوتاً)
│   ├── elevenlabs_voices.json       # كاش أصوات حساب ElevenLabs
│   ├── custom_skills/               # مجلد الأدوات والمهارات المطورة ذاتياً
│   │   └── skills_manifest.json     # سجل المهارات الذاتية النشطة
│   ├── voices/                      # عينات البصمة الصوتية المحفوظة (.wav)
│   └── voices_env/                  # بيئة بايثون المعزولة لنموذج XTTS-v2
│       ├── clone_voice.py           # مولد استنساخ الصوت العصبي المحلي
│       └── models/xtts_v2/          # أوزان ونموذج Coqui XTTS-v2 المحلي
└── web_ui/                          # واجهة الويب التفاعلية الحديثة
    ├── package.json                 # حزم واعتماديات الواجهة
    ├── vite.config.js               # إعدادات مجمع Vite
    ├── electron/                    # غلاف تشغيل نوافذ إلكترون الشفافة
    │   ├── main.cjs                 # إدارة النوافذ، الإغلاق النظيف، وإنهاء السيرفرات
    │   └── preload.cjs              # جسر الأمان بين الويب وإلكترون
    └── src/
        ├── App.jsx                  # المكون الجذري وإدارة النوافذ والحالات
        ├── hooks/
        │   └── useTaliGentSocket.js # هوك الاتصال بـ WebSocket وإدارة التزامن
        ├── context/
        │   └── ThemeContext.jsx     # نظام الثيمات، ألوان الزجاج، والتخصيص
        ├── constants/
        │   ├── characters.js        # أرواح وشخصيات المساعد الرقمي (Droplet Souls)
        │   └── config.js            # ثوابت المزودين والإعدادات الافتراضية
        └── components/              # مكونات الواجهة الموديلية
            ├── SpotlightChatWindow.jsx    # نافذة المحادثة الذكية الرئيسية
            ├── DropletDesktopView.jsx     # الشخصية العائمة التفاعلية الشفافة
            ├── SettingsModal.jsx          # نافذة الإعدادات الشاملة والمزودين
            └── WhatsAppSettingsSection.jsx# قسم إدارة وضبط واتساب ومحركات الصوت
```

---

## 4. كتالوج مزودات الذكاء الاصطناعي (AI Providers Catalog)

تم بناء عميل الـ LLM ليدعم بروتوكول OpenAI Compatible قياسياً، مما يتيح التبديل اللحظي بين 14 مزوداً محلياً وسحابياً دون إعادة تشغيل:

| اسم المزود في النظام | الرابط الافتراضي (Base URL) | الموديل الافتراضي | الموديلات المدعومة المشهورة | نوع المفتاح |
| :--- | :--- | :--- | :--- | :--- |
| **LM Studio Local** | `http://127.0.0.1:1234/v1` | `qwen3.5-27b-claude-4.6-opus` | Qwen 2.5 Coder, DeepSeek-R1 Distill | اختياري (محلي) |
| **Ollama Local** | `http://11434/v1` (127.0.0.1) | `qwen2.5-coder:32b` | Llama 3.3 70B, DeepSeek-R1 14B | اختياري (محلي) |
| **Google Gemini** | `...generativelanguage.../openai`| `gemini-2.5-pro` | gemini-2.5-flash, gemini-2.0-flash-exp | `AIzaSy...` |
| **OpenAI** | `https://api.openai.com/v1` | `gpt-4o` | gpt-4o-mini, o3-mini, o1 | `sk-...` |
| **Anthropic (Claude)**| `https://api.anthropic.com/v1` | `claude-sonnet-4` | claude-3-7-sonnet, claude-3-5-haiku | `sk-ant-...` |
| **DeepSeek** | `https://api.deepseek.com/v1` | `deepseek-chat` | deepseek-reasoner (R1) | `sk-...` |
| **Alibaba Qwen** | `...dashscope-intl.../v1` | `qwen-max` | qwen-plus, qwen2.5-coder-32b | `sk-...` |
| **OpenRouter** | `https://openrouter.ai/api/v1`| `anthropic/claude-3.7-sonnet` | بوابة جامعة لكافة الموديلات العالمية | `sk-or-...` |
| **Groq** | `https://api.groq.com/openai/v1`| `llama-3.3-70b-versatile` | deepseek-r1-distill-llama-70b | `gsk_...` |
| **Mistral AI** | `https://api.mistral.ai/v1` | `mistral-large-latest` | codestral-latest, ministral-8b | `...` |
| **xAI (Grok)** | `https://api.x.ai/v1` | `grok-3` | grok-3-mini, grok-2-vision | `xai-...` |
| **OpenCode Zen** | `https://opencode.ai/zen/v1` | `claude-sonnet-4` | claude-sonnet-4, gpt-4.1 | `...` |
| **OmniRoute Gateway** | `http://localhost:20128/v1` | `auto` | توجيه ذكي بين الخوادم | اختياري |
| **Z.ai (Zhipu GLM)** | `https://api.z.ai/api/paas/v4`| `glm-4.5` | glm-4.5, glm-4.5-air | `...` |

### دعم التفكير والاستدلال التدريجي (Reasoning & Effort):
يدعم النظام تفعيل أو تعطيل التفكير في الموديلات الحديثة مع تحديد درجة الجهد (`effort`): `low`، `medium`، أو `high` من خلال واجهة المستخدم مباشرة، وتُمرر تلقائياً في جسم الطلب (`reasoning_effort`).

---

## 5. قدرات المساعد وصلاحيات الأمان الحبيبية

- **الملف المسؤول:** [core/capabilities.py](core/capabilities.py)
- **فلسفة الأمان:** حماية بيانات المستخدم ونظامه من أي تصرف عشوائي مع إمكانية منح الصلاحيات بدقة متناهية:

### أ. نطاقات الأمان الحبيبية (Granular Security Scopes):
1. **عزل المجلد (Workspace Root Isolation):** حصر عمليات القراءة والكتابة فقط داخل مجلد المشروع المفتوح وتجاهل باقي أقراص النظام.
2. **`allow_system_read` (قراءة ملفات النظام):** السماح بقراءة الملفات خارج مجلد المشروع.
3. **`allow_write` (إنشاء ملفات جديدة):** السماح بإنشاء ملفات جديدة في مسار العمل تلقائياً.
4. **`allow_edit` (تعديل الملفات الحالية):** السماح بتعديل وحقن الأكواد داخل الملفات القائمة.
5. **`allow_delete` (حذف الملفات والعمليات المدمرة):** معطل افتراضياً لمنع أي حذف غير مقصود للملفات، ويتطلب تأكيداً يدوياً من المستخدم عبر نافذة الموافقة.
6. **`full_yolo` (النمط المستقل الكامل):** تخطي جميع نوافذ طلب الإذن والموافقة الفورية على كافة الإجراءات.

### ب. القدرات التفاعلية (Interactive Capabilities):
- **التحكم بالفأرة (`mouse_enabled`):** تفعيل أو تعطيل حركة ونقر الفأرة الحقيقية.
- **الرؤية الحاسوبية (`vision_enabled`):** تفعيل التقاط الشاشة وتحليل العناصر بصرياً.

---

## 6. محرك التطور الذاتي للأدوات والمهارات (Self-Evolving Skill Engine)

- **الملف المسؤول:** [tools/skill_creator.py](tools/skill_creator.py)
- **المفهوم الهادف:** عندما يطلب المستخدم من المساعد تنفيذ مهمة تتطلب أداة برمجية غير متوفرة (مثل: تنزيل مقطع يوتيوب، تحويل صيغ فيديو، تشفير ملفات، استخراج بيانات من موقع معين)، يستطيع المحرك **كتابة كود الأداة بنفسه فوراً وتضمينها ذاتياً** كأداة رسمية في النظام.

### مراحل دورة التطور الذاتي:
1. **الصياغة (Authoring):** يكتب المساعد كود بايثون متكامل للأداة.
2. **التحقق النحوي (AST Validation):** فحص الكود عبر مفسر الشجرة النحوية `ast.parse` للتحقق من خلوه من أي أخطاء تركيبية (`SyntaxError`).
3. **الحفظ الدائم:** حفظ الأداة في ملف مستقل داخل `data/custom_skills/<skill_name>.py`.
4. **التحميل والتسجيل الديناميكي (Hot-Reloading):** استيراد الموديول عبر `importlib.util` وفحصه ثم تسجيله فوراً داخل كائن `ToolRegistry` النشط.
5. **التنفيذ الفوري:** تصبح الأداة متاحة للمساعد فوراً في نفس الجلسة دون الحاجة لإعادة تشغيل البرنامج إطلاقاً.
6. **التسجيل في الـ Manifest:** يُحفظ اسم الأداة ومعاملاتها في `data/custom_skills/skills_manifest.json` ليتم تحميلها تلقائياً عند كل تشغيل قادم.

---

## 7. سجل الأدوات الـ 15 المدمجة وآلية تنفيذها

- **الملف المسؤول:** [core/tools.py](core/tools.py)
- يزود النظام المساعد بـ 15 أداة قوية معتمدة للإنتاج:

| اسم الأداة في النظام | المعاملات الأساسية | الوظيفة والقدرات |
| :--- | :--- | :--- |
| `control_pc` | `action`, `**kwargs` | الماستر الشامل للتحكم بالحاسوب ونظام التشغيل. |
| `invoke_element` | `element_id` | تفعيل ونقر أي زر أو قائمة برمجياً بدون تحريك الفأرة (Zero Mouse). |
| `read_page_source` / `inspect_ui` | `max_elements` | فحص الشجرة الهيكلية لواجهة النافذة النشطة وعناصرها المتاحة. |
| `set_element_value` | `element_id`, `value` | إدخال وتعبئة النصوص برمجياً داخل حقول الإدخال مباشرة. |
| `calibrate_screen` | فارغ | بدء معايرة الشاشة لتوافق دقيق بين إحداثيات البكسل ومقاييس العرض. |
| `manage_window` | `action`, `title_pattern` | إدارة النوافذ النشطة (Focus, Maximize, Minimize, Close). |
| `manage_clipboard` | `action`, `text` | قراءة محتويات الحافظة أو نسخ نصوص جديدة إليها. |
| `run_command` | `command`, `cwd` | تنفيذ أوامر Terminal / PowerShell والتقاط المخرجات. |
| `launch_app` | `app_name`, `path` | إطلاق البرامج والتطبيقات المثبتة في نظام التشغيل. |
| `read_file` | `file_path`, `max_lines` | قراءة محتويات الملفات البرمجية والمستندات. |
| `write_file` | `file_path`, `content` | إنشاء ملفات جديدة وكتابة محتوياتها بالكامل. |
| `replace_file_content` / `edit_file` | `file_path`, `target`, `replacement` | تعديل واستبدال مقاطع نصية بدقة داخل الملفات القائمة. |
| `search_files` / `list_dir` | `query`, `directory` | البحث عن الملفات وتصفح المجلدات وسرد محتوياتها. |
| `web_search` / `fetch_web_page` | `query` / `url` | البحث على الإنترنت وجلب نصوص صفحات الويب وتحليلها. |
| `click`, `move_mouse`, `type_text`, `hotkey` | إحداثيات ومفاتيح | محاكاة أجهزة الإدخال البشرية (الفأرة ولوحة المفاتيح). |
| `create_skill` | `name`, `code`, `description` | صناعة وتسجيل مهارة برمجية جديدة ذاتياً في بيئة العمل. |

---

## 8. بروتوكول الناقل المركزي والرسائل (Bus Protocol)

يتواصل الطرف الأمامي والخلفي عبر رسائل JSON منسقة:

```json
{
  "type": "goal",
  "text": "قم بإنشاء مشروع بايثون جديد وافحص الذاكرة",
  "workspace": "D:/Projects/MyProject"
}
```

### جدول الرسائل المتبادلة:
- **`goal`**: إرسال هدف جديد للمحرك لبدء تنفيذه.
- **`stop`**: إيقاف فوري للهدف والعمليات الجارية.
- **`clear`**: تفريغ الجلسة والرسائل والذاكرة بالكامل.
- **`compact`**: ضغط سياق المحادثة واختصاره.
- **`shutdown_system`**: إيقاف خادم البايثون وإنهاء العمليات نهائياً.
- **`set_model`**: تبديل موديل الذكاء الاصطناعي النشط.
- **`set_provider_config`**: تحديث إعدادات المزود والـ Base URL والمفتاح.
- **`security_scope`**: تحديث صلاحيات الأمان الحبيبية.
- **`calibrate_screen`**: فتح واجهة معايرة الشاشة.
- **`save_tools_config`**: حفظ الأدوات المعطلة في [data/tools_config.json](data/tools_config.json).
- **`whatsapp_*`**: أوامر إدارة ومراقبة واتساب ومحركات الصوت.

---

## 9. محرك اتخاذ القرار وحلقة التنفيذ الذاتية (CoreEngine)

- **الملف المسؤول:** [core/engine.py](core/engine.py)
- **الميزات التقنية:**
  - **حلقة تفكير ديناميكية:** يعتمد المساعد على أسلوب التفكير التدريجي، حيث يُحلل الشاشة أو الملفات أولاً ثم يُنتج رد التفكير (`Thought`) متبوعاً بإجراء تنفيذي محدد (`Tool Call`).
  - **حارس الإجراءات المكررة (Duplicate Action Guard):** يفحص إذا ما كانت الأداة المنفذة مطابقة تماماً لآخر أداة فاشلة لمنع التعليق في حلقة مفرغة وتنبيه الموديل لتغيير استراتيجيته.
  - **إدارة نافذة السياق اللحظية:** يحسب توكنز المحادثة ويوجه بتطبيق الضغط التلقائي (`Auto Compaction`) عند تجاوز الحد المسموح لتجنب خطأ تجاوز الذاكرة (Context Overflow).

---

## 10. منظومة الصوت الثلاثية واستنساخ البصمة محلياً

- **الملف المسؤول في الواجهة:** [WhatsAppSettingsSection.jsx](web_ui/src/components/WhatsAppSettingsSection.jsx)
- **الأنماط الثلاثة:**

### 1. الأصوات السريعة (Fast Neural - Edge-TTS):
- **الملف المصدري:** [data/edge_voices.json](data/edge_voices.json)
- يتيح توليداً صوتياً مجانياً فورياً في أقل من 1.5 ثانية يدعم **32 صوتاً عربياً** شاملاً الأصوات السورية والمصرية والخليجية، و **47 صوتاً إنجليزياً**، و **10 أصوات ألمانية**.

### 2. أصوات ElevenLabs HD:
- تتيح نطقاً فائق الواقعية عبر السحاب، مع إمكانية إدخال المفتاح (`API Key`) مباشرة في الواجهة والتحقق الفوري منه بزر "تحقق وجلب الأصوات" واستيراد بصمات المستخدم الصوتية.

### 3. الاستنساخ الصوتي العصبي المحلي (Local Clone - XTTS-v2):
- **الملف المصدري:** [data/voices_env/clone_voice.py](data/voices_env/clone_voice.py)
- **المعمارية التقنية:** يعتمد على نموذج Coqui XTTS-v2 المتطور داخل بيئة بايثون المعزولة `voices_env` بالاستفادة من تسريع كرت الشاشة (CUDA).
- **المعاملات البرمجية والتحكم من الواجهة (إضافة Pro):**
  - `voice_sample`: عينة الصوت المرجعية داخل مجلد `data/voices/` (مثل: `default_arabic.wav`).
  - `voice_speed`: سرعة القراءة (المجال: `0.8` إلى `1.6`، الافتراضي الموصى به: `1.15`).
  - `voice_temperature`: درجة الحرارة / دقة مطابقة النبرة (المجال: `0.1` إلى `0.8`، الافتراضي: `0.3`).

---

## 11. موصل واتساب والوسائط الذكية (WhatsApp Bot)

- **الملف المسؤول:** [connectors/whatsapp/whatsapp_manager.py](connectors/whatsapp/whatsapp_manager.py)
- **الميزات والقدرات:**
  - **حماية الأرقام المصرح بها (`allowed_users`):** لا يرد المساعد إلا على الأرقام المضافة في القائمة البيضاء.
  - **كلمات التنشيط الذكية (`activation_keywords`):** ميزة اختيارية تجعل المساعد يتجاهل أي رسالة لا تبدأ باسمه (مثل: `صافي` أو `safi`) مع معالجة وتطبيع لغوي ذكي للهجات العربية والأخطاء الصوتية الناتجة عن الـ Speech-to-Text.
  - **قراءة المستندات والمرفقات:** يستخرج النصوص تلقائياً من ملفات PDF وملفات Word (.docx) ويلخصها للمستخدم صوتياً أو كتابياً.
  - **تفريغ الفويسات:** يحول الرسائل الصوتية المستلمة إلى نصوص عبر Whisper، ويرد بالصوت المستنسخ تلقائياً عند استلام فويس.
  - **أخبار الويب المباشرة:** يبحث تلقائياً في الأخبار الحية وأحوال الطقس والأحداث اليومية عند سؤال المستخدم عنها.

---

## 12. تخصيص الواجهة: الثيمات، الألوان، الشخصيات، والأرواح

### أ. تغيير الألوان والثيمات (Theme Engine)
- **الملف المسؤول:** [web_ui/src/context/ThemeContext.jsx](web_ui/src/context/ThemeContext.jsx)
- **المتغيرات المحقونة برمجياً في الـ CSS:**
  - `--color-brand`: اللون الأساسي للأيقونات والحدود النشطة.
  - `--color-brand-border`: لون الحدود الزجاجية مع تأثير الشفافية.
  - `--color-brand-bg-dark`: خلفيات البطاقات الداكنة.
- **الثيمات المدمجة في مصفوفة `PRESET_THEMES`:**
  - `safi_aero_blue` (#0284c7) - كلاسيك أزرق فيروزي سماوي.
  - `safi_aero_blue_dark` (#374894) - كلاسيك أزرق داكن ملكي.
  - `safi_teal_aurora` (#0d9488) - الشفق القطبي التركوازي.
  - `safi_emerald_matrix` (#059669) - أخضر الزمرد السيبراني.
  - `safi_cyber_violet` (#7c3aed) - البنفسجي السيبراني.

### ب. شخصيات وأرواح المساعد الرقمي (Droplet Characters & Souls)
- **الملف المسؤول:** [web_ui/src/constants/characters.js](web_ui/src/constants/characters.js)
- **الأرواح البرمجية المتاحة (`SOULS`):**
  - `playful`: مرح وذكي مع استخدام تعبيرات لطيفة وإيموجي.
  - `concise`: مقتضب ودقيق بدون أي حشو أو كلام جانبي.
  - `guru`: مهندس برمجيات وخبير معماري عالي الكفاءة يشرح التفاصيل العميقة.
  - `formal`: أسلوب مهني ورسمي للأعمال والشركات.

---

## 13. معالج التشغيل التفاعلي متعدد اللغات

- **ملف الإطلاق الأساسي:** [run_desktop.bat](run_desktop.bat)
- **سكريبت الإدارة والفحص:** [run_desktop.py](run_desktop.py)
- **الميزات التفاعلية:**
  1. اختيار لغة الواجهة التفاعلية فور التشغيل:
     - `[1] English` (افتراضية بالضغط على Enter).
     - `[2] Deutsch` (الألمانية).
     - `[3] العربية` (العربية).
  2. فحص المنافذ `8765` و `3000` واكتشاف أي خوادم سابقة عالقة وعرض خيارات واضحة للمستخدم:
     - **[1] إنهاء الخوادم السابقة وإعادة التشغيل بنظافة** (موصى به).
     - **[2] الإبقاء على الخوادم الجارية وتشغيل الواجهة مباشرة**.
     - **[3] إلغاء الأمر والخروج**.
  3. إنهاء وإغلاق السيرفرات بالكامل عند إغلاق واجهة البرنامج تلقائياً عبر دالة `terminateAllServices` المدمجة في إلكترون.

---

## 14. مصفوفة مسارات الحفظ، التخزين، والإعدادات

| نوع البيانات / الملف | المسار الفعلي على القرص | الوصف والغرض |
| :--- | :--- | :--- |
| **إعدادات المنصات** | `data/connectors_config.json` | حفظ إعدادات واتساب، نمط التشغيل، الأرقام، وإعدادات الصوت. |
| **إعدادات الأدوات** | `data/tools_config.json` | قائمة الأدوات المفعلة والمعطلة. |
| **المهارات المطورة ذاتياً** | `data/custom_skills/` | ملفات كود البايثون للأدوات التي يكتبها المساعد بنفسه. |
| **سجل المهارات** | `data/custom_skills/skills_manifest.json` | سجل المهارات الذاتية النشطة ومعاملاتها. |
| **جلسات المحادثة** | `data/sessions/` | ملفات JSON لكل محادثة وجلسة تاريخية. |
| **عينات البصمة الصوتية** | `data/voices/` | العينات الصوتية المرجعية بصيغة WAV. |
| **أوزان الذكاء الصوتي** | `data/voices_env/models/xtts_v2/` | أوزان نموذج استنساخ الصوت المحلي Coqui XTTS-v2. |
| **وسائط الواتساب** | `data/whatsapp_media/` | الصور والفويسات والمستندات المستلمة والمحفوظة محلياً. |
| **حزمة واجهة الإنتاج** | `web_ui/dist/` | حزمة الويب المجمعة الجاهزة للتشغيل فائق السرعة. |

---

## 15. دليل الصيانة وحل المشاكل الشائعة

### 1. تحرير المنافذ العالقة يدوياً (Port 8765 or 3000):
```powershell
Get-Process -Id (Get-NetTCPConnection -LocalPort 8765,3000).OwningProcess | Stop-Process -Force
```

### 2. إعادة تجميع وبناء واجهة الويب (Rebuild Web UI):
عند تعديل أي مكون داخل مجلد `web_ui/src`:
```powershell
cd web_ui
npm run build
```

### 3. اختبار توليد الصوت المحلي بسطر الأوامر (لنسخة Pro):
```powershell
python pro_extensions/voice_pro/scripts/clone_voice.py --voice data/voices/default_arabic.wav --text "أهلاً بك، تم فحص وتأكيد جاهزية النظام الصوتي بنجاح" --out test.wav --lang ar --speed 1.15 --temperature 0.3
```

---

## 16. قاعدة المعرفة الذكية وتقطير الذكاء (`BrainDB` & Knowledge Distillation)

يعتمد المساعد على قاعدة بيانات محمولة **`data/taligent_brain.db`** (SQLite + FTS5) تحفظ خطط العمل (`playbooks`)، وصفات الأدوات (`tool_recipes`)، حلول الأخطاء (`error_solutions`)، المحاذير (`negative_constraints`)، والمهارات القابلة للتحميل (`skills_catalog`).

### 1. التقطير التلقائي عبر API (DeepSeek أو أي مزود متوافق مع OpenAI):
```bat
:: تشغيل الحزم الجاهزة (comfyui, windows, files, python, git)
distill_brain.bat --preset all --api-key YOUR_DEEPSEEK_KEY

:: تقطير مواضيع مخصصة (مع توليد مهارات Python عند الحاجة)
distill_brain.bat --base-url "https://api.deepseek.com/v1" --model "deepseek-chat" --api-key "YOUR_KEY" --topics "AI Series Production" "ComfyUI Workflows" --include-skills
```

### 2. التقطير من واجهة أي موديل قوي (Argon, Neon, Claude, DeepSeek Web) عبر `--from-json`:
1. اطلب من الموديل القوي إرجاع JSON فقط بهذا المخطط:
   ```json
   {
     "playbooks": [{"domain": "tag", "intent_pattern": "...", "steps": ["1. ...", "2. ..."]}],
     "tool_recipes": [{"tool_name": "...", "scenario": "...", "exact_args": {}, "common_pitfalls": "...", "example_output": "..."}],
     "error_solutions": [{"error_signature": "...", "root_cause": "...", "fix_action": "..."}],
     "negative_constraints": [{"topic": "tag", "forbidden_pattern": "...", "reason": "...", "alternative_action": "..."}],
     "skills": []
   }
   ```
2. احفظ الرد في ملف (مثلاً `distilled.json`) ثم استورده فوراً:
   ```bat
   distill_brain.bat --from-json distilled.json --model argon
   ```
3. **التوزيع الفوري:** انسخ `data/taligent_brain.db` إلى مجلد `data\` في أي نسخة مثبتة لترقية ذكاء الموديلات المحلية دون أي تعديل في الكود.
4. **أوامر CLI للتحقق:** `/brain stats` | `/brain search <كلمات>` | `/brain sync-skills`.

---
**هذا التوثيق يمثل المرجع الهندسي الشامل لـ TaliGent NextGen بكل تفاصيله وقدراته ومعماريته الذاتية المتطورة.** 🚀
