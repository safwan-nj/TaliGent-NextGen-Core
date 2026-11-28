# 📘 TaliGent-NextGen CLI — الدليل المرجعي الشامل للأوامر والتحكم

تعمل واجهة سطر الأوامر (**CLI**) في [cli_launcher.py](cli_launcher.py) على **نفس المحرك الأساسي** (`CoreEngine`) وسجل الأدوات (`ToolRegistry`) ونظام الصلاحيات والرؤية والشخصيات الذي يعتمد عليه المساعد الطافي في `web_ui` (`headless_server.py`).

---

## 1. طرق التشغيل وخيارات سطر الأوامر (Startup & Flags)

### التشغيل التفاعلي السريع
```bat
run_cli.bat
```
أو عبر بايثون مباشرة:
```powershell
python cli_launcher.py
```

### معاملات التشغيل (CLI Flags)
| المعامل | الوصف | مثال |
| :--- | :--- | :--- |
| `-g`, `--goal "<text>"` | إرسال هدف مباشر عند التشغيل | `run_cli.bat -g "افتح المفكرة واكتب مرحبا"` |
| `--once` | الخروج تلقائياً فور انتهاء الهدف الممرر عبر `--goal` | `run_cli.bat -g "لخص هذا المشروع" --once` |
| `-w`, `--workspace "<path>"` | تفعيل عزل مساحة العمل على مجلد مشروع محدد | `run_cli.bat -w "D:\Projects\MyApp"` |
| `-p`, `--provider <name>` | تفعيل مزود ذكاء اصطناعي محفوظ أو قالب جاهز عند البدء | `run_cli.bat -p gemini --api-key YOUR_KEY` |
| `-m`, `--model <name>` | تحديد اسم النموذج عند البدء | `run_cli.bat -p openai -m gpt-4o` |
| `--base-url <url>` | تحديد رابط API مخصص متوافق مع OpenAI | `run_cli.bat --base-url http://127.0.0.1:1234/v1` |
| `--api-key <key>` | تمرير مفتاح API عند البدء | `run_cli.bat -p openrouter --api-key sk-...` |
| `--yolo <safe\|file_ops\|full>` | تحديد مستوى الاستقلالية عند البدء | `run_cli.bat --yolo full` |
| `--reviewer` | تفعيل المراجع التلقائي (Auto-Reviewer) | `run_cli.bat --reviewer` |
| `--no-vision` | تعطيل التقاط الشاشة البصري (مفيد للوضع النصي الصرف) | `run_cli.bat --no-vision` |
| `--no-mouse` | منع التحكم بالماوس الحقيقي | `run_cli.bat --no-mouse` |
| `--no-bus` | تشغيل المحرك دون فتح خادم WebSocket Bus | `run_cli.bat --no-bus` |
| `--port <port>` | تغيير منفذ WebSocket Bus (الافتراضي `8765`) | `run_cli.bat --port 8766` |
| `--whatsapp` | تشغيل موصل واتساب وربطه بنفس جلسة CLI | `run_cli.bat --whatsapp` |
| `-v`, `--verbose` | إظهار سجلات النظام التفصيلية (`INFO`) | `run_cli.bat -v` |

---

## 2. أوامر التحكم بالوكيل والمحرك (`Engine & Execution`)

عند تشغيل `run_cli.bat`، أي نص تكتبه بدون `/` يُرسل مباشرة كـ **هدف (`Goal`)** إلى `CoreEngine` (وإذا كان المحرك مشغولاً يُضاف للطابور تلقائياً):

| الأمر | الوظيفة |
| :--- | :--- |
| `<نص الهدف>` | إرسال مهمة جديدة للوكيل بلغة طبيعية (عربي أو إنجليزي) |
| `/steer <توجيه>` | **توجيه فوري للمسار** أثناء عمل الوكيل؛ يوقف التوليد الجاري ويوجه الخطوة التالية فوراً دون البدء من الصفر |
| `/stop` أو `/cancel` | إيقاف المهمة الحالية وتوليد الموديل فوراً |
| `/resume` | استئناف التنفيذ بعد تجميد الماوس التلقائي (`User Override Freeze`) |
| `/clear` | مسح الجلسة الحالية وذاكرة المحادثة والخطوات |
| `/compact` | ضغط السياق يدوياً بتلخيص الخطوات والمحادثات القديمة عبر النموذج |
| `/context` | عرض استهلاك نافذة السياق الحالية (`tokens / limit` ونسبة الامتلاء) |
| `/queue` | عرض الأهداف المنتظرة في طابور التنفيذ |
| `/queue-remove [index]` | حذف هدف من الطابور حسب رقمه (أو الأخير إذا لم يُحدد رقم) |
| `/queue-clear` | تفريغ طابور الأهداف بالكامل |
| `/help [topic]` | عرض المساعدة السريعة أو مساعدة موضوع محدد (`engine`, `provider`, `tools`, `skills`, `security`, `souls`, `sessions`, `whatsapp`) |
| `exit` أو `quit` أو `/exit` | إغلاق المحرك وواجهة CLI بأمان |

