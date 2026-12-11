"""Generate a clean, RTL-native executive PDF guide for the AgriPulse live UI demo,
all pages & features, user flow, and end-to-end data flow architecture.

Outputs:
  reports/AgriPulse_Demo_and_System_Flow_Guide.pdf
"""

from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT_PDF = ROOT / "reports" / "AgriPulse_Demo_and_System_Flow_Guide.pdf"
TEMP_HTML = ROOT / "reports" / "_assets" / "_demo_guide_render.html"


HTML_CONTENT = r"""<!doctype html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<title>AgriPulse — دليل عرض الديمو ومسار البيانات</title>
<style>
  @page {
    size: A4 portrait;
    margin: 12mm 12mm 14mm 12mm;
  }

  * {
    box-sizing: border-box;
    -webkit-print-color-adjust: exact !important;
    print-color-adjust: exact !important;
  }

  body {
    margin: 0;
    font-family: "Segoe UI", "Tahoma", "Arial", sans-serif;
    color: #1E2522;
    background: #FFFFFF;
    font-size: 8.85pt;
    line-height: 1.42;
  }

  code, .mono {
    font-family: "Cascadia Mono", "Consolas", monospace;
    direction: ltr;
    unicode-bidi: isolate;
    font-size: 8.1pt;
    background: #EFF3EE;
    color: #173F35;
    padding: 1px 4px;
    border-radius: 4px;
    border: 1px solid #D5E0D4;
  }

  .ltr {
    direction: ltr;
    unicode-bidi: isolate;
    display: inline-block;
  }

  /* Masthead */
  .hero {
    background: linear-gradient(135deg, #102D27 0%, #173F35 100%);
    color: #FFFFFF;
    border-radius: 12px;
    padding: 12px 18px;
    border: 1.5px solid #245B4D;
    margin-bottom: 9px;
  }
  .hero-badge-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    margin-bottom: 6px;
    flex-wrap: wrap;
  }
  .badge-lime {
    background: #C7F36B;
    color: #102D27;
    font-weight: 800;
    font-size: 7.5pt;
    padding: 2px 8px;
    border-radius: 999px;
    letter-spacing: 0.3px;
  }
  .badge-dark {
    background: rgba(255,255,255,0.12);
    color: #E2ECE4;
    font-family: "Cascadia Mono", "Consolas", monospace;
    font-size: 7.4pt;
    padding: 2px 8px;
    border-radius: 6px;
    border: 1px solid rgba(199,243,107,0.35);
    direction: ltr;
  }
  .hero h1 {
    margin: 2px 0 4px;
    font-size: 16pt;
    font-weight: 800;
    color: #FFFFFF;
  }
  .hero h1 span {
    color: #C7F36B;
  }
  .hero p {
    margin: 0;
    font-size: 8.8pt;
    color: #D2DFD6;
  }

  /* Section Titles */
  .sec-hdr {
    display: flex;
    align-items: center;
    justify-content: space-between;
    border-bottom: 2px solid #173F35;
    padding-bottom: 3px;
    margin: 9px 0 6px;
    break-after: avoid;
  }
  .sec-hdr h2 {
    margin: 0;
    font-size: 11.5pt;
    font-weight: 800;
    color: #173F35;
  }
  .sec-hdr .tag {
    font-size: 7.3pt;
    font-family: "Cascadia Mono", "Consolas", monospace;
    background: #DCE7D8;
    color: #173F35;
    font-weight: 700;
    padding: 2px 7px;
    border-radius: 5px;
    direction: ltr;
  }

  /* Architecture / Data Flow Pipeline */
  .flow-stack {
    display: flex;
    flex-direction: column;
    gap: 5px;
    margin-bottom: 10px;
  }
  .flow-box {
    border: 1px solid #C8D6C9;
    border-radius: 9px;
    padding: 6.5px 10px;
    background: #F9FBF8;
    break-inside: avoid;
  }
  .flow-box.dark {
    background: #102D27;
    color: #F2F6F3;
    border-color: #1F5145;
  }
  .flow-box-title {
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-weight: 800;
    font-size: 9.2pt;
    color: #173F35;
    margin-bottom: 4px;
  }
  .flow-box.dark .flow-box-title {
    color: #C7F36B;
  }
  .flow-grid-2 {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 7px;
  }
  .flow-grid-4 {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 6px;
  }
  .sub-pill {
    background: #FFFFFF;
    border: 1px solid #DCE5DC;
    border-radius: 6px;
    padding: 5px 8px;
    font-size: 8.1pt;
  }
  .flow-box.dark .sub-pill {
    background: #163C34;
    border-color: #286255;
    color: #EDF3EE;
  }
  .sub-pill strong {
    color: #173F35;
    display: block;
    font-size: 8.3pt;
    margin-bottom: 1px;
  }
  .flow-box.dark .sub-pill strong {
    color: #C7F36B;
  }
  .arrow-down {
    text-align: center;
    font-size: 8pt;
    font-weight: 800;
    color: #173F35;
    line-height: 1.1;
  }

  /* User Journey Strip */
  .journey-strip {
    display: flex;
    flex-wrap: wrap;
    gap: 5px;
    align-items: center;
    background: #F6F5EF;
    border: 1px solid #DFDDD2;
    border-radius: 8px;
    padding: 7px 9px;
    margin-bottom: 10px;
    break-inside: avoid;
  }
  .j-step {
    background: #173F35;
    color: #FFFFFF;
    font-size: 7.5pt;
    font-weight: 700;
    padding: 3px 7px;
    border-radius: 5px;
  }
  .j-step.accent {
    background: #C7F36B;
    color: #102D27;
  }
  .j-arr {
    color: #173F35;
    font-weight: 800;
    font-size: 8.5pt;
  }

  /* Page Cards */
  .page-card {
    border: 1px solid #D8DFD7;
    border-right: 4.5px solid #173F35;
    border-radius: 8px;
    padding: 5.5px 9px;
    margin-bottom: 4.5px;
    background: #FFFFFF;
    break-inside: avoid;
  }
  .page-card.highlight {
    border-right-color: #84CC16;
    background: #FAFCF7;
  }
  .page-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    border-bottom: 1px dashed #E1E7E0;
    padding-bottom: 4px;
    margin-bottom: 5px;
  }
  .page-title {
    font-size: 9.8pt;
    font-weight: 800;
    color: #173F35;
  }
  .page-route {
    font-family: "Cascadia Mono", "Consolas", monospace;
    font-size: 7.5pt;
    background: #102D27;
    color: #C7F36B;
    padding: 1.5px 7px;
    border-radius: 5px;
    direction: ltr;
  }
  .page-role {
    font-size: 8.2pt;
    color: #4A544F;
    font-weight: 600;
    margin-bottom: 4px;
  }
  .page-list {
    margin: 0;
    padding-right: 15px;
    padding-left: 4px;
    font-size: 8.15pt;
  }
  .page-list li {
    margin-bottom: 1.8px;
  }
  .btn-chip {
    display: inline-block;
    background: #E8F3D8;
    color: #173F35;
    border: 1px solid #BBD892;
    font-weight: 700;
    font-size: 7.6pt;
    padding: 0 5px;
    border-radius: 4px;
    direction: ltr;
    unicode-bidi: isolate;
  }
  .demo-tip {
    margin-top: 4px;
    background: #FEF6E6;
    border: 1px solid #F3D496;
    border-radius: 5px;
    padding: 4px 7px;
    font-size: 8pt;
    color: #6B4203;
  }

  /* Matrix / Table */
  table {
    width: 100%;
    border-collapse: collapse;
    font-size: 7.9pt;
    margin: 4px 0 4px;
    break-inside: avoid;
  }
  th {
    background: #173F35;
    color: #FFFFFF;
    font-weight: 700;
    text-align: right;
    padding: 4.5px 7px;
    border: 1px solid #173F35;
  }
  td {
    padding: 4px 7px;
    border: 1px solid #D5DDD6;
    vertical-align: top;
  }
  tr:nth-child(even) td {
    background: #F7F9F6;
  }

  /* Q&A Boxes */
  .qa-card {
    background: #F6F5EF;
    border: 1px solid #D8D6CB;
    border-radius: 8px;
    padding: 5.5px 9px;
    margin-bottom: 5px;
    break-inside: avoid;
  }
  .qa-q {
    font-weight: 800;
    color: #173F35;
    font-size: 8.5pt;
    margin-bottom: 1.5px;
  }
  .qa-a {
    font-size: 8.05pt;
    color: #2A312D;
    margin: 0;
  }

  /* Checklist */
  .checklist {
    background: #102D27;
    color: #FFFFFF;
    border-radius: 9px;
    padding: 10px 13px;
    break-inside: avoid;
  }
  .checklist h3 {
    margin: 0 0 5px;
    color: #C7F36B;
    font-size: 9.6pt;
  }
  .checklist ul {
    margin: 0;
    padding-right: 18px;
    font-size: 8.2pt;
    color: #E7EFE9;
  }
  .checklist li {
    margin-bottom: 2.5px;
  }
  .checklist code {
    background: #19453B;
    color: #C7F36B;
    border-color: #2A6759;
  }

  .page-break {
    break-before: page;
  }
</style>
</head>
<body>

  <!-- HERO HEADER -->
  <div class="hero">
    <div class="hero-badge-row">
      <span class="badge-lime">AGRIPULSE DIGITAL TWIN • LIVE DEMO SCRIPT</span>
      <span class="badge-dark">Swagger: https://agripulse-production-b71c44e1.up.railway.app/docs</span>
    </div>
    <h1>دليل عرض <span>AgriPulse</span>: الصفحات، المميزات، ومسار البيانات الكامل</h1>
    <p>مرجع سريع ومرتّب لاجتماع عرض النظام (UI/UX + User Journey + End-to-End Data Flow + إجابات أسئلة المشرفين)</p>
  </div>

  <!-- SECTION 1: DATA FLOW -->
  <div class="sec-hdr">
    <h2>1. مسار البيانات الكامل في النظام (End-to-End Data Flow Architecture)</h2>
    <span class="tag">CROSS-DOMAIN CYBER-PHYSICAL SYSTEM</span>
  </div>

  <div class="flow-stack">
    <div class="flow-box">
      <div class="flow-box-title">
        <span>الطبقة الأولى: الميدان والهاردوير (Edge Sensors &amp; Camera Capture)</span>
        <span class="mono">ESP32 + Mobile/Laptop Cam</span>
      </div>
      <div class="flow-grid-2">
        <div class="sub-pill">
          <strong>Track A — حساسات الطلمبة (Predictive Maintenance)</strong>
          اهتزاز المحرك والكوبلنج (<code>2x ADXL345</code>: <code>s00</code>, <code>s13</code>)، تيار التشغيل (<code>ACS712 20A</code>: <code>s05</code>)، حرارة المحمل (<code>DS18B20</code>: <code>s40</code>)، ومعدل التدفق (<code>YF-S201B</code>: <code>s28</code>).
        </div>
        <div class="sub-pill">
          <strong>Track B — الزراعة والمناخ (Crop Vision + Context)</strong>
          صورة الورقة أو الثمرة من كاميرا المستخدم، رطوبة التربة (<code>Capacitive Soil v1.2</code>)، حرارة ورطوبة الجو (<code>DHT22</code>)، وحالة المطر (<code>Raindrop</code>).
        </div>
      </div>
    </div>

    <div class="arrow-down">▼ &nbsp; إرسال عبر HTTP JSON / Multipart Form &amp; WebSockets &nbsp; ▼</div>

    <div class="flow-box dark">
      <div class="flow-box-title">
        <span>الطبقة الثانية: بوابة الذكاء الموحدة على Railway (FastAPI Unified Gateway v3.0.0)</span>
        <span class="badge-dark">4 AI Engines Coupled</span>
      </div>
      <div class="flow-grid-4">
        <div class="sub-pill">
          <strong>1) محرك التنبؤ بالأعطال (/predict)</strong>
          <code>65-min Causal Buffer</code> ← حساب <code>28</code> ميزة زمنية ← نموذج <code>ExtraTreesClassifier</code> (أو <code>Relative Z-Score</code> في وضع <code>prototype</code>) + تثبيت إنذار <code>ANSI/ISA-18.2</code> (Warning <code>0.3017</code> لـ 5 د / Critical <code>0.3691</code> لـ 8 د) + حارس توقف الحساسات <code>std &lt; 1e-3</code>.
        </div>
        <div class="sub-pill">
          <strong>2) محرك العمر الافتراضي Model 3 (/rul)</strong>
          يتشارك نفس الـ Buffer مع <code>/predict</code>؛ يحسب تدهور <code>Weibull</code> (<span class="ltr">β=2.4, η=1850h</span>) لكل مكوّن فرعي، ويخرج نافذة <code>P10 / P50 / P90</code> ويحدد العنصر المختنق (Bottleneck Subsystem).
        </div>
        <div class="sub-pill">
          <strong>3) الرؤية الحاسوبية والربط الهيدروليكي (/api/v1/crop-scan)</strong>
          تشغيل نماذج <code>ONNX Runtime</code> (أمراض الأوراق <code>38-Class</code> + نضج الثمار)، ثم دالة <code>correlate_vision_with_hydraulics()</code> لربط الصورة بتدفق الطلمبة <code>s28</code> ورطوبة التربة والجو والمطر.
        </div>
        <div class="sub-pill">
          <strong>4) المساعد المعرفي RAG (/ai/chat &amp; /ai/work-order)</strong>
          يحقن حالة الطلمبة + <code>RUL</code> + آخر فحص <code>CV</code> + قراءات التربة، ثم يسترجع من <code>ChromaDB</code> وكتيبات <code>FMEA / ISO 10816</code> عبر <code>Llama-3.3 / Gemini</code> لإصدار تشخيص وأوامر شغل <code>LOTO</code>.
        </div>
      </div>
    </div>

    <div class="arrow-down">▼ &nbsp; حفظ دائم وإشعار فوري &nbsp; ▼</div>

    <div class="flow-box">
      <div class="flow-box-title">
        <span>الطبقة الثالثة والرابعة: التخزين السحابي، البث الحي، وواجهة المستخدم (Neon DB + React 18)</span>
        <span class="mono">Neon PostgreSQL + WS + Vite</span>
      </div>
      <div class="flow-grid-2">
        <div class="sub-pill">
          <strong>Neon PostgreSQL + WebSockets</strong>
          حفظ الطلمبات، القراءات، التنبيهات، فحوصات المحاصيل، وأوامر الصيانة، مع بث حي عبر <code>/ws/telemetry</code> و<code>/ws/alerts</code>.
        </div>
        <div class="sub-pill">
          <strong>React 18 Frontend (Dual Client + Fallback)</strong>
          اتصال مزدوج: <code>aiApiClient</code> موصل مباشرة على Railway للذكاء الاصطناعي والـ ONNX، و<code>apiClient</code> لبوابة البيانات مع <code>withMockFallback()</code> لعرض مستقر 100%.
        </div>
      </div>
    </div>
  </div>

  <!-- USER JOURNEY STRIP -->
  <div class="sec-hdr">
    <h2>2. رحلة المستخدم وترتيب شاشات الديمو (User Journey &amp; UI Walkthrough)</h2>
    <span class="tag">9 CORE SCREENS + LOGIN</span>
  </div>

  <div class="journey-strip">
    <span class="j-step accent">0. Login &amp; Tour</span><span class="j-arr">◀</span>
    <span class="j-step">1. Overview</span><span class="j-arr">◀</span>
    <span class="j-step">2. Live Operations</span><span class="j-arr">◀</span>
    <span class="j-step accent">3. Predictive &amp; RUL</span><span class="j-arr">◀</span>
    <span class="j-step">4. AI Diagnostics (RAG)</span><span class="j-arr">◀</span>
    <span class="j-step accent">5. Field Vision (CV)</span><span class="j-arr">◀</span>
    <span class="j-step">6. Pump Assets</span><span class="j-arr">◀</span>
    <span class="j-step">7. Maintenance</span><span class="j-arr">◀</span>
    <span class="j-step">8. Analytics</span><span class="j-arr">◀</span>
    <span class="j-step">9. Settings</span>
  </div>

  <!-- SCREEN 0 -->
  <div class="page-card">
    <div class="page-head">
      <span class="page-title">0. شاشة الدخول + الشريط العلوي والقائمة الجانبية (Shell &amp; Global Controls)</span>
      <span class="page-route">/login &amp; Global Nav</span>
    </div>
    <div class="page-role">الوظيفة: تأمين الجلسة، تهيئة المستخدم، والتنقل السريع والتحكم العام عبر القطاعات واللغات والتنبيهات.</div>
    <ul class="page-list">
      <li><strong>شاشة الدخول (<code>LoginScreen</code>):</strong> تبويب <code>Sign In</code> / <code>Create Account</code>، وزر الدخول السريع للديمو <span class="btn-chip">Explore as Lead Engineer (Tariq Mansour)</span>، ورابط <span class="btn-chip">Preview Living Intelligence Tour</span> لعرض جولة الـ 3 خطوات.</li>
      <li><strong>الشريط العلوي (<code>TopNavbar</code>):</strong>
        <span class="btn-chip">Sector Switcher</span> للتبديل بين <code>All Sectors (18 Pumps)</code> أو قطاع محدد (<code>Delta-7</code> / <code>Alpha-3</code> / <code>Gamma-12</code>)، مؤشر <code>Gateway Connectivity</code>، زر <span class="btn-chip">Tour</span> لإعادة الجولة، وجرس التنبيهات الذي يفتح نافذة التحقيق <code>RadarInvestigationModal</code> وبداخلها زر <span class="btn-chip">Ask Copilot</span>.
      </li>
      <li><strong>تبديل اللغات (<code>Sidebar</code>):</strong> دعم 5 لغات (<code>English</code>، <strong><code>العربية</code> مع قلب الاتجاه RTL تلقائياً</strong>، <code>Français</code>، <code>Deutsch</code>، <code>Kiswahili</code>).</li>
    </ul>
  </div>

  <!-- SCREEN 1 -->
  <div class="page-card highlight">
    <div class="page-head">
      <span class="page-title">1. الرئيسية — Overview (لوحة القيادة والتوأم الرقمي)</span>
      <span class="page-route">/  |  /overview</span>
    </div>
    <div class="page-role">الوظيفة: نقطة الانطلاق للمهندس لمتابعة صحة الأسطول لحظياً وتحديد المضخة الحرجة عبر التوأم الرقمي.</div>
    <ul class="page-list">
      <li><strong>مؤشرات الأسطول (<code>Fleet Operational State</code>):</strong> عدد الأصول، إجمالي التدفق (<code>L/min</code>)، الحمل (<code>kW</code>)، نسبة السليم، والبانر الأحمر لحالة <code>P-04 Bearing Cavitation (RUL: 38h)</code> مع زر <span class="btn-chip">Inspect Risk</span> + شريط <code>Fleet Reliability Proportion</code>.</li>
      <li><strong>التوأم الرقمي التفاعلي (<code>CAD PumpSchematic</code>):</strong> بدّل أي مضخة من قائمة <code>Monitored Assets</code> على اليمين (مثلاً <code>P-01</code> السليمة vs <code>P-04</code> الحرجة) ليتغير الرسم الهندسي ويظهر توهج الإنذار الأحمر على الكرسي المتعطل.</li>
      <li><strong>منحنى 24 ساعة + <code>Intelligence Briefing</code>:</strong> اضغط على مجسات الرسم (<span class="btn-chip">VIB</span> <span class="btn-chip">BAR</span> <span class="btn-chip">TEMP</span> <span class="btn-chip">AMPS</span>) أو التابات لتحديث رسم <code>Recharts</code> مع خط الحد الدولي <code>ISO ZONE C (4.5 mm/s)</code>، وفي الأسفل سجل الأحداث <code>Chronological Activity Stream</code>.</li>
    </ul>
  </div>

  <!-- SCREEN 2 -->
  <div class="page-card">
    <div class="page-head">
      <span class="page-title">2. العمليات الحية — Live Operations (مصفوفة مراقبة SCADA)</span>
      <span class="page-route">/operations  (Badge: 18)</span>
    </div>
    <div class="page-role">الوظيفة: جدول تشغيلي تفصيلي لكل المضخات مع فحص فوري ومحاكاة تحكم VFD آمنة.</div>
    <ul class="page-list">
      <li><strong>فلترة سريعة:</strong> بحث بالاسم/الموديل + قوائم تصفية حسب <code>Sector</code> و<code>Status</code> (<code>CRITICAL</code> / <code>WARNING</code> / <code>HEALTHY</code> / <code>STANDBY</code>).</li>
      <li><strong>الدرج الجانبي (<code>Pump Inspection Drawer</code>):</strong> بالضغط على أي صف أو <span class="btn-chip">Inspect</span> يفتح درج يعرض القراءات + سلايدر تردد الـ <code>VFD (30–60 Hz)</code> + زر <span class="btn-chip">Simulate Motor Trip / Stop</span> مع نافذة <strong>تأكيد أمان (<code>Safety Confirmation</code>)</strong> توضح عزل التحكم الفيزيائي، واختصارات إلى <code>View RUL Forecast</code> و<code>AI Diagnosis</code>.</li>
    </ul>
  </div>

  <!-- SCREEN 3 -->
  <div class="page-card highlight">
    <div class="page-head">
      <span class="page-title">3. الذكاء التنبؤي — Predictive Intelligence (القلب التنبؤي وموديل RUL)</span>
      <span class="page-route">/predictive  (Badge: RUL)</span>
    </div>
    <div class="page-role">الوظيفة: عرض أولويات الخطر، منحنى العمر الافتراضي Weibull، وتشغيل التنبؤ الحي على السيرفر.</div>
    <ul class="page-list">
      <li><strong>ترتيب الأصول الأعلى خطورة (<code>Ranked At-Risk Assets</code>):</strong> مرتبة تنازلياً حسب أقل ساعات عمر متبقية.</li>
      <li><strong>منحنى <code>Weibull RUL</code> وقطع الغيار:</strong> يوضح هبوط نسبة الصحة مع ساعات التشغيل الحالية وخط الـ <code>38h THRESHOLD</code>، وبأسفله قائمة قطع الغيار (مثل <code>SKF 6312 Bearing</code> و<code>Viton Seal Kit</code>) وزمن التوقف وبروتوكول <code>LOTO</code>.</li>
      <li><strong>كارت المحرك الحي (<code>Live Causal AI Engine</code>):</strong> يعرض العتبات المعايرة (<code>0.3017 / 0.3691</code>) وبه زر <span class="btn-chip">Test Live Inference (/predict)</span> الذي يرسل القراءات لايف إلى Railway ويعرض التصنيف الفوري، معامل الصحة، درجة الخطر، الـ <code>Weibull RUL</code>، والحساس المتسبب في العطل.</li>
      <li><strong>الخط الزمني للتدخلات (<code>Prescriptive Intervention Timeline</code>):</strong> 4 مراحل زمنية (<code>0–12h</code> ← <code>180h</code>) مع أزرار <span class="btn-chip">Create Work Order</span>.</li>
    </ul>
    <div class="demo-tip"><strong>لقطة الديمو الأهم:</strong> اضغط <span class="btn-chip">Test Live Inference (/predict)</span> أمام المشرف ليظهر الرد الحي من سيرفر Railway فوراً على الشاشة.</div>
  </div>

  <!-- SCREEN 4 -->
  <div class="page-card">
    <div class="page-head">
      <span class="page-title">4. التشخيص الذكي — AI Diagnostics (مساعد RAG ومراجع OEM)</span>
      <span class="page-route">/diagnostics  (Badge: RAG)</span>
    </div>
    <div class="page-role">الوظيفة: حوار فني مدعوم بمستندات الكتيبات ومعايير الفحص الهندسية لتفسير العطل وخطوات الإصلاح.</div>
    <ul class="page-list">
      <li><strong>المسار الأيسر (<code>AgriPulse Diagnostic Terminal</code>):</strong> متصل بـ <code>Cloud RAG Live (Gemini + Groq)</code> عبر <code>/ai/chat</code>؛ اختر الطلمبة من الأعلى واضغط أي من الـ 4 أسئلة المقترحة الجاهزة (مثل <em>Diagnose Bearing Vibration on P-04</em> أو <em>LOTO Safety Protocol</em>) للحصول على تشخيص فوري مرتبط بالحالة.</li>
      <li><strong>المسار الأيمن (<code>ISO 10816 Diagnostic Sheet</code>):</strong> يعرض الأدلة المقاسة (<code>1,480 Hz Acoustic Peak</code>)، الأسباب الجذرية المرتبة بالنسب (<code>88%</code>، <code>65%</code>)، المقتطفات المرجعية المسترجعة من <code>/assistant/documents</code>، وقائمة <code>LOTO</code> الإلزامية مع زر <span class="btn-chip">Copy</span>.</li>
    </ul>
  </div>

  <!-- SCREEN 5 -->
  <div class="page-card highlight">
    <div class="page-head">
      <span class="page-title">5. الرؤية الحاسوبية للمحاصيل — Field Vision &amp; Agro-Hydraulic Correlator</span>
      <span class="page-route">/field-vision  (Badge: YOLO)</span>
    </div>
    <div class="page-role">الوظيفة: فحص الأوراق والثمار بالرؤية الحاسوبية وربط النتيجة بحالة المضخة وحساسات التربة لتحديد السبب الجذري.</div>
    <ul class="page-list">
      <li><strong>اختيار المهمة والمضخة:</strong> بدّل بين <span class="btn-chip">Leaf Pathology</span> (38 فئة PlantVillage ONNX) و<span class="btn-chip">Fruit Ripeness</span> (نضج الثمار ONNX)، وحدد المضخة المرتبطة (<code>P-04</code> / <code>P-03</code> / <code>P-01</code>).</li>
      <li><strong>3 طرق للعرض:</strong> عينات جاهزة (<span class="btn-chip">Preset Benchmarks</span>) + إظهار/إخفاء المربعات (<span class="btn-chip">Annotations Active</span>)، أو رفع صورة (<span class="btn-chip">Upload Image</span>)، أو تشغيل كاميرا الموبايل/اللابتوب مباشرة (<span class="btn-chip">Live Camera</span> + <code>Flip</code> + <code>Capture &amp; Analyze</code>) عبر <code>POST /api/v1/crop-scan</code>.</li>
    </ul>
    <table>
      <thead>
        <tr>
          <th style="width:24%">النتيجة البصرية (CV)</th>
          <th style="width:36%">حالة المضخة والبيئة (ESP32 Sensors)</th>
          <th style="width:40%">قرار الـ Correlator والأكشن التلقائي</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td>ورقة سليمة (Healthy)</td>
          <td>تدفق طبيعي ورطوبة طبيعية</td>
          <td><code>NOMINAL_CROP_CANOPY</code> — الاستمرار على جدول الري.</td>
        </tr>
        <tr>
          <td>ذبول / مرض + جفاف</td>
          <td>نقص تدفق (<code>s28</code>) أو عطل مضخة + تربة جافة</td>
          <td><code>IRRIGATION_FAILURE_PUMP_FAULT</code> — إنذار للمضخة + فتح أمر شغل P1 إذا كانت Critical.</td>
        </tr>
        <tr>
          <td>بقع / آفات / فطريات</td>
          <td>تدفق المضخة سليم + رطوبة جو &gt; 75%</td>
          <td><code>BIOTIC_FUNGAL_OR_PEST_INFECTION</code> — تبرئة المضخة والتوصية بعلاج فطري/حشري.</td>
        </tr>
        <tr>
          <td>أعراض رطوبة زائدة</td>
          <td>رطوبة تربة &ge; 70% + حساس المطر نشط</td>
          <td><code>NATURAL_RAIN_SATURATION</code> — إيقاف الري مؤقتاً لمنع تعفن الجذور.</td>
        </tr>
      </tbody>
    </table>
  </div>

  <!-- SCREEN 6, 7, 8, 9 -->
  <div class="page-card">
    <div class="page-head">
      <span class="page-title">6. سجل الأصول والمواصفات الهندسية — Pump Assets</span>
      <span class="page-route">/assets</span>
    </div>
    <ul class="page-list">
      <li>بحث واختيار أي مضخة لعرض <code>Asset Specification Sheet</code> كامل (الموديل، الرقم التسلسلي، القدرة <code>kW/HP</code>، الرفع التصميمي <code>68.5m</code>، قطر المروحة <code>185mm</code>، ساعات التشغيل، وحدود الإنذار المعايرة <code>4.5 / 7.1 mm/s</code>، <code>88°C</code>، <code>30A</code>) مع زر <span class="btn-chip">Export Engineering Datasheet</span> للطباعة.</li>
    </ul>
  </div>

  <div class="page-card">
    <div class="page-head">
      <span class="page-title">7. الصيانة وأوامر الشغل — Maintenance &amp; Work Orders</span>
      <span class="page-route">/maintenance  (Badge: P1)</span>
    </div>
    <ul class="page-list">
      <li>فلاتر الحالة (<code>ALL</code>, <code>SCHEDULED</code>, <code>IN PROGRESS</code>, <code>BACKLOG</code>, <code>VERIFIED</code>).</li>
      <li>إنشاء تلقائي بالذكاء الاصطناعي عبر زر <span class="btn-chip">AI Draft Work Order (RAG)</span> (يتصل بـ <code>/ai/work-order</code> وينشئ أمراً متكاملاً بخطوات <code>LOTO</code> وقطع الغيار)، أو إنشاء يدوي عبر <span class="btn-chip">Create Work Order</span>، وتحديث الحالة عبر <span class="btn-chip">Mark Verified</span>.</li>
    </ul>
  </div>

  <div class="page-card">
    <div class="page-head">
      <span class="page-title">8 و 9. التحليلات الهندسية والإعدادات — Analytics &amp; Settings</span>
      <span class="page-route">/analytics  |  /settings</span>
    </div>
    <ul class="page-list">
      <li><strong><code>Analytics</code>:</strong> فلاتر (<code>7D/30D/90D/1Y</code>) + <span class="btn-chip">Export CSV</span>، 4 مؤشرات اعتمادية (<code>MTBF 4,820h</code>، <code>MTTR 3.4h</code>، <code>Fleet Efficiency 84.6%</code>، <code>Throttling Loss 11.2%</code>)، ومنحنى <code>Hydraulic QH Curve</code> (فاقد 6 متر عند <code>P-04</code>) ومنحنى <code>Energy Intensity (kWh/1000m³)</code>.</li>
      <li><strong><code>Settings</code>:</strong> ضبط حدود <code>ISO 10816-3</code> (<code>Zone C 4.5</code> / <code>Zone D 7.1 mm/s</code>) مع تحقق برمجي يمنع تخطي التحذير للخطر، ومعدل أخذ العينات (<code>1000 / 2500 / 10000 ms</code>)، وبريد الطوارئ و<code>SCADA Webhook URL</code> ثم الحفظ في <code>Neon DB</code>.</li>
    </ul>
  </div>

  <!-- SECTION 3: Q&A AND CHECKLIST -->
  <div class="sec-hdr">
    <h2>3. إجابات الأسئلة المتوقعة من المشرف + قائمة تجهيز ما قبل الاجتماع</h2>
    <span class="tag">DEFENSE Q&amp;A &amp; CHECKLIST</span>
  </div>

  <div class="qa-card">
    <div class="qa-q">س1: هل الموقع ده مجرّد واجهة Static / Mock ولا فيه نماذج AI حقيقية شغالة؟</div>
    <p class="qa-a">شغال AI حقيقي لايف على Railway: زر <code>Test Live Inference (/predict)</code> يكلم <code>ExtraTrees + Weibull RUL</code>، وشات <code>AI Diagnostics</code> يكلم <code>Llama-3.3 / Gemini + RAG</code>، وصفحة <code>Field Vision</code> تشغل نماذج <code>ONNX Runtime</code> لصور الأوراق والثمار، وزر <code>AI Draft Work Order</code> يولد أوامر صيانة حقيقية. والبيانات المرجعية للأسطول في الخلفية معايرة بمعيار <code>ISO 10816-3</code> وتعمل كـ Fallback آمن لو تعذر الاتصال (موسومة بشفافية بـ <code>BENCHMARK_FIXTURE</code>).</p>
  </div>

  <div class="qa-card">
    <div class="qa-q">س2: ما الرابط الفعلي بين صيانة المضخة (ML) وبين أمراض النباتات (CV)؟</div>
    <p class="qa-a">الربط مزدوج: هاردوير عبر حساس التدفق المشترك <code>YF-S201B (sensor_28)</code>، وبرمجياً عبر <code>Agro-Hydraulic Correlator (cv/correlator.py)</code> التي تدمج نتيجة الرؤية الحاسوبية مع ضغط وتدفق المضخة وحساسات التربة والمطر لتفريق عطش النبات الناتج عن عطل المضخة عن الإصابة الفطرية/الحشرية.</p>
  </div>

  <div class="qa-card">
    <div class="qa-q">س3: كيف ينتقل النموذج من بيانات مضخة صناعية ضخمة إلى مضخة الـ 12V الصغيرة (Benchtop)؟</div>
    <p class="qa-a">المحرك يدعم وضعين عبر حقل <code>mode</code>: الوضع الصناعي <code>industrial</code> ووضع البروتوتايب <code>prototype</code>، وفيه يطبق المحرك <code>Self-Calibrating Relative Z-Score Normalization</code> على نافذة الـ <code>61</code> عينة لمراقبة الانحرافات النسبية وحارس انقطاع الحساسات بدلاً من القيم المطلقة للمضخات الكبيرة.</p>
  </div>

  <div class="checklist">
    <h3>قائمة فحص سريعة في 30 ثانية قبل مشاركة الشاشة</h3>
    <ul>
      <li><strong>1)</strong> افتح واجهة الموقع في تبويب متصفح جاهز على <code>/overview</code> (أو <code>/login</code> لو حابب تبدأ بتجربة الدخول الفوري).</li>
      <li><strong>2)</strong> افتح تبويب ثاني فيه الـ Swagger الحي للتيست: <code>https://agripulse-production-b71c44e1.up.railway.app/docs</code></li>
      <li><strong>3)</strong> جهّز صورة ورقة نبات أو ثمرة على سطح المكتب لرفعها مباشرة في شاشة <code>Field Vision</code> قدام المشرف.</li>
      <li><strong>4)</strong> تأكد من اختبار أزرار اللايف الثلاثة وقت العرض: <code>Test Live Inference (/predict)</code>، سؤال مقترح في <code>AI Diagnostics</code>، و<code>AI Draft Work Order (RAG)</code> في الصيانة.</li>
    </ul>
  </div>

</body>
</html>
"""


