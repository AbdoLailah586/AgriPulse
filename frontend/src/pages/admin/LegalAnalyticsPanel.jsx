import React, { useState, useEffect } from 'react';
import { Scale, Save, FileText } from 'lucide-react';
import adminService from '../../services/api/adminService';

export default function LegalAnalyticsPanel({ customForm, isAr = true, onSaved, onNotify }) {
    const initialLegal = customForm?.customConfig?.legalInfo || {};
    const initialPolicies = customForm?.customConfig?.policyPages || {};
    const initialGa4 = customForm?.customConfig?.ga4MeasurementId || '';

    const [commercialRegister, setCommercialRegister] = useState(initialLegal.commercialRegister || '');
    const [taxId, setTaxId] = useState(initialLegal.taxId || '');
    const [dpoContactEmail, setDpoContactEmail] = useState(initialLegal.dpoContactEmail || '');
    const [dataRetentionDays, setDataRetentionDays] = useState(String(initialLegal.dataRetentionDays || 180));
    const [ga4MeasurementId, setGa4MeasurementId] = useState(initialGa4);
    const [privacyHeading, setPrivacyHeading] = useState(initialPolicies.privacyHeading || '');
    const [privacyBody, setPrivacyBody] = useState(initialPolicies.privacyBody || '');
    const [termsHeading, setTermsHeading] = useState(initialPolicies.termsHeading || '');
    const [termsBody, setTermsBody] = useState(initialPolicies.termsBody || '');
    const [saving, setSaving] = useState(false);

    useEffect(() => {
        const lg = customForm?.customConfig?.legalInfo || {};
        const pl = customForm?.customConfig?.policyPages || {};
        setCommercialRegister(lg.commercialRegister || '');
        setTaxId(lg.taxId || '');
        setDpoContactEmail(lg.dpoContactEmail || '');
        setDataRetentionDays(String(lg.dataRetentionDays || 180));
        setGa4MeasurementId(customForm?.customConfig?.ga4MeasurementId || '');
        setPrivacyHeading(pl.privacyHeading || '');
        setPrivacyBody(pl.privacyBody || '');
        setTermsHeading(pl.termsHeading || '');
        setTermsBody(pl.termsBody || '');
    }, [customForm]);

    const handleSave = async (e) => {
        e.preventDefault();
        setSaving(true);
        try {
            const nextCustomConfig = {
                ...(customForm?.customConfig || {}),
                ga4MeasurementId: ga4MeasurementId.trim(),
                legalInfo: {
                    commercialRegister: commercialRegister.trim(),
                    taxId: taxId.trim(),
                    dpoContactEmail: dpoContactEmail.trim(),
                    dataRetentionDays: Math.max(30, parseInt(dataRetentionDays, 10) || 180),
                },
                policyPages: {
                    privacyHeading: privacyHeading.trim(),
                    privacyBody: privacyBody.trim(),
                    termsHeading: termsHeading.trim(),
                    termsBody: termsBody.trim(),
                },
            };
            await adminService.updateCustomizations({ customConfig: nextCustomConfig });
            onNotify?.(isAr ? 'تم حفظ الإعدادات القانونية والتحليلات بنجاح.' : 'Legal & GA4 settings saved.');
            onSaved?.();
        } catch (err) {
            onNotify?.(err?.response?.data?.detail || 'Failed to save legal config');
        } finally {
            setSaving(false);
        }
    };

    return (
        <form onSubmit={handleSave} className="space-y-5">
            <div className="agri-card space-y-4">
                <div className="flex items-center gap-2 border-b border-[#F0EFEA] pb-3">
                    <Scale size={17} className="text-[#173F35]" />
                    <h3 className="text-sm font-extrabold text-[#173F35]" data-search-anchor="legal">
                        Legal Entity, Retention & Google Analytics (GA4)
                    </h3>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                    <div>
                        <label className="block font-bold mb-1">{isAr ? 'السجل التجاري (اختياري — يُعرض في /privacy)' : 'Commercial Register'}</label>
                        <input type="text" value={commercialRegister} onChange={(e) => setCommercialRegister(e.target.value)} className="w-full p-2.5 rounded-xl border border-[#D8D7CD] font-mono" placeholder={isAr ? 'يُترك فارغاً إن لم يوجد' : 'Optional'} />
                    </div>
                    <div>
                        <label className="block font-bold mb-1">{isAr ? 'الرقم الضريبي (اختياري)' : 'Tax Registration ID'}</label>
                        <input type="text" value={taxId} onChange={(e) => setTaxId(e.target.value)} className="w-full p-2.5 rounded-xl border border-[#D8D7CD] font-mono" placeholder={isAr ? 'يُترك فارغاً إن لم يوجد' : 'Optional'} />
                    </div>
                    <div>
                        <label className="block font-bold mb-1">{isAr ? 'بريد مسؤول الخصوصية (DPO)' : 'DPO Contact Email'}</label>
                        <input type="email" value={dpoContactEmail} onChange={(e) => setDpoContactEmail(e.target.value)} className="w-full p-2.5 rounded-xl border border-[#D8D7CD] font-mono" placeholder="privacy@agripulse.ai" />
                    </div>
                    <div>
                        <label className="block font-bold mb-1">{isAr ? 'مدة حفظ بيانات الزوار (بالأيام)' : 'Visitor Data Retention (Days)'}</label>
                        <input type="number" min={30} max={3650} value={dataRetentionDays} onChange={(e) => setDataRetentionDays(e.target.value)} className="w-full p-2.5 rounded-xl border border-[#D8D7CD] font-mono" />
                    </div>
                    <div className="md:col-span-2">
                        <label className="block font-bold mb-1">
                            Google Analytics 4 Measurement ID ({isAr ? 'لا يُحمّل قبل موافقة المستخدم الصريحة' : 'Opt-In Consent Gated'})
                        </label>
                        <input type="text" value={ga4MeasurementId} onChange={(e) => setGa4MeasurementId(e.target.value)} className="w-full p-2.5 rounded-xl border border-[#D8D7CD] font-mono" placeholder="G-XXXXXXXXXX" />
                    </div>
                </div>
            </div>

            <div className="agri-card space-y-4">
                <div className="flex items-center gap-2 border-b border-[#F0EFEA] pb-3">
                    <FileText size={17} className="text-[#173F35]" />
                    <h3 className="text-sm font-extrabold text-[#173F35]" data-search-anchor="policies">
                        Editable Policy Pages Content
                    </h3>
                </div>

                <div className="space-y-3 text-xs">
                    <div>
                        <label className="block font-bold mb-1">{isAr ? 'عنوان سياسة الخصوصية' : 'Privacy Policy Heading'}</label>
                        <input type="text" value={privacyHeading} onChange={(e) => setPrivacyHeading(e.target.value)} className="w-full p-2.5 rounded-xl border border-[#D8D7CD]" />
                    </div>
                    <div>
                        <label className="block font-bold mb-1">{isAr ? 'نص سياسة الخصوصية (يُترك فارغاً لاستخدام النص القانوني الافتراضي)' : 'Privacy Policy Text'}</label>
                        <textarea rows={4} value={privacyBody} onChange={(e) => setPrivacyBody(e.target.value)} className="w-full p-2.5 rounded-xl border border-[#D8D7CD]" />
                    </div>
                    <div>
                        <label className="block font-bold mb-1">{isAr ? 'عنوان الشروط والأحكام' : 'Terms & Conditions Heading'}</label>
                        <input type="text" value={termsHeading} onChange={(e) => setTermsHeading(e.target.value)} className="w-full p-2.5 rounded-xl border border-[#D8D7CD]" />
                    </div>
                    <div>
                        <label className="block font-bold mb-1">{isAr ? 'نص الشروط والأحكام' : 'Terms & Conditions Body'}</label>
                        <textarea rows={4} value={termsBody} onChange={(e) => setTermsBody(e.target.value)} className="w-full p-2.5 rounded-xl border border-[#D8D7CD]" />
                    </div>
                </div>

                <div className="flex justify-end">
                    <button type="submit" disabled={saving} className="px-5 py-2.5 rounded-xl bg-[#173F35] text-white text-xs font-bold flex items-center gap-1.5">
                        <Save size={14} /> <span>{saving ? (isAr ? 'جاري الحفظ...' : 'Saving...') : (isAr ? 'حفظ السياسات والإعدادات القانونية' : 'Save Legal & Policy Pages')}</span>
                    </button>
                </div>
            </div>
        </form>
    );
}
