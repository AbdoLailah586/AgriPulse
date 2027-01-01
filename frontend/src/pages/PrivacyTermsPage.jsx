import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { ShieldCheck, FileText, AlertTriangle, Check, ArrowLeft, Building2, Mail } from 'lucide-react';
import { useSiteConfig } from '../context/SiteConfigContext';
import apiClient from '../services/api/apiClient';
import { ENDPOINTS } from '../services/api/endpoints';
import authService from '../services/api/authService';

export default function PrivacyTermsPage({ mode = 'privacy' }) {
    const { customizations } = useSiteConfig();
    const user = authService.getCurrentUser();
    const legal = customizations?.customConfig?.legalInfo || {};
    const policies = customizations?.customConfig?.policyPages || {};

    const [lang, setLang] = useState(customizations?.defaultLanguage === 'ar' ? 'ar' : 'en');
    const [reporterEmail, setReporterEmail] = useState(user?.email || '');
    const [reporterName, setReporterName] = useState(user?.displayName || '');
    const [category, setCategory] = useState('suspected_leak');
    const [affectedScope, setAffectedScope] = useState('');
    const [description, setDescription] = useState('');
    const [submitting, setSubmitting] = useState(false);
    const [submitResult, setSubmitResult] = useState(null);
    const [submitError, setSubmitError] = useState('');

    const isAr = lang === 'ar';
    const isTerms = mode === 'terms';

    const handleBreachSubmit = async (e) => {
        e.preventDefault();
        setSubmitting(true);
        setSubmitError('');
        setSubmitResult(null);
        try {
            const res = await apiClient.post(ENDPOINTS.SECURITY.BREACH_REPORT, {
                reporterEmail,
                reporterName,
                category,
                affectedScope,
                description,
            });
            setSubmitResult(res.data?.data || { status: 'OPEN' });
            setDescription('');
            setAffectedScope('');
        } catch (err) {
            setSubmitError(err?.response?.data?.detail || err?.userMessage || 'Failed to submit report.');
        } finally {
            setSubmitting(false);
        }
    };

    return (
        <div dir={isAr ? 'rtl' : 'ltr'} className="max-w-4xl mx-auto space-y-6 py-4 px-2">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E6E5DC] pb-4">
                <div>
                    <Link to="/" className="inline-flex items-center gap-1.5 text-xs font-bold text-[#173F35] hover:underline mb-2">
                        <ArrowLeft size={14} />
                        <span>{isAr ? 'العودة للوحة الرئيسية' : 'Back to Dashboard'}</span>
                    </Link>
                    <h1 className="text-2xl md:text-3xl font-extrabold text-[#173F35] tracking-tight flex items-center gap-2">
                        {isTerms ? <FileText size={24} /> : <ShieldCheck size={24} />}
                        <span>
                            {isTerms
                                ? (isAr ? 'الشروط والأحكام وسياسة التشغيل' : 'Terms & Conditions')
                                : (isAr ? 'سياسة الخصوصية وحماية البيانات (DSAR)' : 'Privacy Policy & Data Protection')}
                        </span>
                    </h1>
                </div>
                <div className="flex items-center gap-2">
                    <button
                        type="button"
                        onClick={() => setLang((prev) => (prev === 'ar' ? 'en' : 'ar'))}
                        className="px-3 py-1.5 rounded-xl border border-[#D8D7CD] bg-white text-xs font-bold text-[#173F35]"
                    >
                        {isAr ? 'English' : 'العربية'}
                    </button>
                    <Link
                        to={isTerms ? '/privacy' : '/terms'}
                        className="px-3 py-1.5 rounded-xl bg-[#173F35] text-[#C7F36B] text-xs font-bold"
                    >
                        {isTerms ? (isAr ? 'سياسة الخصوصية' : 'Privacy Policy') : (isAr ? 'الشروط والأحكام' : 'Terms')}
                    </Link>
                </div>
            </div>

            {isTerms ? (
                <div className="agri-card space-y-4 text-sm leading-relaxed text-[#252B28]">
                    <h2 className="font-extrabold text-base text-[#173F35]">
                        {policies.termsHeading || (isAr ? 'نطاق الخدمة والسلامة الهندسية' : 'Service Scope & Engineering Safety')}
                    </h2>
                    <p className="whitespace-pre-line text-xs md:text-sm text-[#4A524D]">
                        {policies.termsBody ||
                            (isAr
                                ? 'منصة AgriPulse تقدم تحليلات تنبؤية وتشخيصاً ذكياً لمضخات الري والزراعة الذكية. قرارات الإيقاف أو التشغيل الميداني (LOTO و380V) تظل مسؤولية المهندس والفني المختص مع الالتزام بإجراءات السلامة الصناعية المعتمدة.\n\nيُحظر أي استخدام غير مصرح به أو محاولة فحص هجومي أو رفع ملفات غير صالحة على واجهات النظام.'
                                : 'AgriPulse provides predictive analytics and AI diagnostics for smart irrigation pump fleets. Field electrical isolation (LOTO 380V) and physical actuator operation remain the responsibility of authorized site engineers.\n\nUnauthorized access attempts, automated abuse, or uploading malformed payloads are strictly prohibited.')}
                    </p>
                </div>
            ) : (
                <div className="agri-card space-y-4 text-sm leading-relaxed text-[#252B28]">
                    <h2 className="font-extrabold text-base text-[#173F35]">
                        {policies.privacyHeading || (isAr ? 'كيف نجمع البيانات ونحميها؟' : 'Data Collection, Consent & Retention')}
                    </h2>
                    <p className="whitespace-pre-line text-xs md:text-sm text-[#4A524D]">
                        {policies.privacyBody ||
                            (isAr
                                ? `1. تقليل جمع البيانات (Data Minimization): نجمع فقط بيانات الحساب الضرورية للتشغيل والصلاحيات.\n2. الموافقة الصريحة (Explicit Opt-In): لا يتم تفعيل كوكيز التحليلات أو أدوات التتبع (مثل GA4) أو استخدام بياناتك في تحسين نماذج الذكاء الاصطناعي إلا بموافقتك الصريحة القابلة للإلغاء من صفحة الإعدادات.\n3. حقوق المستخدم (DSAR): يحق لك عرض وتصدير بياناتك بصيغة JSON أو حذف/إخفاء هويتك في أي وقت من صفحة /settings (مع مراعاة السجلات المحاسبية القانونية إن وجدت).\n4. مدة حفظ البيانات: يتم مراجعة السجلات المؤقتة والزيارات دوريّاً بحد حفظ أقصى (${Number(legal.dataRetentionDays || 180)} يوماً ما لم ينص القانون على خلاف ذلك).`
                                : `1. Data Minimization: AgriPulse collects only essential identity, role, and telemetry data.\n2. Explicit Opt-In: Non-essential analytics cookies and optional GA4 scripts remain disabled until you explicitly grant consent.\n3. User Rights (DSAR): Authenticated users can export their data as JSON or delete/anonymize their account directly from /settings.\n4. Data Retention: Operational visitor telemetry retention defaults to ${Number(legal.dataRetentionDays || 180)} days unless extended by statutory billing records.`)}
                    </p>
                </div>
            )}

            {/* Legal Entity & DPO Details (Admin Editable, Never Fake) */}
            <div className="agri-card space-y-3">
                <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#173F35] flex items-center gap-2">
                    <Building2 size={15} />
                    <span>{isAr ? 'البيانات التعريفية ومسؤول حماية البيانات' : 'Operator Legal & Privacy Contact'}</span>
                </h3>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
                    <div className="p-3 rounded-xl bg-[#FAF9F5] border border-[#E6E5DC]">
                        <div className="text-[#858A80] font-semibold">{isAr ? 'السجل التجاري' : 'Commercial Register'}</div>
                        <div className="font-mono font-bold text-[#173F35] mt-0.5">
                            {legal.commercialRegister || (isAr ? 'يُحدّث من لوحة الإدارة' : 'Configured by Admin')}
                        </div>
                    </div>
                    <div className="p-3 rounded-xl bg-[#FAF9F5] border border-[#E6E5DC]">
                        <div className="text-[#858A80] font-semibold">{isAr ? 'الرقم الضريبي' : 'Tax ID'}</div>
                        <div className="font-mono font-bold text-[#173F35] mt-0.5">
                            {legal.taxId || (isAr ? 'يُحدّث من لوحة الإدارة' : 'Configured by Admin')}
                        </div>
                    </div>
                    <div className="p-3 rounded-xl bg-[#FAF9F5] border border-[#E6E5DC]">
                        <div className="text-[#858A80] font-semibold flex items-center gap-1">
                            <Mail size={12} /> <span>{isAr ? 'مسؤول حماية البيانات (DPO)' : 'DPO Contact Email'}</span>
                        </div>
                        <div className="font-mono font-bold text-[#173F35] mt-0.5">
                            {legal.dpoContactEmail || customizations?.supportEmail || 'admin@agripulse.ai'}
                        </div>
                    </div>
                </div>
            </div>

            {/* 48-Hour Data Breach Incident Reporting Box */}
            <div className="agri-card border-2 border-[#E7A944]/40 space-y-4">
                <div className="flex items-start gap-3">
                    <div className="w-9 h-9 rounded-xl bg-[#FDF4E6] text-[#925805] flex items-center justify-center shrink-0">
                        <AlertTriangle size={18} />
                    </div>
                    <div>
                        <h3 className="text-sm font-extrabold text-[#173F35]">
                            {isAr ? 'صندوق الإبلاغ عن تسريب بيانات أو حادث أمني (استجابة خلال 48 ساعة)' : '48-Hour Security & Data Breach Report Box'}
                        </h3>
                        <p className="text-xs text-[#858A80] mt-0.5">
                            {isAr
                                ? 'يُرسل البلاغ فوراً لفريق الأمان والإدارة عبر لوحة المراقبة وتنبيهات الواتساب للمعالجة السريعة.'
                                : 'Reports notify administrators immediately inside the Security Dashboard and emergency alert channel.'}
                        </p>
                    </div>
                </div>

                {submitResult && (
                    <div className="p-3 rounded-xl bg-[#DCE7D8] border border-[#B5CDB0] text-xs text-[#173F35] font-bold flex items-center gap-2">
                        <Check size={15} />
                        <span>
                            {isAr
                                ? `تم تسجيل البلاغ بنجاح (مرجع: ${submitResult.id || 'مسجل'}). فريق الأمان سيتابع خلال 48 ساعة.`
                                : `Breach report recorded cleanly (Ref: ${submitResult.id || 'OPEN'}). 48h SLA tracking active.`}
                        </span>
                    </div>
                )}
                {submitError && (
                    <div className="p-3 rounded-xl bg-[#FDECEC] border border-[#F8B4B1] text-xs text-[#9E1F1A] font-semibold">
                        {submitError}
                    </div>
                )}

                <form onSubmit={handleBreachSubmit} className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                    <div>
                        <label className="block font-bold mb-1">{isAr ? 'البريد الإلكتروني للمُبلّغ' : 'Reporter Email'} *</label>
                        <input
                            type="email"
                            required
                            value={reporterEmail}
                            onChange={(e) => setReporterEmail(e.target.value)}
                            className="w-full p-2.5 rounded-xl border border-[#D8D7CD]"
                            placeholder="name@company.com"
                        />
                    </div>
                    <div>
                        <label className="block font-bold mb-1">{isAr ? 'الاسم (اختياري)' : 'Name (Optional)'}</label>
                        <input
                            type="text"
                            value={reporterName}
                            onChange={(e) => setReporterName(e.target.value)}
                            className="w-full p-2.5 rounded-xl border border-[#D8D7CD]"
                        />
                    </div>
                    <div>
                        <label className="block font-bold mb-1">{isAr ? 'تصنيف البلاغ' : 'Incident Category'}</label>
                        <select value={category} onChange={(e) => setCategory(e.target.value)} className="w-full p-2.5 rounded-xl border border-[#D8D7CD] bg-white">
                            <option value="suspected_leak">{isAr ? 'اشتباه تسريب بيانات' : 'Suspected Data Leak'}</option>
                            <option value="unauthorized_access">{isAr ? 'وصول غير مصرح به للحساب' : 'Unauthorized Account Access'}</option>
                            <option value="vulnerability">{isAr ? 'ثغرة أمنية مكتشفة' : 'Security Vulnerability Disclosure'}</option>
                            <option value="privacy_request">{isAr ? 'طلب خصوصية عاجل (DSAR)' : 'Urgent Privacy / DSAR Request'}</option>
                        </select>
                    </div>
                    <div>
                        <label className="block font-bold mb-1">{isAr ? 'النطاق أو الصفحة المتأثرة' : 'Affected Route / Scope'}</label>
                        <input
                            type="text"
                            value={affectedScope}
                            onChange={(e) => setAffectedScope(e.target.value)}
                            className="w-full p-2.5 rounded-xl border border-[#D8D7CD]"
                            placeholder="/login, /settings, API..."
                        />
                    </div>
                    <div className="md:col-span-2">
                        <label className="block font-bold mb-1">{isAr ? 'وصف الحادث أو التفاصيل' : 'Incident Details'} *</label>
                        <textarea
                            rows={3}
                            required
                            minLength={10}
                            value={description}
                            onChange={(e) => setDescription(e.target.value)}
                            className="w-full p-2.5 rounded-xl border border-[#D8D7CD]"
                            placeholder={isAr ? 'اشرح ما لاحظته بوضوح بدون إرسال كلمات مرور سرية...' : 'Describe what happened clearly without including secret passwords...'}
                        />
                    </div>
                    <div className="md:col-span-2 flex justify-end">
                        <button
                            type="submit"
                            disabled={submitting}
                            className="px-5 py-2.5 rounded-xl bg-[#925805] hover:bg-[#7A4904] text-white font-extrabold text-xs"
                        >
                            {submitting
                                ? (isAr ? 'جاري الإرسال...' : 'Submitting...')
                                : (isAr ? 'إرسال بلاغ أمني عاجل' : 'Submit 48h Security Report')}
                        </button>
                    </div>
                </form>
            </div>
        </div>
    );
}
