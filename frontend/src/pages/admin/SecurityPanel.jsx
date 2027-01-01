import React, { useState, useEffect, useCallback } from 'react';
import { Lock, ShieldAlert, CheckCircle2, LogOut, KeyRound, FileWarning, RefreshCw } from 'lucide-react';
import adminService from '../../services/api/adminService';
import authService from '../../services/api/authService';
import { TableSkeleton } from '../../components/Skeletons';

const SEVERITY_BADGE = {
    critical: 'bg-[#FDECEC] text-[#9E1F1A] border-[#F8B4B1]',
    error: 'bg-[#FDF4E6] text-[#925805] border-[#F5D8A3]',
    warn: 'bg-[#FEF9C3] text-[#854D0E] border-[#FDE047]',
    info: 'bg-[#DCE7D8] text-[#173F35] border-[#B5CDB0]',
};

export default function SecurityPanel({ isAr = true, onNotify }) {
    const [loading, setLoading] = useState(true);
    const [overview, setOverview] = useState({ alerts: [], breachReports: [], auditLogs: [], totpEnabled: false });
    const [totpSetup, setTotpSetup] = useState(null);
    const [totpCode, setTotpCode] = useState('');
    const [disableCode, setDisableCode] = useState('');
    const [busy, setBusy] = useState(false);

    const loadSecurity = useCallback(async () => {
        setLoading(true);
        try {
            const res = await adminService.getSecurityOverview();
            setOverview(res?.data || { alerts: [], breachReports: [], auditLogs: [], totpEnabled: false });
        } catch (err) {
            onNotify?.(err?.response?.data?.detail || 'Failed to load security panel');
        } finally {
            setLoading(false);
        }
    }, [onNotify]);

    useEffect(() => {
        loadSecurity();
    }, [loadSecurity]);

    const handleStartTotp = async () => {
        setBusy(true);
        try {
            const res = await authService.setupTotp();
            setTotpSetup(res?.data || null);
        } catch (err) {
            onNotify?.(err?.response?.data?.detail || 'Could not initialize TOTP');
        } finally {
            setBusy(false);
        }
    };

    const handleConfirmTotp = async (e) => {
        e.preventDefault();
        setBusy(true);
        try {
            await authService.confirmTotp(totpCode);
            setTotpSetup(null);
            setTotpCode('');
            onNotify?.(isAr ? 'تم تفعيل المصادقة الثنائية TOTP بنجاح.' : 'TOTP 2FA enabled cleanly.');
            loadSecurity();
        } catch (err) {
            onNotify?.(err?.response?.data?.detail || 'Invalid TOTP code');
        } finally {
            setBusy(false);
        }
    };

    const handleDisableTotp = async (e) => {
        e.preventDefault();
        setBusy(true);
        try {
            await authService.disableTotp(disableCode);
            setDisableCode('');
            onNotify?.(isAr ? 'تم تعطيل المصادقة الثنائية.' : 'TOTP 2FA disabled.');
            loadSecurity();
        } catch (err) {
            onNotify?.(err?.response?.data?.detail || 'Invalid TOTP code');
        } finally {
            setBusy(false);
        }
    };

    const handleLogoutAll = async () => {
        if (!window.confirm(isAr ? 'تسجيل الخروج من جميع الأجهزة والجلسات فوراً؟' : 'Sign out of all active devices?')) return;
        setBusy(true);
        try {
            await authService.logoutAllDevices();
            onNotify?.(isAr ? 'تم إبطال كل الجلسات السابقة. سجل دخولك مجدداً.' : 'All devices signed out.');
            setTimeout(() => authService.logout(), 900);
        } finally {
            setBusy(false);
        }
    };

    const handleResolveAlert = async (id) => {
        await adminService.resolveSecurityAlert(id);
        onNotify?.(isAr ? 'تم إغلاق التنبيه.' : 'Alert marked resolved.');
        loadSecurity();
    };

    const handleUpdateBreach = async (id, statusVal) => {
        await adminService.updateBreachStatus(id, { status: statusVal });
        onNotify?.(isAr ? 'تم تحديث حالة البلاغ الأمني.' : 'Breach report status updated.');
        loadSecurity();
    };

    if (loading) return <TableSkeleton rows={6} />;

    return (
        <div className="space-y-5">
            {/* TOTP 2FA & Session Revocation */}
            <div className="agri-card space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#F0EFEA] pb-3">
                    <div className="flex items-center gap-2">
                        <KeyRound size={17} className="text-[#173F35]" />
                        <h3 className="text-sm font-extrabold text-[#173F35]" data-search-anchor="totp">
                            Two-Factor Authentication (TOTP 2FA)
                        </h3>
                    </div>
                    <button
                        type="button"
                        disabled={busy}
                        onClick={handleLogoutAll}
                        className="px-3 py-1.5 rounded-xl border border-[#D94C45]/40 text-[#9E1F1A] bg-[#FDECEC] text-xs font-bold flex items-center gap-1.5"
                    >
                        <LogOut size={13} />
                        <span>{isAr ? 'تسجيل الخروج من جميع الأجهزة' : 'Sign Out All Devices'}</span>
                    </button>
                </div>

                {overview.totpEnabled ? (
                    <form onSubmit={handleDisableTotp} className="flex flex-wrap items-center gap-3 text-xs">
                        <span className="px-2.5 py-1 rounded-full bg-[#DCE7D8] text-[#173F35] font-bold">
                            {isAr ? '✓ مفعّلة على حسابك' : '✓ Enabled on your account'}
                        </span>
                        <input
                            type="text"
                            pattern="\d{6}"
                            maxLength={6}
                            value={disableCode}
                            onChange={(e) => setDisableCode(e.target.value)}
                            placeholder={isAr ? 'كود التوثيق لتعطيلها (6 أرقام)' : '6-digit code to disable'}
                            className="p-2 rounded-lg border border-[#D8D7CD] font-mono w-48"
                        />
                        <button type="submit" disabled={busy} className="px-3 py-2 rounded-lg bg-[#9E1F1A] text-white font-bold">
                            {isAr ? 'تعطيل 2FA' : 'Disable 2FA'}
                        </button>
                    </form>
                ) : (
                    <div className="space-y-3 text-xs">
                        {!totpSetup ? (
                            <button
                                type="button"
                                onClick={handleStartTotp}
                                disabled={busy}
                                className="px-4 py-2 rounded-xl bg-[#173F35] text-[#C7F36B] font-bold flex items-center gap-2"
                            >
                                <Lock size={14} />
                                <span>{isAr ? 'إعداد المصادقة الثنائية (Google Authenticator)' : 'Enable TOTP 2FA'}</span>
                            </button>
                        ) : (
                            <form onSubmit={handleConfirmTotp} className="p-4 rounded-xl bg-[#FAF9F5] border border-[#D8D7CD] space-y-3">
                                <div className="font-bold text-[#173F35]">
                                    {isAr
                                        ? 'أضف المفتاح السري التالي داخل تطبيق Google Authenticator أو Authy ثم أدخل رمز الـ 6 أرقام:'
                                        : 'Enter this secret into Google Authenticator or Authy, then confirm the 6-digit code:'}
                                </div>
                                <div className="p-2.5 rounded-lg bg-white border border-[#D8D7CD] font-mono font-bold select-all text-xs break-all">
                                    {totpSetup.secret}
                                </div>
                                <div className="flex flex-wrap items-center gap-2">
                                    <input
                                        type="text"
                                        required
                                        pattern="\d{6}"
                                        maxLength={6}
                                        value={totpCode}
                                        onChange={(e) => setTotpCode(e.target.value)}
                                        placeholder="123456"
                                        className="p-2 rounded-lg border border-[#D8D7CD] font-mono w-36"
                                    />
                                    <button type="submit" disabled={busy} className="px-4 py-2 rounded-lg bg-[#173F35] text-white font-bold">
                                        {isAr ? 'تأكيد وتفعيل' : 'Confirm & Activate'}
                                    </button>
                                </div>
                            </form>
                        )}
                    </div>
                )}
            </div>

            {/* System & Watchdog Operational Alerts */}
            <div className="agri-card space-y-3">
                <div className="flex items-center justify-between border-b border-[#F0EFEA] pb-2">
                    <h3 className="text-sm font-extrabold text-[#173F35] flex items-center gap-2" data-search-anchor="alerts">
                        <ShieldAlert size={16} />
                        <span>System & Watchdog Operational Alerts ({overview.alerts.length})</span>
                    </h3>
                    <button type="button" onClick={loadSecurity} className="text-xs font-bold text-[#173F35] flex items-center gap-1">
                        <RefreshCw size={12} /> <span>{isAr ? 'تحديث' : 'Refresh'}</span>
                    </button>
                </div>

                {overview.alerts.length === 0 ? (
                    <div className="p-6 text-center text-xs text-[#858A80]">
                        {isAr ? 'لا توجد تنبيهات أمنية أو أعطال مسجلة.' : 'Zero active system or security alerts.'}
                    </div>
                ) : (
                    <div className="space-y-2 max-h-80 overflow-y-auto">
                        {overview.alerts.map((al) => (
                            <div key={al.id} className="p-3 rounded-xl border border-[#E6E5DC] bg-[#FAF9F5] flex flex-wrap items-center justify-between gap-2 text-xs">
                                <div className="space-y-0.5 min-w-0 flex-1">
                                    <div className="flex items-center gap-2">
                                        <span className={`px-2 py-0.5 rounded-full border text-[0.65rem] font-bold uppercase ${SEVERITY_BADGE[al.severity] || SEVERITY_BADGE.warn}`}>
                                            {al.severity}
                                        </span>
                                        <span className="font-mono font-bold text-[#173F35]">{al.source}</span>
                                        {al.isResolved && <span className="text-[0.65rem] font-bold text-[#173F35]">✓ Resolved</span>}
                                    </div>
                                    <div className="font-bold text-[#252B28]">{al.summaryAr || al.title}</div>
                                    <div className="text-[0.65rem] text-[#858A80] font-mono">{al.createdAt}</div>
                                </div>
                                {!al.isResolved && (
                                    <button
                                        type="button"
                                        onClick={() => handleResolveAlert(al.id)}
                                        className="px-3 py-1.5 rounded-lg bg-[#173F35] text-white font-bold flex items-center gap-1"
                                    >
                                        <CheckCircle2 size={12} /> <span>{isAr ? 'إغلاق' : 'Resolve'}</span>
                                    </button>
                                )}
                            </div>
                        ))}
                    </div>
                )}
            </div>

            {/* 48h Breach Reports */}
            <div className="agri-card space-y-3">
                <h3 className="text-sm font-extrabold text-[#173F35] flex items-center gap-2" data-search-anchor="breaches">
                    <FileWarning size={16} />
                    <span>48h Data Breach Reports ({overview.breachReports.length})</span>
                </h3>
                {overview.breachReports.length === 0 ? (
                    <div className="p-4 text-center text-xs text-[#858A80]">
                        {isAr ? 'لا توجد بلاغات تسريب بيانات مسجلة.' : 'No 48h data breach reports recorded.'}
                    </div>
                ) : (
                    <div className="space-y-2 max-h-72 overflow-y-auto">
                        {overview.breachReports.map((br) => (
                            <div key={br.id} className="p-3 rounded-xl border border-[#E6E5DC] text-xs space-y-2">
                                <div className="flex flex-wrap items-center justify-between gap-2">
                                    <div className="font-bold text-[#173F35]">{br.reporterEmail} ({br.category})</div>
                                    <select
                                        value={br.status}
                                        onChange={(e) => handleUpdateBreach(br.id, e.target.value)}
                                        className="p-1.5 rounded-lg border border-[#D8D7CD] bg-white font-mono text-[0.7rem]"
                                    >
                                        {['OPEN', 'INVESTIGATING', 'CONTAINED', 'RESOLVED', 'FALSE_ALARM'].map((s) => (
                                            <option key={s} value={s}>{s}</option>
                                        ))}
                                    </select>
                                </div>
                                <p className="text-[#252B28]">{br.description}</p>
                                <div className="text-[0.65rem] font-mono text-[#858A80]">SLA Deadline: {br.slaDeadlineAt}</div>
                            </div>
                        ))}
                    </div>
                )}
            </div>
        </div>
    );
}
