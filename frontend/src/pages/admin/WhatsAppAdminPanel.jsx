import React, { useState, useEffect, useCallback } from 'react';
import { MessageCircle, Send, Save, CheckCircle2, RefreshCw } from 'lucide-react';
import adminService from '../../services/api/adminService';
import { TableSkeleton } from '../../components/Skeletons';

export default function WhatsAppAdminPanel({ isAr = true, onNotify }) {
    const [loading, setLoading] = useState(true);
    const [config, setConfig] = useState({
        enabled: true,
        url: '',
        email: '',
        password: '',
        hasPassword: false,
        adminPhone: '',
        autoAlertCritical: true,
        autoAlertSecurity: true,
    });
    const [logs, setLogs] = useState([]);
    const [testPhone, setTestPhone] = useState('');
    const [saving, setSaving] = useState(false);
    const [testing, setTesting] = useState(false);

    const loadWhatsApp = useCallback(async () => {
        setLoading(true);
        try {
            const res = await adminService.getWhatsAppOverview();
            const cfg = res?.data?.config || {};
            setConfig((prev) => ({
                ...prev,
                ...cfg,
                password: '',
            }));
            setTestPhone(cfg.adminPhone || '');
            setLogs(res?.data?.logs || []);
        } catch (err) {
            onNotify?.(err?.response?.data?.detail || 'Failed to load WhatsApp configuration');
        } finally {
            setLoading(false);
        }
    }, [onNotify]);

    useEffect(() => {
        loadWhatsApp();
    }, [loadWhatsApp]);

    const handleSave = async (e) => {
        e.preventDefault();
        setSaving(true);
        try {
            const payload = {
                enabled: Boolean(config.enabled),
                url: config.url,
                email: config.email,
                adminPhone: config.adminPhone,
                autoAlertCritical: Boolean(config.autoAlertCritical),
                autoAlertSecurity: Boolean(config.autoAlertSecurity),
            };
            if (config.password.trim()) {
                payload.password = config.password.trim();
            }
            await adminService.saveWhatsAppConfig(payload);
            onNotify?.(isAr ? 'تم حفظ إعدادات واتساب برو بأمان.' : 'WhatsApp Pro configuration saved.');
            loadWhatsApp();
        } catch (err) {
            onNotify?.(err?.response?.data?.detail || 'Failed to save WhatsApp config');
        } finally {
            setSaving(false);
        }
    };

    const handleTest = async () => {
        setTesting(true);
        try {
            const res = await adminService.testWhatsAppAlert({ to: testPhone });
            if (res?.success) {
                onNotify?.(isAr ? '✓ تم إرسال رسالة الاختبار على واتساب بنجاح!' : '✓ Test WhatsApp message sent cleanly!');
            } else {
                const reason = res?.result?.reason || 'not_configured_or_qr_needed';
                onNotify?.(isAr ? `تعذر الإرسال: ${reason}` : `Send failed: ${reason}`);
            }
            loadWhatsApp();
        } catch (err) {
            onNotify?.(err?.response?.data?.detail || 'WhatsApp test error');
        } finally {
            setTesting(false);
        }
    };

    if (loading) return <TableSkeleton rows={4} />;

    return (
        <div className="space-y-5">
            <form onSubmit={handleSave} className="agri-card space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#F0EFEA] pb-3">
                    <div className="flex items-center gap-2">
                        <MessageCircle size={17} className="text-[#173F35]" />
                        <h3 className="text-sm font-extrabold text-[#173F35]" data-search-anchor="whatsapp">
                            WhatsApp Pro Alert Integration
                        </h3>
                    </div>
                    <span className={`text-[0.68rem] font-bold px-2.5 py-1 rounded-full ${config.configured ? 'bg-[#DCE7D8] text-[#173F35]' : 'bg-[#FDF4E6] text-[#925805]'}`}>
                        {config.configured ? (isAr ? '✓ السيرفر مهيأ' : '✓ Configured') : (isAr ? 'بانتظار المتغيرات على Railway' : 'Configure Env or Override')}
                    </span>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                    <div>
                        <label className="block font-bold mb-1">WhatsApp Pro Server URL</label>
                        <input
                            type="url"
                            value={config.url || ''}
                            onChange={(e) => setConfig((c) => ({ ...c, url: e.target.value }))}
                            placeholder="https://your-whatsapp-pro.up.railway.app"
                            className="w-full p-2.5 rounded-xl border border-[#D8D7CD] font-mono"
                        />
                    </div>
                    <div>
                        <label className="block font-bold mb-1">{isAr ? 'رقم واتساب استلام التنبيهات' : 'Admin Recipient WhatsApp'}</label>
                        <input
                            type="text"
                            value={config.adminPhone || ''}
                            onChange={(e) => setConfig((c) => ({ ...c, adminPhone: e.target.value }))}
                            placeholder="20155..."
                            className="w-full p-2.5 rounded-xl border border-[#D8D7CD] font-mono"
                        />
                    </div>
                    <div>
                        <label className="block font-bold mb-1">Service Login Email / Phone</label>
                        <input
                            type="text"
                            value={config.email || ''}
                            onChange={(e) => setConfig((c) => ({ ...c, email: e.target.value }))}
                            className="w-full p-2.5 rounded-xl border border-[#D8D7CD] font-mono"
                        />
                    </div>
                    <div>
                        <label className="block font-bold mb-1">
                            Service Password {config.hasPassword && <span className="text-[#173F35]">({isAr ? 'محفوظ سراً' : 'saved securely'})</span>}
                        </label>
                        <input
                            type="password"
                            value={config.password}
                            onChange={(e) => setConfig((c) => ({ ...c, password: e.target.value }))}
                            placeholder={config.hasPassword ? '•••••••••••• (leave empty to keep)' : 'Enter password'}
                            className="w-full p-2.5 rounded-xl border border-[#D8D7CD]"
                        />
                    </div>
                </div>

                <div className="flex flex-wrap gap-4 text-xs">
                    <label className="flex items-center gap-2 font-semibold cursor-pointer">
                        <input type="checkbox" checked={Boolean(config.enabled)} onChange={(e) => setConfig((c) => ({ ...c, enabled: e.target.checked }))} />
                        <span>{isAr ? 'تفعيل إرسال تنبيهات الواتساب' : 'Enable WhatsApp Alerts'}</span>
                    </label>
                    <label className="flex items-center gap-2 font-semibold cursor-pointer">
                        <input type="checkbox" checked={Boolean(config.autoAlertSecurity)} onChange={(e) => setConfig((c) => ({ ...c, autoAlertSecurity: e.target.checked }))} />
                        <span>{isAr ? 'تنبيه فوري للأمان وبلاغات التسريب' : 'Security & Breach Instant Alerts'}</span>
                    </label>
                </div>

                <div className="flex justify-end">
                    <button type="submit" disabled={saving} className="px-4 py-2 rounded-xl bg-[#173F35] text-white text-xs font-bold flex items-center gap-1.5">
                        <Save size={14} /> <span>{saving ? (isAr ? 'جاري الحفظ...' : 'Saving...') : (isAr ? 'حفظ الإعدادات' : 'Save Config')}</span>
                    </button>
                </div>
            </form>

            {/* Test Alert & Logs */}
            <div className="agri-card space-y-4">
                <h3 className="text-sm font-extrabold text-[#173F35]" data-search-anchor="test-whatsapp">
                    Send Test WhatsApp Message
                </h3>
                <div className="flex flex-wrap items-center gap-2 text-xs">
                    <input
                        type="text"
                        value={testPhone}
                        onChange={(e) => setTestPhone(e.target.value)}
                        placeholder="0155..."
                        className="p-2.5 rounded-xl border border-[#D8D7CD] font-mono w-56"
                    />
                    <button type="button" disabled={testing} onClick={handleTest} className="px-4 py-2.5 rounded-xl bg-[#173F35] text-[#C7F36B] font-extrabold flex items-center gap-1.5">
                        {testing ? <RefreshCw size={14} className="animate-spin" /> : <Send size={14} />}
                        <span>{isAr ? 'إرسال رسالة اختبار بالعربي' : 'Send Plain Arabic Test'}</span>
                    </button>
                </div>

                <div className="space-y-2 max-h-64 overflow-y-auto pt-2 border-t border-[#F0EFEA]">
                    {logs.length === 0 ? (
                        <div className="text-xs text-[#858A80] text-center py-4">
                            {isAr ? 'لم يتم تسجيل إشعارات واتساب بعد.' : 'No WhatsApp notifications logged yet.'}
                        </div>
                    ) : (
                        logs.map((lg) => (
                            <div key={lg.id} className="p-2.5 rounded-xl bg-[#FAF9F5] border border-[#E6E5DC] text-xs flex items-start justify-between gap-2">
                                <div>
                                    <div className="font-mono font-bold text-[#173F35]">{lg.recipient} — {lg.category}</div>
                                    <div className="text-[#252B28] mt-0.5">{lg.messagePreview}</div>
                                </div>
                                <span className={`px-2 py-0.5 rounded-full text-[0.65rem] font-bold ${lg.status === 'sent' ? 'bg-[#DCE7D8] text-[#173F35]' : 'bg-[#FDECEC] text-[#9E1F1A]'}`}>
                                    {lg.status === 'sent' ? <CheckCircle2 size={11} className="inline mr-1" /> : null}
                                    {lg.status}
                                </span>
                            </div>
                        ))
                    )}
                </div>
            </div>
        </div>
    );
}
