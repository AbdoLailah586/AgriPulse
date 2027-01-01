import React, { useState, useEffect, useCallback } from 'react';
import { useNavigate, useOutletContext } from 'react-router-dom';
import {
    Activity, Sparkles, AlertTriangle, Clock,
    ChevronRight, RefreshCw, CheckCircle2, Wifi, Droplets, Thermometer, CloudRain, Cpu
} from 'lucide-react';
import {
    ResponsiveContainer, AreaChart, Area, XAxis, YAxis,
    CartesianGrid, Tooltip, ReferenceLine
} from 'recharts';
import PumpSchematic from '../components/digital-twin/PumpSchematic';
import { alertService, dashboardService, pumpService } from '../services/api';
import { useLiveTelemetry } from '../hooks/useLiveTelemetry';
import { useTranslation } from 'react-i18next';
import { CardGridSkeleton } from '../components/Skeletons';

const HomePage = () => {
    const navigate = useNavigate();
    const outletContext = useOutletContext();
    const selectedSector = outletContext?.selectedSector;
    const { t, i18n } = useTranslation();
    const isArabic = i18n.language === 'ar';

    const [pumps, setPumps] = useState([]);
    const [sectors, setSectors] = useState([]);
    const [alerts, setAlerts] = useState([]);
    const [timeseries, setTimeseries] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState(null);
    const [selectedPumpId, setSelectedPumpId] = useState('');
    const [selectedSensorMetric, setSelectedSensorMetric] = useState('vibration');

    const loadDashboardData = useCallback(async () => {
        setLoading(true);
        setError(null);
        try {
            const [pumpsRes, alertsRes, sectorsRes] = await Promise.all([
                pumpService.getPumps(),
                alertService.getAlerts({ limit: 8 }),
                dashboardService.getSectors(),
            ]);
            const list = Array.isArray(pumpsRes?.data) ? pumpsRes.data : [];
            setPumps(list);
            if (list.length > 0) {
                setSelectedPumpId((prev) => (prev && list.some((p) => p.id === prev) ? prev : list[0].id));
            } else {
                setSelectedPumpId('');
            }
            const alertList = alertsRes?.alerts || alertsRes?.data || [];
            setAlerts(Array.isArray(alertList) ? alertList : []);
            setSectors(Array.isArray(sectorsRes?.data) ? sectorsRes.data : []);
        } catch (err) {
            setError(err?.userMessage || 'Could not reach Neon gateway');
        } finally {
            setLoading(false);
        }
    }, []);

    useEffect(() => {
        loadDashboardData();
    }, [loadDashboardData]);

    useEffect(() => {
        if (!selectedPumpId) {
            setTimeseries([]);
            return;
        }
        pumpService.getPumpTelemetry(selectedPumpId)
            .then((res) => {
                const raw = res?.data?.timeseries || [];
                const formatted = raw.map((pt) => ({
                    time: pt.time || (pt.timestamp ? new Date(pt.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }) : ''),
                    vibration: Number(pt.vibration ?? pt.vibrationRms ?? 0),
                    temp: Number(pt.temp ?? pt.casingTemp ?? 0),
                    pressure: Number(pt.pressure ?? pt.dischargePressure ?? 0),
                    current: Number(pt.current ?? pt.motorCurrent ?? 0),
                }));
                setTimeseries(formatted);
            })
            .catch(() => setTimeseries([]));
    }, [selectedPumpId]);

    const { wsStatus, lastPacket, latestFieldEnv, livePacketsCount } = useLiveTelemetry({
        onTelemetry: (msg) => {
            if (!msg?.pumpId) return;
            loadDashboardData();
            if (msg.pumpId === selectedPumpId && msg.readings) {
                const tsLabel = new Date(msg.timestamp || Date.now()).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
                setTimeseries((prev) => [
                    ...prev.slice(-49),
                    {
                        time: tsLabel,
                        vibration: Number(msg.readings.sensor_00 ?? 0),
                        temp: Number(msg.readings.sensor_40 ?? 0),
                        pressure: Number(msg.readings.sensor_48 ?? 0),
                        current: Number(msg.readings.sensor_05 ?? 0),
                    },
                ]);
            }
        },
        onAlert: () => {
            alertService.getAlerts({ limit: 8 }).then((res) => {
                setAlerts(res?.alerts || res?.data || []);
            }).catch(() => {});
        },
    });

    const activePumps = selectedSector
        ? pumps.filter((p) => p.sectorId === selectedSector.id)
        : pumps;

    const activePump = activePumps.find((p) => p.id === selectedPumpId) || activePumps[0] || null;
    const totalCount = activePumps.length;
    const totalFlow = activePumps.reduce((acc, p) => acc + Number(p.metrics?.flowRate || 0), 0);
    const totalPower = activePumps.reduce((acc, p) => acc + Number(p.metrics?.powerKw || 0), 0);
    const healthyCount = activePumps.filter((p) => p.status === 'HEALTHY' || p.status === 'STANDBY').length;
    const warningCount = activePumps.filter((p) => p.status === 'WARNING').length;
    const criticalCount = activePumps.filter((p) => p.status === 'CRITICAL').length;

    const healthyPct = totalCount ? Math.round((healthyCount / totalCount) * 100) : 0;
    const warningPct = totalCount ? Math.round((warningCount / totalCount) * 100) : 0;
    const criticalPct = totalCount ? Math.round((criticalCount / totalCount) * 100) : 0;

    const criticalPump = activePumps.find((p) => p.status === 'CRITICAL') || activePumps.find((p) => p.status === 'WARNING') || null;
    const metricDataKeyMap = { vibration: 'vibration', temperature: 'temp', pressure: 'pressure', current: 'current' };
    const currentDataKey = metricDataKeyMap[selectedSensorMetric] || 'vibration';

    const peakVal = timeseries.reduce((mx, p) => Math.max(mx, Number(p[currentDataKey] || 0)), 0);

    return (
        <div className="max-w-7xl mx-auto space-y-6">
            {/* Editorial Masthead */}
            <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 border-b border-[#E6E5DC] pb-4">
                <div>
                    <div className="flex items-center gap-2 mb-1 flex-wrap">
                        <span className="text-[0.68rem] font-mono tracking-widest uppercase font-extrabold px-2 py-0.5 rounded bg-[#173F35] text-[#C7F36B]">
                            AUTONOMOUS FLEET RADAR
                        </span>
                        <span className="text-[0.68rem] font-mono px-2 py-0.5 rounded bg-[#DCE7D8] text-[#173F35] font-bold flex items-center gap-1">
                            <Wifi size={11} />
                            LIVE NEON DB • WS: {wsStatus.toUpperCase()} {livePacketsCount > 0 ? `(${livePacketsCount} pkts)` : ''}
                        </span>
                    </div>
                    <h1 className="text-3xl md:text-4xl font-extrabold text-[#173F35] tracking-tight">
                        {t('agriPulse.home.headline', 'Your irrigation network, in focus.')}
                    </h1>
                    <p className="text-xs md:text-sm text-[#858A80] mt-1 max-w-2xl leading-relaxed">
                        Real-time ESP32 telemetry, ML anomaly scoring, and Weibull RUL forecasting across{' '}
                        <strong className="text-[#252B28]">
                            {selectedSector ? selectedSector.name : `${sectors.length} Sector(s) • ${totalCount} Live Pump(s)`}
                        </strong>.
                    </p>
                </div>

                <div className="flex items-center gap-2">
                    <button onClick={loadDashboardData} className="agri-btn agri-btn-outline text-xs bg-white">
                        <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
                        <span>Refresh</span>
                    </button>
                    <button onClick={() => navigate('/predictive')} className="agri-btn agri-btn-lime text-xs">
                        <Sparkles size={14} />
                        <span>Failure Forecast</span>
                    </button>
                    <button onClick={() => navigate('/operations')} className="agri-btn agri-btn-outline text-xs bg-white">
                        <Activity size={14} />
                        <span>Fleet Matrix</span>
                    </button>
                </div>
            </div>

            {error && (
                <div className="p-3 bg-[#FDECEC] border border-[#F8B4B1] rounded-lg text-xs text-[#9E1F1A] flex items-center justify-between">
                    <div className="flex items-center gap-2">
                        <AlertTriangle size={15} />
                        <span>{error}</span>
                    </div>
                    <button onClick={loadDashboardData} className="underline font-bold text-xs flex items-center gap-1">
                        <RefreshCw size={12} /> Retry
                    </button>
                </div>
            )}

            {/* Live Track B Field Environment Strip (Populates from live ESP32 Soil/DHT22/Rain packets) */}
            {latestFieldEnv && (
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                    <div className="p-3 rounded-xl bg-white border border-[#E6E5DC] flex items-center gap-3">
                        <Droplets size={18} className="text-[#173F35]" />
                        <div>
                            <div className="text-[0.65rem] uppercase font-bold text-[#858A80]">Soil Moisture (Live)</div>
                            <div className="text-base font-extrabold font-mono text-[#173F35]">
                                {latestFieldEnv.soil_moisture_pct != null ? `${Number(latestFieldEnv.soil_moisture_pct).toFixed(1)}%` : '--'}
                            </div>
                        </div>
                    </div>
                    <div className="p-3 rounded-xl bg-white border border-[#E6E5DC] flex items-center gap-3">
                        <Thermometer size={18} className="text-[#173F35]" />
                        <div>
                            <div className="text-[0.65rem] uppercase font-bold text-[#858A80]">Air Temp (DHT22)</div>
                            <div className="text-base font-extrabold font-mono text-[#173F35]">
                                {latestFieldEnv.air_temp_c != null ? `${Number(latestFieldEnv.air_temp_c).toFixed(1)}°C` : '--'}
                            </div>
                        </div>
                    </div>
                    <div className="p-3 rounded-xl bg-white border border-[#E6E5DC] flex items-center gap-3">
                        <Activity size={18} className="text-[#173F35]" />
                        <div>
                            <div className="text-[0.65rem] uppercase font-bold text-[#858A80]">Air Humidity</div>
                            <div className="text-base font-extrabold font-mono text-[#173F35]">
                                {latestFieldEnv.air_humidity_pct != null ? `${Number(latestFieldEnv.air_humidity_pct).toFixed(1)}%` : '--'}
                            </div>
                        </div>
                    </div>
                    <div className="p-3 rounded-xl bg-white border border-[#E6E5DC] flex items-center gap-3">
                        <CloudRain size={18} className="text-[#173F35]" />
                        <div>
                            <div className="text-[0.65rem] uppercase font-bold text-[#858A80]">Precipitation</div>
                            <div className="text-base font-extrabold font-mono text-[#173F35]">
                                {latestFieldEnv.is_raining === true ? 'RAINING' : latestFieldEnv.is_raining === false ? 'DRY' : '--'}
                            </div>
                        </div>
                    </div>
                </div>
            )}

            {/* Fleet Operational State + Monitored Assets */}
            {loading && pumps.length === 0 ? (
                <CardGridSkeleton count={4} />
            ) : (
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
                <div className="lg:col-span-8 agri-card flex flex-col justify-between">
                    <div>
                        <div className="flex items-center justify-between pb-3.5 mb-4 border-b border-[#F0EFEA]">
                            <h3 className="text-xs font-extrabold tracking-wider text-[#173F35] uppercase flex items-center gap-2">
                                <span className="w-2 h-2 rounded-full bg-[#173F35]"></span>
                                Fleet Operational State (Live DB)
                            </h3>
                            <span className="text-xs font-mono text-[#858A80]">
                                Total Load: {totalPower.toFixed(2)} kW
                            </span>
                        </div>

                        <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 my-5">
                            <div>
                                <div className="text-[0.68rem] uppercase font-semibold text-[#858A80]">Monitored Assets</div>
                                <div className="text-2xl font-extrabold text-[#173F35] font-mono mt-0.5">
                                    {totalCount} <span className="text-xs text-[#858A80] font-normal">Pumps</span>
                                </div>
                                <div className="text-[0.68rem] text-[#858A80]">{sectors.length} Sector(s) Active</div>
                            </div>
                            <div>
                                <div className="text-[0.68rem] uppercase font-semibold text-[#858A80]">Total Delivery</div>
                                <div className="text-2xl font-extrabold text-[#173F35] font-mono mt-0.5">
                                    {totalFlow.toFixed(1)} <span className="text-xs text-[#858A80] font-normal">L/min</span>
                                </div>
                                <div className="text-[0.68rem] text-[#173F35] font-semibold">Live Flow Rate</div>
                            </div>
                            <div>
                                <div className="text-[0.68rem] uppercase font-semibold text-[#2E7D32]">Optimal Units</div>
                                <div className="text-2xl font-extrabold text-[#2E7D32] font-mono mt-0.5">{healthyCount}</div>
                                <div className="text-[0.68rem] text-[#2E7D32] font-semibold">{healthyPct}% Healthy</div>
                            </div>
                            <div>
                                <div className="text-[0.68rem] uppercase font-semibold text-[#D94C45]">At-Risk / Critical</div>
                                <div className="text-2xl font-extrabold text-[#D94C45] font-mono mt-0.5">
                                    {criticalCount + warningCount} <span className="text-xs font-normal text-[#858A80]">units</span>
                                </div>
                                <div className="text-[0.68rem] text-[#D94C45] font-semibold">
                                    {criticalPump ? `${criticalPump.id}: ${criticalPump.status}` : '0 Faults Detected'}
                                </div>
                            </div>
                        </div>

                        {criticalPump ? (
                            <div className="bg-[#FDECEC] border border-[#F8B4B1] rounded-xl p-4 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 my-3">
                                <div className="flex items-start gap-3">
                                    <AlertTriangle size={18} className="text-[#D94C45] mt-0.5 flex-shrink-0" />
                                    <div className="text-xs">
                                        <div className="font-bold text-[#9E1F1A] flex flex-wrap items-center gap-2">
                                            <span>{criticalPump.status}: {criticalPump.name} — {criticalPump.failureMode}</span>
                                            {criticalPump.rulHours != null && (
                                                <span className="font-mono text-[0.7rem] bg-[#FAD9D7] px-1.5 py-0.2 rounded text-[#8A1612]">
                                                    RUL: {criticalPump.rulHours}h
                                                </span>
                                            )}
                                        </div>
                                        <p className="text-[#7A1C18] mt-1 leading-relaxed text-[0.75rem]">
                                            Vibration: {criticalPump.metrics?.vibrationRms ?? 0} mm/s • Temp: {criticalPump.metrics?.casingTemp ?? 0}°C • Current: {criticalPump.metrics?.motorCurrent ?? 0} A
                                        </p>
                                    </div>
                                </div>
                                <button
                                    onClick={() => navigate('/predictive')}
                                    className="px-3.5 py-2 rounded-lg bg-[#D94C45] text-white font-bold text-xs hover:bg-[#B33832] transition-colors flex-shrink-0"
                                >
                                    Inspect Risk
                                </button>
                            </div>
                        ) : (
                            <div className="bg-[#FAF9F5] border border-[#E6E5DC] rounded-xl p-4 flex items-center gap-3 my-3 text-xs text-[#555A52]">
                                <Cpu size={18} className="text-[#173F35] shrink-0" />
                                <div>
                                    <div className="font-bold text-[#173F35]">
                                        {totalCount === 0
                                            ? 'Clean Live Slate — Waiting for ESP32 Telemetry Stream'
                                            : 'All Live Telemetry Units Nominal'}
                                    </div>
                                    <div className="text-[0.72rem] text-[#858A80] mt-0.5">
                                        {totalCount === 0
                                            ? 'Zero synthetic/mock rows present. Power on your ESP32 rig & hotspot (3bdo) to stream live readings automatically into this dashboard.'
                                            : 'Zero active Zone C/D critical vibration or thermal alarms across registered rigs.'}
                                    </div>
                                </div>
                            </div>
                        )}
                    </div>

                    <div className="mt-6 pt-4 border-t border-[#F0EFEA]">
                        <div className="flex justify-between text-xs font-semibold text-[#858A80] mb-2">
                            <span>Fleet Reliability Proportion</span>
                            <span className="font-mono text-[0.7rem]">
                                {healthyPct}% Optimal • {warningPct}% Caution • {criticalPct}% Urgent
                            </span>
                        </div>
                        <div className="h-2.5 w-full bg-[#EFEFE7] rounded-full overflow-hidden flex">
                            <div style={{ width: `${healthyPct}%` }} className="bg-[#173F35] transition-all duration-500" />
                            <div style={{ width: `${warningPct}%` }} className="bg-[#E7A944] transition-all duration-500" />
                            <div style={{ width: `${criticalPct}%` }} className="bg-[#D94C45] transition-all duration-500" />
                        </div>
                    </div>
                </div>

                {/* Right: Live Monitored Assets List */}
                <div className="lg:col-span-4 agri-card flex flex-col justify-between">
                    <div>
                        <div className="flex items-center justify-between pb-3.5 mb-3 border-b border-[#F0EFEA]">
                            <h3 className="text-xs font-extrabold tracking-wider text-[#173F35] uppercase">
                                Monitored Assets ({activePumps.length})
                            </h3>
                            <span className="text-[0.68rem] text-[#858A80] font-mono">Click to inspect</span>
                        </div>

                        {activePumps.length === 0 ? (
                            <div className="py-10 text-center text-xs text-[#858A80] space-y-2">
                                <Cpu size={24} className="mx-auto text-[#858A80]" />
                                <div className="font-semibold text-[#173F35]">0 Pumps Currently Online</div>
                                <p className="text-[0.7rem] leading-relaxed px-2">
                                    As soon as the ESP32 publishes its first HTTP packet, your real hardware unit appears here live.
                                </p>
                            </div>
                        ) : (
                            <div className="divide-y divide-[#F6F5EF] max-h-72 overflow-y-auto mt-2 space-y-1.5 pr-1">
                                {activePumps.map((pump) => {
                                    const isSelected = pump.id === activePump?.id;
                                    const displayName = pump.name ? pump.name.split('(')[0] : pump.id;
                                    return (
                                        <button
                                            key={pump.id}
                                            type="button"
                                            onClick={() => setSelectedPumpId(pump.id)}
                                            className={`w-full text-left p-2.5 rounded-lg cursor-pointer transition-colors flex items-center justify-between ${
                                                isSelected ? 'bg-[#173F35] text-white shadow-xs' : 'hover:bg-[#F6F5EF] text-[#252B28]'
                                            }`}
                                        >
                                            <div className="flex items-center gap-2.5 min-w-0">
                                                <span className={`w-2.5 h-2.5 rounded-full flex-shrink-0 ${
                                                    pump.status === 'CRITICAL' ? 'bg-[#D94C45]' :
                                                    pump.status === 'WARNING' ? 'bg-[#E7A944]' : 'bg-[#C7F36B]'
                                                }`}></span>
                                                <div className="min-w-0 truncate">
                                                    <div className="font-bold text-xs truncate">{pump.id} — {displayName}</div>
                                                    <div className={`text-[0.68rem] font-mono truncate ${isSelected ? 'text-[#DCE7D8]' : 'text-[#858A80]'}`}>
                                                        {pump.metrics?.flowRate ?? 0} L/min • {pump.metrics?.vibrationRms ?? 0} mm/s
                                                    </div>
                                                </div>
                                            </div>
                                            <span className={`text-[0.68rem] font-mono font-bold px-2 py-0.5 rounded-md flex-shrink-0 ml-2 ${
                                                isSelected ? 'bg-[#C7F36B] text-[#173F35]' : 'bg-[#EFEFE7] text-[#555]'
                                            }`}>
                                                {pump.healthScore ?? 100}%
                                            </span>
                                        </button>
                                    );
                                })}
                            </div>
                        )}
                    </div>

                    <div className="mt-5 pt-4 border-t border-[#F0EFEA] text-xs text-[#858A80] flex justify-between items-center">
                        <span>Digital Twin Target:</span>
                        <span className="font-mono font-bold text-[#173F35] bg-[#DCE7D8] px-2 py-0.5 rounded text-[0.7rem]">
                            {activePump ? activePump.id : 'NONE'}
                        </span>
                    </div>
                </div>
            </div>
            )}

            {/* CAD Digital Twin Schematic (only rendered when an actual pump exists) */}
            {activePump && (
                <div>
                    <div className="flex items-center justify-between mb-2 flex-wrap gap-2">
                        <div className="flex items-center gap-2">
                            <span className="text-xs font-extrabold uppercase tracking-wider text-[#173F35]">
                                CAD Digital Twin Schematic & Live Probes
                            </span>
                            <span className="text-[0.68rem] font-mono px-2 py-0.5 rounded bg-[#ECEBE4] text-[#555A52] border border-[#D5D4CA]">
                                Focus: {activePump.name}
                            </span>
                        </div>
                        <span className="text-[0.7rem] text-[#858A80]">
                            Click on probes (VIB, TEMP, BAR, AMPS) to chart live readings
                        </span>
                    </div>

                    <PumpSchematic
                        pump={activePump}
                        activeMetric={selectedSensorMetric}
                        onSelectMetric={(m) => setSelectedSensorMetric(m)}
                    />
                </div>
            )}

            {/* Live Telemetry Curve & Live Alerts Briefing */}
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
                <div className="lg:col-span-7 agri-card space-y-4">
                    <div className="flex flex-wrap items-center justify-between pb-3.5 mb-3 border-b border-[#F0EFEA] gap-2">
                        <div>
                            <h3 className="text-xs font-extrabold tracking-wider text-[#173F35] uppercase">
                                Live Sensor Telemetry Series
                            </h3>
                            <p className="text-[0.7rem] text-[#858A80] mt-0.5">
                                Parameter: <strong className="text-[#173F35] uppercase">{selectedSensorMetric}</strong> {activePump ? `on ${activePump.id}` : ''}
                            </p>
                        </div>

                        <div className="flex gap-1 bg-[#EFEFE7] p-1 rounded-lg text-[0.7rem] font-semibold">
                            {[
                                { id: 'vibration', label: 'Vibration' },
                                { id: 'temperature', label: 'Temp' },
                                { id: 'pressure', label: 'Pressure' },
                                { id: 'current', label: 'Current' },
                            ].map((tab) => (
                                <button
                                    key={tab.id}
                                    type="button"
                                    onClick={() => setSelectedSensorMetric(tab.id)}
                                    className={`px-2.5 py-1 rounded-md transition-all ${
                                        selectedSensorMetric === tab.id
                                            ? 'bg-[#173F35] text-white shadow-xs'
                                            : 'text-[#555] hover:text-[#173F35]'
                                    }`}
                                >
                                    {tab.label}
                                </button>
                            ))}
                        </div>
                    </div>

                    <div className="h-60 w-full relative">
                        {timeseries.length === 0 ? (
                            <div className="h-full flex flex-col items-center justify-center text-xs text-[#858A80] bg-[#FAF9F5] rounded-lg border border-[#E6E5DC]">
                                <Clock size={22} className="mb-2 text-[#858A80]" />
                                <span className="font-semibold">No telemetry points recorded yet</span>
                                <span className="text-[0.7rem] mt-1">Real ESP32 packets will plot here in real time.</span>
                            </div>
                        ) : (
                            <ResponsiveContainer width="100%" height="100%">
                                <AreaChart data={timeseries} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                                    <defs>
                                        <linearGradient id="metricGrad" x1="0" y1="0" x2="0" y2="1">
                                            <stop offset="5%" stopColor={selectedSensorMetric === 'vibration' ? '#D94C45' : '#173F35'} stopOpacity={0.25} />
                                            <stop offset="95%" stopColor={selectedSensorMetric === 'vibration' ? '#D94C45' : '#173F35'} stopOpacity={0.0} />
                                        </linearGradient>
                                    </defs>
                                    <CartesianGrid strokeDasharray="3 3" stroke="#E6E5DC" vertical={false} />
                                    <XAxis dataKey="time" stroke="#858A80" fontSize={11} tickLine={false} />
                                    <YAxis stroke="#858A80" fontSize={11} tickLine={false} />
                                    <Tooltip
                                        contentStyle={{
                                            backgroundColor: '#102D27',
                                            border: '1px solid #1C4B40',
                                            borderRadius: '6px',
                                            color: '#FFFFFF',
                                            fontSize: '12px',
                                            fontFamily: 'monospace',
                                        }}
                                    />
                                    {selectedSensorMetric === 'vibration' && (
                                        <ReferenceLine
                                            y={4.5}
                                            stroke="#D94C45"
                                            strokeDasharray="3 3"
                                            label={{ value: 'ISO ZONE C (4.5)', fill: '#D94C45', fontSize: 10, position: 'right' }}
                                        />
                                    )}
                                    <Area
                                        type="monotone"
                                        dataKey={currentDataKey}
                                        stroke={selectedSensorMetric === 'vibration' ? '#D94C45' : '#173F35'}
                                        strokeWidth={2.5}
                                        fillOpacity={1}
                                        fill="url(#metricGrad)"
                                    />
                                </AreaChart>
                            </ResponsiveContainer>
                        )}
                    </div>

                    <div className="mt-4 pt-3.5 border-t border-[#F0EFEA] flex justify-between text-xs text-[#858A80]">
                        <span>Samples loaded: {timeseries.length}</span>
                        <span className="font-mono text-[#173F35] font-bold">Observed Peak: {peakVal.toFixed(2)}</span>
                    </div>
                </div>

                {/* Live Alert Stream */}
                <div className="lg:col-span-5 agri-card flex flex-col justify-between">
                    <div>
                        <div className="flex items-center justify-between pb-3.5 mb-3 border-b border-[#F0EFEA]">
                            <h3 className="text-xs font-extrabold tracking-wider text-[#173F35] uppercase flex items-center gap-2">
                                <Sparkles size={14} className="text-[#173F35]" />
                                Live Anomaly Alerts
                            </h3>
                            <span className="text-[0.68rem] font-mono px-1.5 py-0.5 rounded bg-[#ECEBE4] text-[#555A52] border border-[#D5D4CA]">
                                {alerts.length} ACTIVE
                            </span>
                        </div>

                        <div className="space-y-3 mt-3 max-h-64 overflow-y-auto">
                            {alerts.length === 0 ? (
                                <div className="py-12 text-center text-xs text-[#858A80] space-y-2">
                                    <CheckCircle2 size={24} className="mx-auto text-[#2E7D32]" />
                                    <div className="font-semibold text-[#173F35]">0 Active Anomaly Alerts</div>
                                    <p className="text-[0.7rem]">Real alerts appear automatically when ML detects persistent degradation.</p>
                                </div>
                            ) : (
                                alerts.slice(0, 5).map((b, idx) => (
                                    <div key={b.id || idx} className="p-3.5 rounded-xl bg-[#F6F5EF] border border-[#E6E5DC] text-xs">
                                        <div className="flex items-center justify-between">
                                            <div className="font-bold text-[#252B28] flex items-center gap-1.5">
                                                <span className={`w-2 h-2 rounded-full ${b.severity === 'CRITICAL' ? 'bg-[#D94C45]' : 'bg-[#E7A944]'}`}></span>
                                                {b.title}
                                            </div>
                                            {b.pumpId && (
                                                <span className="font-mono text-[0.65rem] font-bold bg-[#DCE7D8] text-[#173F35] px-1.5 py-0.5 rounded">
                                                    {b.pumpId}
                                                </span>
                                            )}
                                        </div>
                                        <p className="text-[#555A52] text-[0.72rem] mt-1.5 leading-relaxed">
                                            {b.summary || b.message}
                                        </p>
                                    </div>
                                ))
                            )}
                        </div>
                    </div>

                    <button
                        onClick={() => navigate('/diagnostics')}
                        className="mt-5 w-full py-2.5 rounded-lg bg-[#173F35] text-white font-bold text-xs hover:bg-[#12332B] transition-colors flex items-center justify-center gap-1.5 shadow-xs"
                    >
                        <span>Open Technical AI Diagnostics</span>
                        <ChevronRight size={14} className={isArabic ? 'rotate-180' : ''} />
                    </button>
                </div>
            </div>

            {/* Live Latest WebSocket Event Feed */}
            {lastPacket && (
                <div className="agri-card">
                    <div className="flex items-center justify-between pb-3 mb-2 border-b border-[#F0EFEA]">
                        <h3 className="text-xs font-extrabold tracking-wider text-[#173F35] uppercase flex items-center gap-2">
                            <Clock size={14} /> Latest Live WebSocket Packet
                        </h3>
                        <span className="font-mono text-[0.68rem] text-[#173F35]">
                            Device: {lastPacket.deviceId || lastPacket.pumpId} • RSSI: {lastPacket.rssi ?? '--'} dBm
                        </span>
                    </div>
                    <div className="text-xs font-mono text-[#555A52]">
                        Pump {lastPacket.pumpId} • Vibration={Number(lastPacket.readings?.sensor_00 || 0).toFixed(3)} mm/s • Flow={Number(lastPacket.readings?.sensor_28 || 0).toFixed(2)} L/min • Current={Number(lastPacket.readings?.sensor_05 || 0).toFixed(2)} A • Status={lastPacket.severity}
                    </div>
                </div>
            )}
        </div>
    );
};

export default HomePage;
