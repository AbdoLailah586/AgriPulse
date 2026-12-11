import React, { useState, useEffect } from 'react';
import { Sliders, Bell, Save, Check, RefreshCw, Database, User } from 'lucide-react';
import { settingsService, authService } from '../services/api';

const SettingsPage = () => {
    const user = authService.getCurrentUser();
    const [displayName, setDisplayName] = useState(user?.displayName || '');
    const [phone, setPhone] = useState(user?.phone || '');

    const [vibrationWarning, setVibrationWarning] = useState('4.5');
    const [vibrationCritical, setVibrationCritical] = useState('7.1');
    const [tempWarning, setTempWarning] = useState('75.0');
    const [samplingRate, setSamplingRate] = useState('5000');
    const [alertEmail, setAlertEmail] = useState('');
    const [webhookUrl, setWebhookUrl] = useState('');
    const [saved, setSaved] = useState(false);
    const [isSaving, setIsSaving] = useState(false);
    const [errorMessage, setErrorMessage] = useState('');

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
    }, []);

    const handleSave = async (e) => {
        e.preventDefault();
        setErrorMessage('');
        const vibWarn = parseFloat(vibrationWarning);
        const vibCrit = parseFloat(vibrationCritical);
        if (isNaN(vibWarn) || isNaN(vibCrit) || vibWarn <= 0 || vibWarn >= vibCrit) {
            setErrorMessage('Zone C warning threshold must be positive and strictly less than Zone D critical threshold.');
            return;
        }
        setIsSaving(true);
        try {
            await settingsService.updateSettings({
                vibrationWarning: vibWarn,
                vibrationCritical: vibCrit,
                tempWarning: parseFloat(tempWarning) || 75.0,
                samplingRateMs: parseInt(samplingRate, 10) || 5000,
                alertEmail,
                webhookUrl,
            });
            if (user) {
                await authService.updateProfile({ displayName, phone });
            }
            setSaved(true);
            setTimeout(() => setSaved(false), 3000);
        } catch (err) {
            setErrorMessage(err?.userMessage || 'Failed to save settings.');
        } finally {
            setIsSaving(false);
        }
    };

    return (
        <div className="max-w-4xl mx-auto space-y-6">
            <div className="border-b border-[#E6E5DC] pb-4">
                <span className="text-[0.68rem] font-mono tracking-widest uppercase font-extrabold px-2 py-0.5 rounded bg-[#173F35] text-[#C7F36B]">
                    SYSTEM & ACCOUNT CALIBRATION
                </span>
                <h1 className="text-3xl font-extrabold text-[#173F35] tracking-tight mt-1">Platform Settings</h1>
                <p className="text-sm text-[#858A80] mt-0.5">ISO 10816 limits, ESP32 polling rate, notification hooks & profile settings.</p>
            </div>

            {saved && (
                <div className="p-3 bg-[#DCE7D8] text-[#173F35] font-bold text-xs rounded-md flex items-center gap-2">
                    <Check size={16} /> <span>Settings synchronized with Neon PostgreSQL.</span>
                </div>
            )}
            {errorMessage && (
                <div className="p-3 bg-[#FDECEC] border border-[#F8B4B1] rounded-md text-[#9E1F1A] text-xs">{errorMessage}</div>
            )}

            <form onSubmit={handleSave} className="space-y-6">
                {user && (
                    <div className="bg-white border border-[#E6E5DC] rounded-lg p-5 shadow-sm space-y-4">
                        <div className="flex items-center gap-2 pb-2 border-b border-[#F0EFEA]">
                            <User size={16} className="text-[#173F35]" />
                            <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#173F35]">Account Profile ({user.email})</h3>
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
                )}

                <div className="bg-white border border-[#E6E5DC] rounded-lg p-5 shadow-sm space-y-4">
                    <div className="flex items-center gap-2 pb-2 border-b border-[#F0EFEA]">
                        <Sliders size={16} className="text-[#173F35]" />
                        <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#173F35]">ISO 10816-3 Vibration Limits</h3>
                    </div>
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
                        <div>
                            <label className="block font-bold mb-1">Zone C Warning (mm/s RMS)</label>
                            <input type="number" step="0.1" value={vibrationWarning} onChange={(e) => setVibrationWarning(e.target.value)} className="w-full p-2 rounded border border-[#D8D7CD] font-mono" />
                        </div>
                        <div>
                            <label className="block font-bold mb-1">Zone D Critical (mm/s RMS)</label>
                            <input type="number" step="0.1" value={vibrationCritical} onChange={(e) => setVibrationCritical(e.target.value)} className="w-full p-2 rounded border border-[#D8D7CD] font-mono text-[#D94C45] font-bold" />
                        </div>
                    </div>
                </div>

                <div className="bg-white border border-[#E6E5DC] rounded-lg p-5 shadow-sm space-y-4">
                    <div className="flex items-center gap-2 pb-2 border-b border-[#F0EFEA]">
                        <Database size={16} className="text-[#173F35]" />
                        <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#173F35]">Telemetry Polling Frequency</h3>
                    </div>
                    <select value={samplingRate} onChange={(e) => setSamplingRate(e.target.value)} className="w-full md:w-72 p-2 rounded border border-[#D8D7CD] bg-white font-mono text-xs">
                        <option value="1000">1,000 ms (1 Hz)</option>
                        <option value="2500">2,500 ms</option>
                        <option value="5000">5,000 ms (ESP32 Default)</option>
                        <option value="10000">10,000 ms</option>
                    </select>
                </div>

                <div className="bg-white border border-[#E6E5DC] rounded-lg p-5 shadow-sm space-y-4">
                    <div className="flex items-center gap-2 pb-2 border-b border-[#F0EFEA]">
                        <Bell size={16} className="text-[#173F35]" />
                        <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#173F35]">Notification Dispatch Channels</h3>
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