---

## 3. أوامر المزودات والنماذج والتفكير (`Providers, Models & Reasoning`)

| الأمر | الوظيفة |
| :--- | :--- |
| `/provider` | عرض المزود النشط، الرابط، النموذج، وحالة مفتاح API |
| `/provider list` | عرض المزودات المحفوظة في `data/providers.json` وجميع القوالب الجاهزة |
| `/provider use <name>` | التبديل إلى مزود محفوظ أو قالب جاهز وحفظه كنشط |
| `/provider set <url> [model] [key]` | إعداد مزود مخصص مباشرة وتفعيله |
| `/provider key <api_key>` | تعيين أو تحديث مفتاح API للمزود النشط وحفظه |
| `/provider test` | اختبار الاتصال الفعلي بالمزود النشط وجلب قائمة النماذج المتاحة |
| `/model` | عرض النموذج النشط وحجم نافذة السياق (`context_window`) |
| `/model <model_name>` | تبديل النموذج ديناميكياً أثناء الجلسة مع تحديث نافذة السياق |
| `/reasoning [on\|off\|auto] [low\|medium\|high]` | ضبط وضع التفكير العميق ومستوى الجهد (`effort`) |
| `/reviewer [on\|off]` | تفعيل/تعطيل المراجع التلقائي (`Auto-Reviewer`) للتحقق قبل إنهاء المهام |
| `/auto-compact [on\|off]` | تفعيل/تعطيل الضغط التلقائي للسياق |

### القوالب الجاهزة المدعومة مع `/provider use <name>`
- `lm_studio` — LM Studio Local (`http://127.0.0.1:1234/v1`)
- `ollama` — Ollama Local (`http://127.0.0.1:11434/v1`)
- `gemini` — Google Gemini (`https://generativelanguage.googleapis.com/v1beta/openai`)
- `openai` — OpenAI (`https://api.openai.com/v1`)
- `claude` — Anthropic Claude (`https://api.anthropic.com/v1`)
- `deepseek` — DeepSeek (`https://api.deepseek.com/v1`)
- `qwen` — Alibaba Qwen DashScope (`https://dashscope-intl.aliyuncs.com/compatible-mode/v1`)
- `openrouter` — OpenRouter (`https://openrouter.ai/api/v1`)
- `groq` — Groq (`https://api.groq.com/openai/v1`)
- `mistral` — Mistral AI (`https://api.mistral.ai/v1`)
- `grok` — xAI Grok (`https://api.x.ai/v1`)
- `opencodezen` — OpenCode Zen (`https://opencode.ai/zen/v1`)
- `omniroute` — OmniRoute (`http://localhost:20128/v1`)
- `zai` / `zai_coding` — Z.ai GLM (`https://api.z.ai/api/paas/v4`)
- `custom` — مزود مخصص (`http://localhost:8000/v1`)

---

## 4. أوامر الأدوات (`Tools`)

يمتلك الوكيل في وضع CLI نفس الترسانة الكاملة المسجلة في `ToolRegistry` (مطابقة للمساعد الطافي `web_ui`):

### أوامر التحكم بالأدوات
| الأمر | الوظيفة |
| :--- | :--- |
| `/tools` | عرض جميع الأدوات المسجلة وحالة كل أداة (`ENABLED` / `DISABLED`) |
| `/tool-enable <name>` | تفعيل أداة معينة وحفظ الحالة في `data/tools_config.json` |
| `/tool-disable <name>` | تعطيل أداة معينة وحفظ الحالة في `data/tools_config.json` |

### قائمة الأدوات المدمجة في `ToolRegistry`
- **التحكم الشامل والنظام:** `control_pc`, `run_command`, `launch_app`, `manage_window`, `manage_clipboard`, `wait`
- **أتمتة الواجهات دون تحريك الماوس (Zero Mouse / UIA):** `invoke_element`, `read_page_source`, `inspect_ui`, `set_element_value`
- **الملفات والبرمجة والويب:** `read_file`, `write_file`, `replace_file_content`, `patch_file`, `edit_file`, `search_files`, `list_dir`, `web_search`, `fetch_web_page`
- **الرؤية والعتاد والمعايرة:** `take_screenshot`, `click`, `move_mouse`, `type_text`, `hotkey`, `calibrate_screen`
- **الأمان والمهارات والذاكرة:** `request_credential` (ببروتوكول Zero-Retention تفاعلي في الطرفية), `create_skill`, `list_skills`, `compact_context`

---

## 5. أوامر المهارات الذاتية (`Skills`)

