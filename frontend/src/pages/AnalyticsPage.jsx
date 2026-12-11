import React, { useState, useEffect, useCallback } from 'react';
import { Download, RefreshCw, Activity } from 'lucide-react';
import {
    ResponsiveContainer, LineChart, Line, XAxis, YAxis,
    CartesianGrid, Tooltip, BarChart, Bar, Legend
} from 'recharts';
import { dashboardService, pumpService } from '../services/api';

const AnalyticsPage = () => {
    const [overview, setOverview] = useState(null);
    const [pumps, setPumps] = useState([]);
    const [selectedPumpId, setSelectedPumpId] = useState('');
    const [timeseries, setTimeseries] = useState([]);
    const [loading, setLoading] = useState(true);

    const loadAll = useCallback(async () => {
        setLoading(true);
        try {
            const [ovRes, pRes] = await Promise.all([
                dashboardService.getDashboardOverview(),
                pumpService.getPumps(),
            ]);
            setOverview(ovRes?.data?.fleetSummary || null);
            const pList = Array.isArray(pRes?.data) ? pRes.data : [];
            setPumps(pList);
            if (pList.length > 0) {
                setSelectedPumpId((prev) => (prev && pList.some((p) => p.id === prev) ? prev : pList[0].id));
            }
        } catch (e) {} finally {
            setLoading(false);
        }
    }, []);

    useEffect(() => {
        loadAll();
    }, [loadAll]);

    useEffect(() => {
        if (!selectedPumpId) {
            setTimeseries([]);
            return;
        }
        pumpService.getPumpTelemetry(selectedPumpId).then((res) => {
            const raw = res?.data?.timeseries || [];
            setTimeseries(
                raw.map((r, idx) => ({
                    idx: idx + 1,
                    time: r.time || `S${idx + 1}`,
                    vibration: Number(r.vibration ?? r.vibrationRms ?? 0),
                    flowRate: Number(r.flowRate ?? 0),
                    current: Number(r.current ?? r.motorCurrent ?? 0),
                    temp: Number(r.temp ?? r.casingTemp ?? 0),
                }))
            );
        }).catch(() => setTimeseries([]));
    }, [selectedPumpId]);

    const exportCsv = () => {
        if (timeseries.length === 0) return;
        const headers = ['time,vibration_mm_s,flow_lpm,current_a,temp_c'];
        const rows = timeseries.map((r) => `${r.time},${r.vibration},${r.flowRate},${r.current},${r.temp}`);
        const blob = new Blob([[...headers, ...rows].join('\n')], { type: 'text/csv' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `agripulse-${selectedPumpId || 'telemetry'}.csv`;
        a.click();
        URL.revokeObjectURL(url);
    };

    return (
        <div className="max-w-7xl mx-auto space-y-6">
            <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 border-b border-[#E6E5DC] pb-4">
                <div>
                    <div className="flex items-center gap-2 mb-1">
                        <span className="text-[0.68rem] font-mono tracking-widest uppercase font-extrabold px-2 py-0.5 rounded bg-[#173F35] text-[#C7F36B]">
                            ENGINEERING ANALYTICS
                        </span>
                        <span className="text-[0.68rem] font-mono px-2 py-0.5 rounded bg-[#DCE7D8] text-[#173F35] font-bold">
                            REAL TELEMETRY HISTORY ONLY
                        </span>
                    </div>
                    <h1 className="text-3xl font-extrabold text-[#173F35] tracking-tight">Hydraulic & Telemetry Analytics</h1>
                    <p className="text-sm text-[#858A80] mt-0.5">Live measurements queried directly from Neon PostgreSQL.</p>
                </div>

                <div className="flex items-center gap-2">
                    {pumps.length > 0 && (
                        <select
                            value={selectedPumpId}
                            onChange={(e) => setSelectedPumpId(e.target.value)}
                            className="px-3 py-1.5 rounded border border-[#D8D7CD] bg-white text-xs font-mono font-bold text-[#173F35]"
                        >
                            {pumps.map((p) => (
                                <option key={p.id} value={p.id}>{p.id}</option>
                            ))}
                        </select>
                    )}
                    <button onClick={loadAll} className="agri-btn agri-btn-outline text-xs">
                        <RefreshCw size={14} className={loading ? 'animate-spin' : ''} /> Refresh
                    </button>
                    <button onClick={exportCsv} disabled={timeseries.length === 0} className="agri-btn agri-btn-outline text-xs disabled:opacity-40">
                        <Download size={14} /> Export CSV
                    </button>
                </div>
            </div>

            <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                <div className="p-4 bg-white border border-[#E6E5DC] rounded-lg shadow-sm">
                    <div className="text-[0.7rem] uppercase font-semibold text-[#858A80]">Live Pumps Online</div>
                    <div className="text-2xl font-extrabold text-[#173F35] font-mono mt-1">{overview?.totalPumps ?? 0}</div>
                </div>
                <div className="p-4 bg-white border border-[#E6E5DC] rounded-lg shadow-sm">
                    <div className="text-[0.7rem] uppercase font-semibold text-[#858A80]">Avg Health Index</div>
                    <div className="text-2xl font-extrabold text-[#173F35] font-mono mt-1">{overview?.avgHealthScore ?? 0}%</div>
                </div>
                <div className="p-4 bg-white border border-[#E6E5DC] rounded-lg shadow-sm">
                    <div className="text-[0.7rem] uppercase font-semibold text-[#858A80]">Total Live Flow</div>
                    <div className="text-2xl font-extrabold text-[#173F35] font-mono mt-1">{overview?.totalFlowRateLpm ?? 0} L/min</div>
                </div>
                <div className="p-4 bg-white border border-[#E6E5DC] rounded-lg shadow-sm">
                    <div className="text-[0.7rem] uppercase font-semibold text-[#858A80]">Active Power Load</div>
                    <div className="text-2xl font-extrabold text-[#173F35] font-mono mt-1">{overview?.totalPowerKw ?? 0} kW</div>
                </div>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
                <div className="lg:col-span-6 bg-white border border-[#E6E5DC] rounded-lg p-5 shadow-sm space-y-3">
                    <h3 className="text-xs font-extrabold tracking-wider text-[#173F35] uppercase pb-3 border-b border-[#F0EFEA]">
                        Vibration & Temperature History {selectedPumpId ? `(${selectedPumpId})` : ''}
                    </h3>
                    <div className="h-64 w-full">
                        {timeseries.length === 0 ? (
                            <div className="h-full flex flex-col items-center justify-center text-xs text-[#858A80] bg-[#FAF9F5] rounded border border-[#E6E5DC]">
                                <Activity size={22} className="mb-2" />
                                <span>0 historical sensor samples in database yet.</span>
                            </div>
                        ) : (
                            <ResponsiveContainer width="100%" height="100%">
                                <LineChart data={timeseries}>
                                    <CartesianGrid strokeDasharray="3 3" stroke="#E6E5DC" />
                                    <XAxis dataKey="time" stroke="#858A80" fontSize={11} />
                                    <YAxis stroke="#858A80" fontSize={11} />
                                    <Tooltip />
                                    <Legend />
                                    <Line name="Vibration (mm/s)" type="monotone" dataKey="vibration" stroke="#D94C45" strokeWidth={2} />
                                    <Line name="Temp (°C)" type="monotone" dataKey="temp" stroke="#173F35" strokeWidth={2} />
                                </LineChart>
                            </ResponsiveContainer>
                        )}
                    </div>
                </div>

                <div className="lg:col-span-6 bg-white border border-[#E6E5DC] rounded-lg p-5 shadow-sm space-y-3">
                    <h3 className="text-xs font-extrabold tracking-wider text-[#173F35] uppercase pb-3 border-b border-[#F0EFEA]">
                        Motor Current (A) & Flow Rate (L/min)
                    </h3>
                    <div className="h-64 w-full">
                        {timeseries.length === 0 ? (
                            <div className="h-full flex flex-col items-center justify-center text-xs text-[#858A80] bg-[#FAF9F5] rounded border border-[#E6E5DC]">
                                <Activity size={22} className="mb-2" />
                                <span>Waiting for live ESP32 current/flow packets.</span>
                            </div>
                        ) : (
                            <ResponsiveContainer width="100%" height="100%">
                                <BarChart data={timeseries}>
                                    <CartesianGrid strokeDasharray="3 3" stroke="#E6E5DC" />
                                    <XAxis dataKey="time" stroke="#858A80" fontSize={11} />
                                    <YAxis stroke="#858A80" fontSize={11} />
                                    <Tooltip />
                                    <Legend />
                                    <Bar name="Current (A)" dataKey="current" fill="#173F35" />
                                    <Bar name="Flow (L/min)" dataKey="flowRate" fill="#2AAB91" />
                                </BarChart>
                            </ResponsiveContainer>
                        )}
                    </div>
                </div>
            </div>
        </div>
    );
};

export default AnalyticsPage;
