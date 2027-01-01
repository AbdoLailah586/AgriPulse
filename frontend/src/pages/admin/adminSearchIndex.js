/**
 * AgriPulse Admin Deep Global Search Index & Arabic Normalization Utilities
 * Mirrors joe-store's Arabic/English normalization: hamzas, taa marbouta, alif maqsura,
 * Arabic-Indic digits, diacritics, and punctuation stripping.
 */

export function normalizeAdminQuery(raw) {
    return String(raw || '')
        .trim()
        .toLowerCase()
        .replace(/[٠-٩]/g, (d) => String('٠١٢٣٤٥٦٧٨٩'.indexOf(d)))
        .replace(/[\u064B-\u065F\u0670\u0640]/g, '')
        .replace(/[أإآٱ]/g, 'ا')
        .replace(/ة/g, 'ه')
        .replace(/ى/g, 'ي')
        .replace(/[^\p{L}\p{N}\s]+/gu, ' ')
        .replace(/\s+/g, ' ')
        .trim();
}

export const ADMIN_DEEP_SEARCH_INDEX = [
    {
        id: 'ov-kpis',
        section: 'overview',
        labelAr: 'مؤشرات الأداء المباشرة ومصادر الزيارات',
        labelEn: 'Live Fleet & Traffic KPIs',
        matchText: 'Visitor Acquisition Sources',
        keywords: 'احصائيات نظرة عامة زوار مصادر جوجل فيسبوك analytics overview kpis',
    },
    {
        id: 'vis-cookies',
        section: 'visitors',
        labelAr: 'سجل الكوكيز والزوار والبحث والتصدير',
        labelEn: 'Visitor Cookies, Dwell Time & Safe CSV Export',
        matchText: 'Anonymous & Authenticated Cookie Sessions',
        keywords: 'كوكيز زوار مسار تتبع تصدير csv cookies visitors anonymous sessions',
    },
    {
        id: 'usr-manage',
        section: 'users',
        labelAr: 'الحسابات والصلاحيات وحماية المالك',
        labelEn: 'User Accounts, Roles & Section RBAC',
        matchText: 'Registered Platform Accounts',
        keywords: 'مستخدمين صلاحيات ادمن حسابات انشاء حذف rbac roles permissions users',
    },
    {
        id: 'bill-mrr',
        section: 'billing',
        labelAr: 'الاشتراكات والمدفوعات الشهرية (MRR)',
        labelEn: 'Subscriptions, Paying Accounts & Billing Ledger',
        matchText: 'Record Subscription Payment',
        keywords: 'فواتير مدفوعات باقات اشتراك فلوس mrr billing payments invoices',
    },
    {
        id: 'sec-totp',
        section: 'security',
        labelAr: 'المصادقة الثنائية TOTP 2FA وتسجيل الخروج الشامل',
        labelEn: 'Two-Factor Authentication (TOTP) & Logout All Devices',
        matchText: 'Two-Factor Authentication (TOTP 2FA)',
        keywords: 'مصادقة ثنائية رمز تحقق باركود خروج كل الاجهزة totp 2fa authenticator logout',
    },
    {
        id: 'sec-alerts',
        section: 'security',
        labelAr: 'تنبيهات الأمان ومراقب الـ Watchdog',
        labelEn: 'Operational & Security System Alerts',
        matchText: 'System & Watchdog Operational Alerts',
        keywords: 'تنبيهات امان اخطاء عميل بطء brute force security alerts watchdog',
    },
    {
        id: 'sec-breach',
        section: 'security',
        labelAr: 'بلاغات تسريب البيانات (مهلة 48 ساعة) وسجل المراجعة',
        labelEn: '48h Data Breach Reports & Audit Trail',
        matchText: '48h Data Breach Reports',
        keywords: 'تسريب بيانات بلاغ اختراق خصوصية تدقيق 48 ساعة breach audit logs',
    },
    {
        id: 'wa-config',
        section: 'whatsapp',
        labelAr: 'ربط سيرفر WhatsApp Pro ورقم استلام التنبيهات',
        labelEn: 'WhatsApp Pro Server & Alert Phone Configuration',
        matchText: 'WhatsApp Pro Alert Integration',
        keywords: 'واتساب تنبيهات رقم موبايل اشعارات سيرفر whatsapp pro alerts phone',
    },
    {
        id: 'wa-test',
        section: 'whatsapp',
        labelAr: 'اختبار إرسال رسالة واتساب وسجل الإشعارات',
        labelEn: 'Send Test WhatsApp Alert & Delivery Logs',
        matchText: 'Send Test WhatsApp Message',
        keywords: 'تجربة اختبار رسالة واتساب سجل delivery logs test whatsapp',
    },
    {
        id: 'cust-brand',
        section: 'customize',
        labelAr: 'العلامة التجارية والألوان والبنر وإتاحة التسجيل',
        labelEn: 'Site Branding, Maintenance Mode & Feature Flags',
        matchText: 'Site Identity & Access Switches',
        keywords: 'تخصيص الوان عنوان شعار صيانة تسجيل كوكيز banner branding customize',
    },
    {
        id: 'cust-nav',
        section: 'customize',
        labelAr: 'التحكم في قائمة التنقل والصفحات الظاهرة',
        labelEn: 'Navigation Sidebar Items & Visibility',
        matchText: 'Sidebar Navigation Control',
        keywords: 'قائمة جانبية اخفاء اظهار روابط nav items',
    },
    {
        id: 'leg-entity',
        section: 'legal',
        labelAr: 'السجل التجاري والرقم الضريبي وبيانات مسؤول الخصوصية (DPO)',
        labelEn: 'Legal Info: Commercial Register, Tax ID & DPO',
        matchText: 'Legal Entity, Retention & Google Analytics (GA4)',
        keywords: 'سجل تجاري رقم ضريبي خصوصية شروط دبو الاحتفاظ ga4 commercial tax dpo legal',
    },
    {
        id: 'leg-policies',
        section: 'legal',
        labelAr: 'تعديل نص سياسة الخصوصية والشروط والأحكام',
        labelEn: 'Editable Privacy Policy & Terms Content',
        matchText: 'Editable Policy Pages Content',
        keywords: 'سياسة الخصوصية الشروط الاحكام قانوني privacy terms policies',
    },
    {
        id: 'hw-esp32',
        section: 'hardware',
        labelAr: 'أجهزة ESP32 المتصلة ومسح البيانات (Purge)',
        labelEn: 'Live ESP32 Hardware Nodes & Data Purge',
        matchText: 'Connected ESP32 Field Gateways',
        keywords: 'هاردوير حساسات مضخات مسح بيانات esp32 hardware purge',
    },
];

export function filterAdminSearchIndex(query, visibleSectionKeys = []) {
    const q = normalizeAdminQuery(query);
    if (!q) return [];
    const allowed = new Set(visibleSectionKeys);
    return ADMIN_DEEP_SEARCH_INDEX.filter((item) => {
        if (!allowed.has(item.section)) return false;
        const hay = normalizeAdminQuery(`${item.labelAr} ${item.labelEn} ${item.keywords}`);
        return q.split(' ').every((tok) => hay.includes(tok));
    }).slice(0, 12);
}