يدعم الوكيل محرك التطور الذاتي (`SkillManager` في `tools/skill_creator.py`) الذي يتيح إنشاء أدوات Python جديدة ديناميكياً وحفظها في `data/custom_skills/`:

| الأمر | الوظيفة |
| :--- | :--- |
| `/skills` | عرض جميع المهارات المخصصة المحفوظة في `skills_manifest.json` والمهارات النشطة |
| `/skill-enable <name>` | تفعيل مهارة متخصصة للوكيل |
| `/skill-disable <name>` | تعطيل مهارة نشطة |

> **ملاحظة:** عندما يطلب هدفك من الوكيل إنشاء مهارة جديدة عبر أداة `create_skill`، يتم التحقق من الكود وحفظه وتسجيله فوراً في `ToolRegistry` ليصبح متاحاً تلقائياً دون إعادة تشغيل.

---

## 6. أوامر الصلاحيات والأمان ومساحة العمل والعتاد (`Security & Capabilities`)

| الأمر | الوظيفة |
| :--- | :--- |
| `/status` أو `/caps` | عرض تقرير شامل لحالة المحرك، المزود، السياق، الصلاحيات، الأدوات، والمهارات |
| `/workspace <path>` | تفعيل عزل المشروع داخل مجلد محدد (يمنع الكتابة/التعديل خارج المجلد دون إذن) |
| `/workspace off` | إلغاء العزل والعودة لوضع المحادثة العامة لكامل النظام |
| `/extra-roots <p1;p2>` | إضافة مجلدات إضافية مسموحة ضمن مساحة المشروع |
| `/extra-roots clear` | مسح المجلدات الإضافية |
| `/security` | عرض حالة نطاقات الأمان الحالية |
| `/security <scope> [on\|off]` | ضبط نطاق محدد: `read`, `write`, `edit`, `delete`, `sysread`, `yolo`, أو المستويات `safe`, `file_ops`, `full` |
| `/yolo [safe\|file_ops\|full\|on\|off]` | التبديل السريع لمستوى استقلالية الوكيل |
| `/mouse-enable` / `/mouse-disable` | السماح أو منع التحكم الفعلي بمؤشر الماوس |
| `/vision-enable` / `/vision-disable` | السماح أو منع التقاط الشاشة والرؤية البصرية |
| `/calibrate` | عرض قياسات الشاشة متعددة الشاشات ومقياس DPI وحالة المعايرة |

---

## 7. أوامر الشخصيات (`Souls`) والجلسات (`Sessions`) وواتساب (`WhatsApp`)

### الشخصيات (Souls)
| الأمر | الوظيفة |
| :--- | :--- |
| `/souls` | عرض الشخصيات المدمجة والمخصصة وتحديد النشطة (`playful`, `professional`, `software_engineer`, `deep_thinker`, `executive_assistant`, ...) |
| `/soul <id>` | تفعيل شخصية معينة وحفظها في `data/souls.json` |

### الجلسات (Sessions)
| الأمر | الوظيفة |
| :--- | :--- |
| `/sessions` | عرض الجلسات المحفوظة في `data/sessions.json` |
| `/session save [title]` | حفظ المحادثة الحالية في سجل الجلسات |
| `/session load <id>` | استرجاع محادثة سابقة إلى ذاكرة المحرك الحالية |
| `/session delete <id>` | حذف جلسة من السجل |

### موصل واتساب (WhatsApp Connector)
| الأمر | الوظيفة |
| :--- | :--- |
| `/whatsapp status` | عرض حالة اتصال جسر واتساب |
| `/whatsapp start` | تشغيل موصل واتساب وربطه بالمحرك |
| `/whatsapp stop` | إيقاف موصل واتساب |

### سجلات النظام
| الأمر | الوظيفة |
| :--- | :--- |
| `/logs [on\|off]` | إظهار أو إخفاء سجلات `INFO` التفصيلية أثناء عمل الوكيل |

---

## 8. أمثلة عملية سريعة

1. **تشغيل CLI للبرمجة داخل مشروع محدد دون التقاط شاشة (توفير التوكنز):**
   ```bat
   run_cli.bat -w "C:\Projects\MyWebApp" --no-vision --yolo file_ops
   ```
2. **التبديل إلى Google Gemini واختبار النماذج من داخل CLI:**
   ```text
   /provider use gemini
   /provider key AIzaSy...
   /provider test
   /model gemini-2.5-flash
   ```
3. **إعطاء توجيه فوري أثناء تنفيذ الوكيل لمهمة طويلة:**
   ```text
   /steer توقف عن فحص ملفات الاختبار وركّز فقط على core/engine.py
   ```
4. **تنفيذ مهمة واحدة والخروج تلقائياً:**
   ```bat
   run_cli.bat -g "افحص حالة مجلد tools واكتب ملخصاً موجزاً" --no-vision --once
   ```