def build_pdf() -> None:
    TEMP_HTML.parent.mkdir(parents=True, exist_ok=True)
    OUT_PDF.parent.mkdir(parents=True, exist_ok=True)
    TEMP_HTML.write_text(HTML_CONTENT, encoding="utf-8")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(TEMP_HTML.as_uri(), wait_until="load")
        page.pdf(
            path=str(OUT_PDF),
            format="A4",
            print_background=True,
            display_header_footer=True,
            header_template="<span></span>",
            footer_template=(
                '<div style="width:100%;font-size:8px;color:#6B726D;padding:0 14mm;'
                'display:flex;justify-content:space-between;font-family:Segoe UI,Tahoma,sans-serif;">'
                '<span>AgriPulse v3.0 — Live Demo &amp; Data Flow Guide</span>'
                '<span>Page <span class="pageNumber"></span> / <span class="totalPages"></span></span>'
                "</div>"
            ),
            margin={"top": "9mm", "right": "10mm", "bottom": "12mm", "left": "10mm"},
        )
        browser.close()

    if TEMP_HTML.exists():
        TEMP_HTML.unlink()

    print(f"SUCCESS: Generated {OUT_PDF} ({OUT_PDF.stat().st_size} bytes)")


if __name__ == "__main__":
    build_pdf()
