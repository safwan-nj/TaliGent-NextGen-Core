# TaliGent Voice Studio

بيئة مستقلة متكاملة لتحويل النص إلى صوت (**Text-to-Speech**) واستنساخ الصوت محلياً (**XTTS v2**)، تعمل بواجهة ويب زجاجية (`Aero Glass`) وبـ **خادم HTTP REST** وبـ **بروتوكول MCP (Model Context Protocol)** لربطها مباشرةً مع أي مساعد ذكاء اصطناعي آخر.

---

## المحتويات والمحركات المدعومة

1. **Edge TTS (`edge`)**
   - أصوات عصبية مجانية وسريعة تدعم **العربية (32+ لهجة وصوت)** و**الإنكليزية (`en-US`, `en-GB`)** و**الألمانية (`de-DE`, `de-AT`, `de-CH`)** وأصوات **Multilingual**.
   - **قراءة النصوص المختلطة تلقائياً (`auto_mixed`):** عند وجود نص يجمع بين العربية والإنكليزية أو الألمانية، يقسم الخادم النص تلقائياً إلى مقاطع، ويولّد كل مقطع بصوته الطبيعي ثم يدمجها في ملف `.mp3` واحد دون تشويه النطق.
   - **معاينة فورية للأصوات (`▶` / `⏹`):** توليد وتخزين مؤقت لعينات الأصوات عبر `/api/preview/edge` للاستماع قبل التوليد الكامل.

2. **ElevenLabs HD (`elevenlabs`)**
   - دعم كامل لمفتاح ElevenLabs API وإعدادات النموذج (`eleven_multilingual_v2` وغيرها)، مع التحكم في `stability` و`similarity_boost` و`style` و`speed`، ومعاينة وإيقاف الأصوات مباشرة من القائمة.

3. **استنساخ الصوت محلياً (`clone` — XTTS v2)**
   - تقليد أي صوت انطلاقاً من عينة صوتية مرجعية (`.wav`, `.mp3`, `.ogg`, `.flac`, `.m4a`) مخزنة في `voice_studio/samples/` أو في مجلد المشروع `data/voices/`.
   - **دعم كرت الشاشة (GPU / CUDA) والمعالج (CPU):**
     - الوضع الافتراضي **`auto`**: يكتشف توفر كرت شاشة NVIDIA CUDA عبر `torch.cuda.is_available()`، وإذا تعذر التوليد على GPU (أو نفدت ذاكرة VRAM) يعيد المحاولة تلقائياً على المعالج `cpu`.
     - متوافق مع النسخ الحديثة من `clone_voice.py` (التي تدعم `--device`) وكذلك النسخ الأقدم عبر متغير البيئة `CUDA_VISIBLE_DEVICES=""` عند اختيار المعالج.

---

## التشغيل السريع (واجهة الويب)

### بنية المجلد الموصى بها
للاستفادة من استنساخ الصوت المحلي مباشرة، يُفضّل وضع مجلد `voice_studio/` داخل مجلد المشروع الرئيسي (بجانب مجلد `data/` الذي يحتوي على `data/voices_env/` و`data/voices/`):

```text
TaliGent-NextGen/
├── data/
│   ├── edge_voices.json
│   ├── elevenlabs_voices.json
│   ├── voices/                  # عينات الصوت المدمجة (.wav)
│   └── voices_env/              # بيئة بايثون وموديل XTTS v2
└── voice_studio/
    ├── Start-VoiceStudio.bat    # تشغيل الواجهة مباشرة على ويندوز
    ├── server.py                # خادم الويب والـ HTTP API
    ├── mcp_server.py            # خادم MCP للتوصيل مع المساعدات
    ├── mcp_config.example.json  # مثال إعداد MCP جاهز للنسخ
    ├── README.md
    ├── data/                    # الإعدادات والسجل وملفات المعاينة المؤقتة
    ├── outputs/                 # المقاطع المولدة (.mp3 / .wav)
    ├── samples/                 # العينات الصوتية المرفوعة من المستخدم
    └── static/                  # ملفات الواجهة (index.html, style.css, app.js)
```

> **ملاحظة:** محركا **Edge TTS** و**ElevenLabs** يعملان بشكل مستقل حتى بدون `data/voices_env/` طالما تتوفر حزمة `edge-tts` في بيئة بايثون؛ بينما يحتاج محرك الاستنساخ المحلي (`clone`) إلى وجود `data/voices_env/`.

### خطوات التشغيل
1. شغّل الملف **`Start-VoiceStudio.bat`** بالضغط المزدوج، أو شغّل يدوياً من الطرفية:
   ```powershell
   python voice_studio/server.py
   ```
2. يفتح المتصفح تلقائياً على العنوان:
   ```text
   http://127.0.0.1:4350
   ```
3. لتغيير المنفذ الافتراضي (`4350`)، اضبط متغير البيئة `VOICE_STUDIO_PORT` قبل التشغيل:
   ```powershell
   $env:VOICE_STUDIO_PORT = "4360"
   python voice_studio/server.py
   ```

---

## التوصيل مع مساعدات الذكاء الاصطناعي عبر MCP

يوفّر [`mcp_server.py`](mcp_server.py) خادم **MCP قياسي عبر `stdio`** (`protocolVersion: 2024-11-05`)، ويمكن إضافته لأي عميل يدعم MCP (مثل **Claude Desktop** أو **Cursor** أو **Antigravity** أو **Gemini CLI** أو أي مساعد شخصي).

### 1. ملف الإعداد (`mcp_config.example.json`)
أضف الكتلة التالية إلى ملف إعدادات MCP في المساعد مع تعديل المسار ليطابق مكان `mcp_server.py` على جهازك:

