import React, { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import {
    Bell, ChevronDown, Check, ExternalLink, HelpCircle, Shield, LogIn,
} from 'lucide-react';
import { alertService, authService, dashboardService, pumpService } from '../services/api';
import { AI_API_BASE_URL } from '../services/api/config';
import { useLiveTelemetry } from '../hooks/useLiveTelemetry';
import { useSiteConfig } from '../context/SiteConfigContext';
import AgriPulseBrandMark from './AgriPulseBrandMark';
import { useTranslation } from 'react-i18next';

const TopNavbar = ({ selectedSector, onSelectSector, onInvestigateAlert, onOpenOnboarding }) => {
    const navigate = useNavigate();
    const { t } = useTranslation();
    const { customizations } = useSiteConfig();

    const [connectionStatus, setConnectionStatus] = useState('CHECKING');
    const [latencyMs, setLatencyMs] = useState(null);
    const [sectors, setSectors] = useState([]);
    const [totalPumpsCount, setTotalPumpsCount] = useState(0);

    const [isNotifOpen, setIsNotifOpen] = useState(false);
    const [isSectorOpen, setIsSectorOpen] = useState(false);
    const [isStatusOpen, setIsStatusOpen] = useState(false);
    const [alerts, setAlerts] = useState([]);
    const [unreadCount, setUnreadCount] = useState(0);

    const notifRef = useRef(null);
    const sectorRef = useRef(null);
    const statusRef = useRef(null);

    const user = authService.getCurrentUser();
    const isAdmin = authService.isAdmin(user);

    const { wsStatus, livePacketsCount } = useLiveTelemetry({
        onAlert: (incomingAlert) => {
            setAlerts((prev) => [
                {
                    id: `ws-${Date.now()}`,
                    title: `${incomingAlert.severity || 'ALERT'}: ${incomingAlert.pumpId || 'ESP32'}`,
                    message: incomingAlert.message || 'Live threshold exceedance detected.',
                    severity: incomingAlert.severity || 'WARNING',
                    pumpId: incomingAlert.pumpId,
                    status: 'UNREAD',
                    timestamp: incomingAlert.timestamp || new Date().toISOString(),
                },
                ...prev.slice(0, 9),
            ]);
            setUnreadCount((c) => c + 1);
        },
        onTelemetry: () => {
            pumpService.getPumps().then((res) => {
                if (Array.isArray(res?.data)) setTotalPumpsCount(res.data.length);
            }).catch(() => {});
        },
    });

    useEffect(() => {
        let isMounted = true;
        const checkBackendHealth = async () => {
            const start = performance.now();
            try {
                const url = `${AI_API_BASE_URL || ''}/health`;
                const response = await fetch(url, { method: 'GET' });
                const elapsed = Math.round(performance.now() - start);
                if (isMounted) {
                    setLatencyMs(elapsed);
                    if (response.ok) {
                        setConnectionStatus(elapsed > 800 ? 'DEGRADED' : 'CONNECTED');
                    } else {
                        setConnectionStatus('DEGRADED');
                    }
                }
            } catch (err) {
                if (isMounted) {
                    setConnectionStatus('OFFLINE');
                    setLatencyMs(null);
                }
            }
        };

        checkBackendHealth();
        const interval = setInterval(checkBackendHealth, 30000);
        return () => {
            isMounted = false;
            clearInterval(interval);
        };
    }, []);

    useEffect(() => {
        dashboardService.getSectors().then((res) => {
            if (Array.isArray(res?.data)) setSectors(res.data);
        }).catch(() => {});
        pumpService.getPumps().then((res) => {
            if (Array.isArray(res?.data)) setTotalPumpsCount(res.data.length);
        }).catch(() => {});
        alertService.getAlerts({ limit: 8 }).then((data) => {
            const list = data?.alerts || data?.data || [];
            setAlerts(list);
            setUnreadCount(data?.unreadCount ?? list.filter((a) => a.status === 'UNREAD').length);
        }).catch(() => {});
    }, []);

    useEffect(() => {
        const handleClickOutside = (e) => {
            if (notifRef.current && !notifRef.current.contains(e.target)) setIsNotifOpen(false);
            if (sectorRef.current && !sectorRef.current.contains(e.target)) setIsSectorOpen(false);
            if (statusRef.current && !statusRef.current.contains(e.target)) setIsStatusOpen(false);
        };
        document.addEventListener('mousedown', handleClickOutside);
        return () => document.removeEventListener('mousedown', handleClickOutside);
    }, []);

    const markAllRead = async () => {
        try {
            await alertService.markAllAsRead();
        } catch (e) {}
        setUnreadCount(0);
    };

    const totalHectares = sectors.reduce((acc, s) => acc + Number(s.areaHectares || 0), 0);

    return (
        <header className="h-14 border-b border-[#E6E5DC] bg-[#FAF9F5] px-3 sm:px-6 flex items-center justify-between sticky top-0 z-30 select-none backdrop-blur-md bg-opacity-95">
            <div className="flex items-center gap-2 sm:gap-3">
                <div onClick={() => navigate('/')} className="flex md:hidden items-center gap-1.5 cursor-pointer pr-1">
                    <AgriPulseBrandMark size={26} showText={false} />
                    <span className="text-xs font-extrabold text-[#173F35] tracking-tight">
                        {customizations?.siteName || 'AgriPulse'}
                    </span>
                </div>

                {/* Live Sector Switcher Pill */}
                <div className="relative" ref={sectorRef}>
                    <button
                        onClick={() => setIsSectorOpen(!isSectorOpen)}
                        className="flex items-center gap-1.5 sm:gap-2 px-2 sm:px-2.5 py-1 rounded-lg bg-white border border-[#D8D7CD] hover:border-[#173F35] text-[0.72rem] sm:text-xs font-semibold text-[#173F35] transition-all shadow-xs"
                    >
                        <span className="w-2 h-2 rounded-full bg-[#173F35]" />
                        <span className="max-w-[140px] sm:max-w-none truncate">
                            {selectedSector ? selectedSector.name : `All Sectors (${totalPumpsCount} Pumps)`}
                        </span>
                        <ChevronDown size={13} className="text-[#858A80]" />
                    </button>

                    {isSectorOpen && (
                        <div className="absolute left-0 mt-1.5 w-64 sm:w-72 bg-white border border-[#D8D7CD] rounded-2xl shadow-xl p-2 z-50 animate-fadeIn">
                            <div className="px-2 py-1 text-[0.65rem] uppercase tracking-wider font-bold text-[#858A80] border-b border-[#F0EFEA]">
                                {t('agriPulse.topbar.allSectors', 'Select Irrigation Sector')}
                            </div>
                            <button
                                onClick={() => {
                                    onSelectSector(null);
                                    setIsSectorOpen(false);
                                }}
                                className={`w-full text-left px-2.5 py-2 rounded-xl text-xs flex items-center justify-between mt-1 transition-colors ${
                                    !selectedSector ? 'bg-[#DCE7D8] text-[#173F35] font-bold' : 'hover:bg-[#F6F5EF] text-[#252B28]'
                                }`}
                            >
                                <div>
                                    <div className="font-semibold">All Sectors Overview</div>
                                    <div className="text-[0.65rem] text-[#858A80]">
                                        {totalPumpsCount} Live Pumps • {totalHectares} Hectares
                                    </div>
                                </div>
                                {!selectedSector && <Check size={14} />}
                            </button>
                            {sectors.map((sec) => (
                                <button
                                    key={sec.id}
                                    onClick={() => {
                                        onSelectSector(sec);
                                        setIsSectorOpen(false);
                                    }}
                                    className={`w-full text-left px-2.5 py-2 rounded-xl text-xs flex items-center justify-between mt-0.5 transition-colors ${
                                        selectedSector?.id === sec.id ? 'bg-[#DCE7D8] text-[#173F35] font-bold' : 'hover:bg-[#F6F5EF] text-[#252B28]'
                                    }`}
                                >
                                    <div>
                                        <div className="font-semibold">{sec.name}</div>
                                        <div className="text-[0.65rem] text-[#858A80]">
                                            {sec.type || sec.irrigationType} • {sec.pumpsCount || 0} Pumps
                                        </div>
                                    </div>
                                    {selectedSector?.id === sec.id && <Check size={14} />}
                                </button>
                            ))}
                        </div>
                    )}
                </div>

                <span className="hidden xl:inline-flex items-center text-[0.68rem] text-[#858A80] font-mono px-2 py-0.5 rounded bg-[#EFEFE7] border border-[#E6E5DC]">
                    ISO 10816-3 Class II
                </span>
            </div>

            <div className="flex items-center gap-1.5 sm:gap-3">
                {/* Admin Quick Pill (visible ONLY to admins) */}
                {isAdmin && (
                    <button
                        onClick={() => navigate('/admin')}
                        className="hidden sm:inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-[#102D27] text-[#C7F36B] text-[0.7rem] font-extrabold hover:bg-[#173F35] transition-colors"
                    >
                        <Shield size={12} />
                        <span>Admin</span>
                    </button>
                )}

                {/* Live Gateway & WebSocket Monitor */}
                <div className="relative" ref={statusRef}>
                    <button
                        onClick={() => setIsStatusOpen(!isStatusOpen)}
                        className="flex items-center gap-1.5 px-2 py-1 rounded-lg border text-[0.68rem] font-mono transition-all"
                    >
                        {connectionStatus === 'CONNECTED' ? (
                            <div className="flex items-center gap-1.5 text-[#173F35] bg-[#DCE7D8]/60 border-[#B5CDB0] px-1.5 py-0.5 rounded">
                                <span className={`w-1.5 h-1.5 rounded-full bg-[#173F35] ${wsStatus === 'live' ? 'animate-ping' : ''}`} />
                                <span className="font-semibold hidden sm:inline">
                                    {wsStatus === 'live' ? 'WS + Gateway Live' : 'Gateway Live'}
                                </span>
                                {latencyMs != null && <span className="text-[0.65rem] opacity-75">{latencyMs}ms</span>}
                            </div>
                        ) : connectionStatus === 'DEGRADED' ? (
                            <div className="flex items-center gap-1.5 text-[#925805] bg-[#FDF4E6] border-[#F5D8A3] px-1.5 py-0.5 rounded">
                                <span className="w-1.5 h-1.5 rounded-full bg-[#E7A944]" />
                                <span className="font-semibold hidden sm:inline">High Latency</span>
                                {latencyMs != null && <span className="text-[0.65rem] opacity-75">{latencyMs}ms</span>}
                            </div>
                        ) : (
                            <div className="flex items-center gap-1.5 px-2 py-0.5 rounded bg-[#ECEBE4] border border-[#D8D7CD] text-[#555A52] text-[0.68rem] font-mono">
                                <span className="w-1.5 h-1.5 rounded-full bg-[#858A80]" />
                                <span className="font-semibold hidden sm:inline">{connectionStatus}</span>
                            </div>
                        )}
                    </button>

                    {isStatusOpen && (
                        <div className="absolute right-0 mt-2 w-72 bg-white border border-[#D8D7CD] rounded-2xl shadow-xl p-3 z-50 text-xs text-[#252B28]">
                            <div className="flex items-center justify-between pb-2 border-b border-[#F0EFEA]">
                                <span className="font-bold text-[#173F35]">Live Telemetry Link</span>
                                <span className="font-mono text-[0.68rem] font-bold text-[#173F35]">{connectionStatus}</span>
                            </div>
                            <div className="py-2 text-[0.72rem] text-[#555A52] space-y-1">
                                <p><strong>Database:</strong> Neon PostgreSQL (Live)</p>
                                <p><strong>WebSocket Stream:</strong> {wsStatus.toUpperCase()} ({livePacketsCount} pkts this view)</p>
                                <p><strong>Registered Pumps:</strong> {totalPumpsCount}</p>
                            </div>
                        </div>
                    )}
                </div>

                {onOpenOnboarding && (
                    <button
                        onClick={onOpenOnboarding}
                        className="p-1.5 sm:px-2 sm:py-1 rounded-lg text-[#173F35] hover:bg-[#EFEFE7] transition-colors flex items-center gap-1 text-xs font-semibold"
                        title="Open System Guide"
                    >
                        <HelpCircle size={16} className="text-[#173F35]" />
                        <span className="hidden sm:inline text-[0.72rem]">Tour</span>
                    </button>
                )}

                {/* Real Alerts Bell */}
                <div className="relative" ref={notifRef}>
                    <button
                        onClick={() => setIsNotifOpen(!isNotifOpen)}
                        className="relative p-1.5 sm:p-2 rounded-lg hover:bg-white text-[#252B28] transition-colors border border-transparent hover:border-[#D8D7CD]"
                        aria-label="Active Alerts"
                    >
                        <Bell size={17} />
                        {unreadCount > 0 && (
                            <span className="absolute top-0.5 right-0.5 w-4 h-4 bg-[#D94C45] text-white text-[0.62rem] font-bold rounded-full flex items-center justify-center">
                                {unreadCount}
                            </span>
                        )}
                    </button>

                    {isNotifOpen && (
                        <div className="fixed sm:absolute inset-x-3 sm:inset-x-auto right-0 sm:right-0 top-16 sm:top-auto sm:mt-2 w-auto sm:w-96 bg-white border border-[#D8D7CD] rounded-2xl shadow-2xl p-3.5 z-50 animate-fadeIn">
                            <div className="flex items-center justify-between pb-2 border-b border-[#F0EFEA]">
                                <span className="text-xs font-bold text-[#173F35] uppercase tracking-wider">
                                    Live System Alerts
                                </span>
                                {unreadCount > 0 && (
                                    <button onClick={markAllRead} className="text-[0.7rem] text-[#173F35] hover:underline font-semibold">
                                        Mark all read
                                    </button>
                                )}
                            </div>

                            <div className="max-h-72 overflow-y-auto divide-y divide-[#F6F5EF] mt-1 space-y-1">
                                {alerts.length === 0 ? (
                                    <div className="py-6 text-center text-xs text-[#858A80]">
                                        0 Active Alerts — Waiting for live anomaly events from ESP32 / ML engine.
                                    </div>
                                ) : (
                                    alerts.map((al, idx) => (
                                        <div key={al.id || idx} className="py-2.5 px-1 hover:bg-[#FAF9F5] rounded-xl transition-colors">
                                            <div className="flex items-start justify-between gap-2">
                                                <div className="flex items-center gap-1.5">
                                                    <span className={`w-2 h-2 rounded-full ${al.severity === 'CRITICAL' ? 'bg-[#D94C45]' : 'bg-[#E7A944]'}`} />
                                                    <span className="text-xs font-bold text-[#252B28]">{al.title}</span>
                                                </div>
                                                <span className="text-[0.65rem] text-[#858A80] font-mono whitespace-nowrap">
                                                    {al.timestamp ? new Date(al.timestamp).toLocaleTimeString() : 'Live'}
                                                </span>
                                            </div>
                                            <p className="text-[0.72rem] text-[#858A80] mt-1 leading-snug">{al.summary || al.message}</p>
                                            {al.pumpId && (
                                                <div className="mt-2 flex items-center justify-between">
                                                    <span className="text-[0.65rem] font-mono text-[#173F35] font-semibold bg-[#DCE7D8] px-2 py-0.5 rounded-md">
                                                        Target: {al.pumpId}
                                                    </span>
                                                    <button
                                                        onClick={() => {
                                                            setIsNotifOpen(false);
                                                            if (onInvestigateAlert) onInvestigateAlert(al.id || al.pumpId);
                                                        }}
                                                        className="text-[0.72rem] text-[#173F35] font-bold hover:underline flex items-center gap-1 bg-[#EBF1E8] px-2.5 py-1 rounded-md"
                                                    >
                                                        Investigate <ExternalLink size={11} />
                                                    </button>
                                                </div>
                                            )}
                                        </div>
                                    ))
                                )}
                            </div>
                        </div>
                    )}
                </div>

                {/* User / Guest Action */}
                {user ? (
                    <div
                        onClick={() => navigate('/settings')}
                        className="flex items-center gap-2 pl-2 border-l border-[#E6E5DC] cursor-pointer"
                        title="Account Settings"
                    >
                        <div className="w-8 h-8 rounded-full bg-[#173F35] text-[#C7F36B] font-bold flex items-center justify-center text-xs shadow-xs">
                            {(user.displayName || user.email || 'U').charAt(0).toUpperCase()}
                        </div>
                        <div className="hidden lg:flex flex-col text-start">
                            <span className="text-xs font-bold text-[#252B28] leading-tight">
                                {user.displayName || user.email}
                            </span>
                            <span className="text-[0.65rem] font-medium text-[#858A80]">
                                {user.role}
                            </span>
                        </div>
                    </div>
                ) : (
                    <button
                        onClick={() => navigate('/login')}
                        className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-[#173F35] text-white text-xs font-bold hover:bg-[#102D27] transition-colors"
                    >
                        <LogIn size={13} />
                        <span>Sign In</span>
                    </button>
                )}
            </div>
        </header>
    );
};

export default TopNavbar;
