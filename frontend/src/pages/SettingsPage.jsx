import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { Sliders, Bell, Save, Check, RefreshCw, Database, User, ShieldCheck, Download, Trash2, LogOut } from 'lucide-react';
import { settingsService, authService } from '../services/api';

const SettingsPage = () => {
    const [user, setUser] = useState(() => authService.getCurrentUser());
    const isAdmin = authService.isAdmin(user);
    const [displayName, setDisplayName] = useState(user?.displayName || '');
    const [phone, setPhone] = useState(user?.phone || '');
    const [consentAnalytics, setConsentAnalytics] = useState(Boolean(user?.consentAnalytics));
    const [consentMarketing, setConsentMarketing] = useState(Boolean(user?.consentMarketing));
    const [consentAiTraining, setConsentAiTraining] = useState(Boolean(user?.consentAiTraining));

    const [vibrationWarning, setVibrationWarning] = useState('4.5');
    const [vibrationCritical, setVibrationCritical] = useState('7.1');
    const [tempWarning, setTempWarning] = useState('75.0');
    const [samplingRate, setSamplingRate] = useState('5000');
    const [alertEmail, setAlertEmail] = useState('');
    const [webhookUrl, setWebhookUrl] = useState('');
    const [saved, setSaved] = useState(false);
    const [isSaving, setIsSaving] = useState(false);
    const [errorMessage, setErrorMessage] = useState('');
    const [dsarMsg, setDsarMsg] = useState('');

    useEffect(() => {
        settingsService.getSettings().then((res) => {
            const data = res?.data;
            if (data) {
                if (data.vibrationWarning != null) setVibrationWarning(String(data.vibrationWarning));
                if (data.vibrationCritical != null) setVibrationCritical(String(data.vibrationCritical));
                if (data.tempWarning != null) setTempWarning(String(data.tempWarning));
                if (data.samplingRateMs != null) setSamplingRate(String(data.samplingRateMs));
                if (data.alertEmail != null) setAlertEmail(data.alertEmail);
                if (data.webhookUrl != null) setWebhookUrl(data.webhookUrl);
            }
        }).catch(() => {});
        if (localStorage.getItem('token')) {
            authService.refreshProfile().then((fresh) => {
                if (fresh) {
                    setUser(fresh);
                    setDisplayName(fresh.displayName || '');
                    setPhone(fresh.phone || '');
                    setConsentAnalytics(Boolean(fresh.consentAnalytics));
                    setConsentMarketing(Boolean(fresh.consentMarketing));
                    setConsentAiTraining(Boolean(fresh.consentAiTraining));
                }
            });
        }
    }, []);

    const handleSave = async (e) => {
        e.preventDefault();
        setErrorMessage('');
        const vibWarn = parseFloat(vibrationWarning);
        const vibCrit = parseFloat(vibrationCritical);
        if (isAdmin && (isNaN(vibWarn) || isNaN(vibCrit) || vibWarn <= 0 || vibWarn >= vibCrit)) {
            setErrorMessage('Zone C warning threshold must be positive and strictly less than Zone D critical threshold.');
            return;
        }
        setIsSaving(true);
        try {
            if (isAdmin) {
                await settingsService.updateSettings({
                    vibrationWarning: vibWarn,
                    vibrationCritical: vibCrit,
                    tempWarning: parseFloat(tempWarning) || 75.0,
                    samplingRateMs: parseInt(samplingRate, 10) || 5000,
                    alertEmail,
                    webhookUrl,
                });
            }
            if (user) {
                const updated = await authService.updateProfile({
                    displayName,
                    phone,
                    consentAnalytics,
                    consentMarketing,
                    consentAiTraining,
                });
                if (updated?.user) setUser(updated.user);
            }
            setSaved(true);
            setTimeout(() => setSaved(false), 3000);
        } catch (err) {
            setErrorMessage(err?.response?.data?.detail || err?.userMessage || 'Failed to save settings.');
        } finally {
            setIsSaving(false);
        }
    };

    const handleExportDsar = async () => {
        try {
            const res = await authService.exportMyData();
            const blob = new Blob([JSON.stringify(res?.data || {}, null, 2)], { type: 'application/json' });
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `agripulse-my-data-${new Date().toISOString().slice(0, 10)}.json`;
            a.click();
            URL.revokeObjectURL(url);
            setDsarMsg('Your personal DSAR JSON export has been downloaded.');
        } catch (err) {
            setErrorMessage(err?.response?.data?.detail || 'Could not export account data.');
        }
    };

    const handleDeleteAccount = async () => {
        if (!window.confirm('Delete or anonymize your personal account permanently? Financial audit logs remain anonymized if applicable.')) return;
        try {
            await authService.deleteMyAccount();
            window.location.href = '/login';
        } catch (err) {
            setErrorMessage(err?.response?.data?.detail || 'Could not delete account.');
        }
    };

    const handleLogoutAll = async () => {
        if (!window.confirm('Sign out from all active devices and revoke existing sessions?')) return;
        await authService.logoutAllDevices();
        authService.logout();
    };

    return (
        <div className="max-w-4xl mx-auto space-y-6">
            <div className="border-b border-[#E6E5DC] pb-4">
                <span className="text-[0.68rem] font-mono tracking-widest uppercase font-extrabold px-2 py-0.5 rounded bg-[#173F35] text-[#C7F36B]">
                    SYSTEM, PRIVACY & ACCOUNT CALIBRATION
                </span>
                <h1 className="text-3xl font-extrabold text-[#173F35] tracking-tight mt-1">Platform Settings</h1>
                <p className="text-sm text-[#858A80] mt-0.5">Profile, DSAR privacy consents, ISO 10816 limits & ESP32 polling rate.</p>
            </div>

            {saved && (
                <div className="p-3 bg-[#DCE7D8] text-[#173F35] font-bold text-xs rounded-md flex items-center gap-2">
                    <Check size={16} /> <span>Settings synchronized cleanly with Neon PostgreSQL.</span>
                </div>
            )}
            {dsarMsg && (
                <div className="p-3 bg-[#DCE7D8] text-[#173F35] font-bold text-xs rounded-md">{dsarMsg}</div>
            )}
            {errorMessage && (
                <div className="p-3 bg-[#FDECEC] border border-[#F8B4B1] rounded-md text-[#9E1F1A] text-xs">{errorMessage}</div>
            )}

            <form onSubmit={handleSave} className="space-y-6">
                {user && (
                    <>
                        <div className="bg-white border border-[#E6E5DC] rounded-lg p-5 shadow-sm space-y-4">
                            <div className="flex items-center justify-between pb-2 border-b border-[#F0EFEA]">
                                <div className="flex items-center gap-2">
                                    <User size={16} className="text-[#173F35]" />
                                    <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#173F35]">
                                        Account Profile ({user.email})
                                    </h3>
                                </div>
                                <button
                                    type="button"
                                    onClick={handleLogoutAll}
                                    className="px-2.5 py-1 rounded bg-[#FDECEC] text-[#9E1F1A] text-[0.68rem] font-bold flex items-center gap-1"
                                >
                                    <LogOut size={12} /> <span>Sign Out All Devices</span>
                                </button>
                            </div>
                            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
                                <div>
                                    <label className="block font-bold mb-1">Display Name</label>
                                    <input type="text" value={displayName} onChange={(e) => setDisplayName(e.target.value)} className="w-full p-2 rounded border border-[#D8D7CD]" />
                                </div>
                                <div>
                                    <label className="block font-bold mb-1">Phone / WhatsApp Number</label>
                                    <input type="text" value={phone} onChange={(e) => setPhone(e.target.value)} className="w-full p-2 rounded border border-[#D8D7CD]" placeholder="+20..." />
                                </div>
                            </div>
                        </div>

                        {/* Privacy Consents & DSAR Self-Service */}
                        <div className="bg-white border border-[#E6E5DC] rounded-lg p-5 shadow-sm space-y-4">
                            <div className="flex flex-wrap items-center justify-between gap-2 pb-2 border-b border-[#F0EFEA]">
                                <div className="flex items-center gap-2">
                                    <ShieldCheck size={16} className="text-[#173F35]" />
                                    <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#173F35]">
                                        Privacy Consents & Data Rights (DSAR)
                                    </h3>
                                </div>
                                <div className="flex items-center gap-3 text-xs">
                                    <Link to="/privacy" className="text-[#173F35] font-bold underline">Privacy Policy & 48h Breach Box</Link>
                                    <Link to="/terms" className="text-[#173F35] font-bold underline">Terms</Link>
                                </div>
                            </div>

                            <div className="space-y-2 text-xs text-[#252B28]">
                                <label className="flex items-center gap-2 cursor-pointer">
                                    <input type="checkbox" checked={consentAnalytics} onChange={(e) => setConsentAnalytics(e.target.checked)} className="accent-[#173F35]" />
                                    <span>Allow optional first-party analytics cookies (Explicit Opt-In)</span>
                                </label>
                                <label className="flex items-center gap-2 cursor-pointer">
                                    <input type="checkbox" checked={consentMarketing} onChange={(e) => setConsentMarketing(e.target.checked)} className="accent-[#173F35]" />
                                    <span>Allow product & maintenance digest notifications</span>
                                </label>
                                <label className="flex items-center gap-2 cursor-pointer">
                                    <input type="checkbox" checked={consentAiTraining} onChange={(e) => setConsentAiTraining(e.target.checked)} className="accent-[#173F35]" />
                                    <span>Allow anonymized diagnostic feedback to improve AI recommendations</span>
                                </label>
                            </div>

                            <div className="flex flex-wrap gap-2 pt-2 border-t border-[#F0EFEA]">
                                <button
                                    type="button"
                                    onClick={handleExportDsar}
                                    className="px-3 py-1.5 rounded-lg border border-[#D8D7CD] bg-[#FAF9F5] text-xs font-bold text-[#173F35] flex items-center gap-1.5"
                                >
                                    <Download size={13} /> <span>Export My Data (JSON)</span>
                                </button>
                                {!user.isOwner && (
                                    <button
                                        type="button"
                                        onClick={handleDeleteAccount}
                                        className="px-3 py-1.5 rounded-lg border border-[#F8B4B1] bg-[#FDECEC] text-xs font-bold text-[#9E1F1A] flex items-center gap-1.5"
                                    >
                                        <Trash2 size={13} /> <span>Delete My Account</span>
                                    </button>
                                )}
                            </div>
                        </div>
                    </>
                )}

                <div className="bg-white border border-[#E6E5DC] rounded-lg p-5 shadow-sm space-y-4">
                    <div className="flex items-center justify-between pb-2 border-b border-[#F0EFEA]">
                        <div className="flex items-center gap-2">
                            <Sliders size={16} className="text-[#173F35]" />
                            <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#173F35]">ISO 10816-3 Vibration Limits</h3>
                        </div>
                        {!isAdmin && <span className="text-[0.68rem] font-mono text-[#858A80]">Read-Only (Admin required to edit)</span>}
                    </div>
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
                        <div>
                            <label className="block font-bold mb-1">Zone C Warning (mm/s RMS)</label>
                            <input type="number" step="0.1" disabled={!isAdmin} value={vibrationWarning} onChange={(e) => setVibrationWarning(e.target.value)} className="w-full p-2 rounded border border-[#D8D7CD] font-mono disabled:bg-[#FAF9F5]" />
                        </div>
                        <div>
                            <label className="block font-bold mb-1">Zone D Critical (mm/s RMS)</label>
                            <input type="number" step="0.1" disabled={!isAdmin} value={vibrationCritical} onChange={(e) => setVibrationCritical(e.target.value)} className="w-full p-2 rounded border border-[#D8D7CD] font-mono text-[#D94C45] font-bold disabled:bg-[#FAF9F5]" />
                        </div>
                    </div>
                </div>

                <div className="bg-white border border-[#E6E5DC] rounded-lg p-5 shadow-sm space-y-4">
                    <div className="flex items-center gap-2 pb-2 border-b border-[#F0EFEA]">
                        <Database size={16} className="text-[#173F35]" />
                        <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#173F35]">Telemetry Polling Frequency</h3>
                    </div>
                    <select disabled={!isAdmin} value={samplingRate} onChange={(e) => setSamplingRate(e.target.value)} className="w-full md:w-72 p-2 rounded border border-[#D8D7CD] bg-white font-mono text-xs disabled:bg-[#FAF9F5]">
                        <option value="1000">1,000 ms (1 Hz)</option>
                        <option value="2500">2,500 ms</option>
                        <option value="5000">5,000 ms (ESP32 Default)</option>
                        <option value="10000">10,000 ms</option>
                    </select>
                </div>

                {isAdmin && (
                    <div className="bg-white border border-[#E6E5DC] rounded-lg p-5 shadow-sm space-y-4">
                        <div className="flex items-center gap-2 pb-2 border-b border-[#F0EFEA]">
                            <Bell size={16} className="text-[#173F35]" />
                            <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#173F35]">Notification Dispatch Channels (Admin)</h3>
                        </div>
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
                            <div>
                                <label className="block font-bold mb-1">Alert Dispatch Email</label>
                                <input type="email" value={alertEmail} onChange={(e) => setAlertEmail(e.target.value)} className="w-full p-2 rounded border border-[#D8D7CD] font-mono" placeholder="alerts@domain.com" />
                            </div>
                            <div>
                                <label className="block font-bold mb-1">Webhook Relay URL</label>
                                <input type="url" value={webhookUrl} onChange={(e) => setWebhookUrl(e.target.value)} className="w-full p-2 rounded border border-[#D8D7CD] font-mono" placeholder="https://..." />
                            </div>
                        </div>
                    </div>
                )}

                <div className="flex justify-end">
                    <button type="submit" disabled={isSaving} className="agri-btn agri-btn-primary px-6 py-2.5 text-xs font-bold flex items-center gap-2">
                        {isSaving ? <RefreshCw size={14} className="animate-spin" /> : <Save size={15} />}
                        <span>{isSaving ? 'Saving...' : 'Save Settings'}</span>
                    </button>
                </div>
            </form>
        </div>
    );
};

export default SettingsPage;