```json
{
  "mcpServers": {
    "taligent-voice-studio": {
      "command": "python",
      "args": [
        "<PATH_TO_TALIGENT>/voice_studio/mcp_server.py"
      ]
    }
  }
}
```

### 2. الأدوات المتاحة في MCP (`Tools`)

| اسم الأداة | الوظيفة | المعاملات الرئيسية |
| :--- | :--- | :--- |
| **`synthesize_speech`** | تحويل النص إلى ملف صوتي (`.mp3` أو `.wav`) وحفظه وإرجاع مساره | `text` *(إلزامي)*، `engine` (`edge` \| `elevenlabs` \| `clone`)، `voice`، `lang` (`ar`, `en`, `de`, `fr`, `es`, `tr`)، `rate` (-50..100)، `pitch` (-50..50)، `speed`، `temperature` (0.05..1.0)، `device` (`auto` \| `cuda` \| `cpu`)، `output_path` |
| **`list_voices`** | استعراض الأصوات أو عينات الاستنساخ المتاحة | `engine` (`edge` \| `elevenlabs` \| `clone`)، `language` (`ar`, `en`, `de`)، `refresh` (`true`/`false`) |
| **`voice_studio_health`** | فحص جاهزية المحركات وتوفر كرت الشاشة (CUDA) أو المعالج (CPU) | بدون معاملات |

#### مثال على استجابة `synthesize_speech`
```json
{
  "ok": true,
  "audio_path": "D:\\...\\output.mp3",
  "studio_audio_path": "D:\\...\\voice_studio\\outputs\\clip_1764000000_ab12cd.mp3",
  "audio_url": "http://127.0.0.1:4350/outputs/clip_1764000000_ab12cd.mp3",
  "engine": "edge",
  "voice": "ar-JO-TaimNeural",
  "size_bytes": 48120,
  "duration_ms": 920,
  "device_used": null
}
```
> عند تمرير `output_path` يقوم الخادم بنسخ الملف الصوتي الناتج مباشرة إلى المسار الذي حدده المساعد مع الإبقاء على نسخة في السجل (`voice_studio/outputs/`).

---

## التوصيل البرمجي عبر HTTP REST API

إذا أردت ربط تطبيق خارجي أو سكريبت بايثون/نود عبر HTTP المحلي (`http://127.0.0.1:4350`):

### فحص الحالة والعتاد (GPU / CPU)
```bash
curl http://127.0.0.1:4350/api/health
```

### جلب قائمة الأصوات
```bash
curl "http://127.0.0.1:4350/api/voices?engine=edge"
curl "http://127.0.0.1:4350/api/voices?engine=elevenlabs"
curl "http://127.0.0.1:4350/api/voices?engine=clone"
```

### توليد صوت عبر Edge TTS (مع دعم النص المختلط)
```bash
curl -X POST http://127.0.0.1:4350/api/synthesize \
  -H "Content-Type: application/json" \
  -d '{
    "text": "مرحباً بكم في TaliGent Voice Studio لتوليد الصوت.",
    "engine": "edge",
    "voice": "ar-JO-TaimNeural",
    "rate": 0,
    "pitch": 0,
    "auto_mixed": true,
    "output_path": "D:/audio/welcome.mp3"
  }'
```

### توليد صوت مستنسخ محلياً (GPU تلقائي ثم CPU)
```bash
curl -X POST http://127.0.0.1:4350/api/synthesize \
  -H "Content-Type: application/json" \
  -d '{
    "text": "تخيل معي لو قلتلك إنو في كوكب بعيد بالفضاء عم يمطر قزاز حقيقي!",
    "engine": "clone",
    "voice": "default_arabic.wav",
    "lang": "ar",
    "temperature": 0.3,
    "speed": 1.15,
    "device": "auto"
  }'
```

### رفع عينة صوتية جديدة للاستنساخ (Base64)
```bash
curl -X POST http://127.0.0.1:4350/api/samples/upload \
  -H "Content-Type: application/json" \
  -d '{
    "filename": "my_voice.wav",
    "content_base64": "<BASE64_AUDIO_DATA>"
  }'
```

### نقاط API إضافية
- `GET /api/preview/edge?voice=<voice_id>` — معاينة مخزنة مؤقتاً لصوت Edge محدد.
- `GET /api/settings` و`POST /api/settings` — قراءة وتحديث الإعدادات (مثل `eleven_api_key` و`edge_auto_mixed` و`clone_device`).
- `GET /api/history` و`DELETE /api/history/<id>` — استعراض وحذف المقاطع المولدة.
- `GET /outputs/<filename>?download=1` — تحميل أو تشغيل ملف صوتي مولد.

---

## نصائح ومشكلات شائعة

- **تحديث الواجهة بعد نسخ ملفات جديدة:** استخدم `Ctrl+F5` في المتصفح لتحديث ملفات `style.css` و`app.js` وتجاوز الكاش القديم.
- **مفتاح ElevenLabs:** بعد إدخال المفتاح والضغط على **حفظ**، يُخزن في `voice_studio/data/settings.json` ويعود مقنّعاً بالنجوم في واجهة الإعدادات لحمايته.
- **إعادة ضبط جهاز التشغيل (`GPU` / `CPU`):** إذا واجهت بطئاً أو خطأ VRAM في استنساخ الصوت، غيّر خيار **المعالج (GPU/CPU)** إلى **`المعالج (CPU)`** أو اتركه على **`تلقائي`** ليحوّل للمعالج عند الحاجة.
