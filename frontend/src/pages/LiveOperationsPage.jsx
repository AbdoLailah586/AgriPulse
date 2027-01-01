import React, { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import {
    Activity, Search, AlertTriangle, CheckCircle2,
    X, Sliders, Play, Square, RefreshCw, Cpu
} from 'lucide-react';
import { pumpService, dashboardService } from '../services/api';
import { useLiveTelemetry } from '../hooks/useLiveTelemetry';
import { TableSkeleton } from '../components/Skeletons';

const LiveOperationsPage = () => {
    const navigate = useNavigate();
    const [pumps, setPumps] = useState([]);
    const [sectors, setSectors] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState(null);

    const [searchQuery, setSearchQuery] = useState('');
    const [statusFilter, setStatusFilter] = useState('ALL');
    const [sectorFilter, setSectorFilter] = useState('ALL');
    const [selectedPump, setSelectedPump] = useState(null);

    const [controlFreq, setControlFreq] = useState(50.0);
    const [pumpRunning, setPumpRunning] = useState(true);
    const [showSafetyModal, setShowSafetyModal] = useState(false);
    const [safetyModalAction, setSafetyModalAction] = useState('');

    const loadData = useCallback(async () => {
        setLoading(true);
        setError(null);
        try {
            const [pumpsRes, sectorsRes] = await Promise.all([
                pumpService.getPumps(),
                dashboardService.getSectors(),
            ]);
            setPumps(Array.isArray(pumpsRes?.data) ? pumpsRes.data : []);
            setSectors(Array.isArray(sectorsRes?.data) ? sectorsRes.data : []);
        } catch (err) {
            setError(err?.userMessage || 'Could not load fleet telemetry');
        } finally {
            setLoading(false);
        }
    }, []);

    useEffect(() => {
        loadData();
    }, [loadData]);

    const { wsStatus } = useLiveTelemetry({
        onTelemetry: () => loadData(),
    });

    const filteredPumps = pumps.filter((p) => {
        const q = searchQuery.toLowerCase();
        const matchesSearch =
            (p.id || '').toLowerCase().includes(q) ||
            (p.name || '').toLowerCase().includes(q) ||
            (p.model || '').toLowerCase().includes(q);
        const matchesStatus = statusFilter === 'ALL' || p.status === statusFilter;
        const matchesSector = sectorFilter === 'ALL' || p.sectorId === sectorFilter;
        return matchesSearch && matchesStatus && matchesSector;
    });

    const criticalCount = pumps.filter((p) => p.status === 'CRITICAL').length;

    const handleControlClick = (actionName) => {
        setSafetyModalAction(actionName);
        setShowSafetyModal(true);
    };

    const confirmAction = async () => {
        if (selectedPump) {
            try {
                await pumpService.controlPump(selectedPump.id, {
                    action: safetyModalAction,
                    parameters: { frequencyHz: controlFreq },
                });
            } catch (e) {}
        }
        if (safetyModalAction === 'TOGGLE_RUN') {
            setPumpRunning(!pumpRunning);
        }
        setShowSafetyModal(false);
    };

    return (
        <div className="max-w-7xl mx-auto space-y-6">
            <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 border-b border-[#E6E5DC] pb-4">
                <div>
                    <div className="flex items-center gap-2 mb-1">
                        <span className="text-[0.68rem] font-mono tracking-widest uppercase font-extrabold px-2 py-0.5 rounded bg-[#173F35] text-[#C7F36B]">
                            INDUSTRIAL SCADA MONITORING
                        </span>
                        <span className="text-[0.68rem] font-mono px-2 py-0.5 rounded bg-[#DCE7D8] text-[#173F35] font-bold">
                            WS: {wsStatus.toUpperCase()}
                        </span>
                    </div>
                    <h1 className="text-3xl font-extrabold text-[#173F35] tracking-tight">Live Fleet Operations</h1>
                    <p className="text-sm text-[#858A80] mt-0.5">
                        Real-time telemetry matrix synchronized with Neon PostgreSQL & ESP32 WebSockets.
                    </p>
                </div>

                <div className="flex items-center gap-2 text-xs font-mono">
                    <span className="px-2.5 py-1 rounded bg-white border border-[#D8D7CD] text-[#173F35] font-bold">
                        Total Online: {pumps.length}
                    </span>
                    <span className="px-2.5 py-1 rounded bg-[#FDECEC] border border-[#F8B4B1] text-[#D94C45] font-bold">
                        Critical: {criticalCount}
                    </span>
                    <button onClick={loadData} className="p-1.5 rounded border border-[#D8D7CD] bg-white hover:bg-[#FAF9F5]">
                        <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
                    </button>
                </div>
            </div>

            <div className="bg-white border border-[#E6E5DC] rounded-lg p-3.5 shadow-sm flex flex-wrap items-center justify-between gap-3 text-xs">
                <div className="relative flex-1 min-w-[200px] max-w-md">
                    <Search size={15} className="absolute left-3 top-2.5 text-[#858A80]" />
                    <input
                        type="text"
                        value={searchQuery}
                        onChange={(e) => setSearchQuery(e.target.value)}
                        placeholder="Filter by Pump ID, name, or model..."
                        className="w-full pl-9 pr-3 py-1.5 rounded-md border border-[#D8D7CD] text-xs focus:outline-none focus:border-[#173F35]"
                    />
                </div>

                <div className="flex items-center gap-2 flex-wrap">
                    <div className="flex items-center gap-1.5">
                        <span className="text-[#858A80]">Sector:</span>
                        <select
                            value={sectorFilter}
                            onChange={(e) => setSectorFilter(e.target.value)}
                            className="px-2.5 py-1.5 rounded border border-[#D8D7CD] bg-white font-medium text-xs text-[#252B28]"
                        >
                            <option value="ALL">All Sectors</option>
                            {sectors.map((s) => (
                                <option key={s.id} value={s.id}>{s.name}</option>
                            ))}
                        </select>
                    </div>

                    <div className="flex items-center gap-1.5">
                        <span className="text-[#858A80]">Status:</span>
                        <select
                            value={statusFilter}
                            onChange={(e) => setStatusFilter(e.target.value)}
                            className="px-2.5 py-1.5 rounded border border-[#D8D7CD] bg-white font-medium text-xs text-[#252B28]"
                        >
                            <option value="ALL">All States</option>
                            <option value="CRITICAL">Critical Alarms</option>
                            <option value="WARNING">Warning</option>
                            <option value="HEALTHY">Healthy</option>
                            <option value="STANDBY">Standby</option>
                        </select>
                    </div>
                </div>
            </div>

            {error && (
                <div className="p-3 bg-[#FDECEC] border border-[#F8B4B1] rounded-lg text-xs text-[#9E1F1A] flex items-center justify-between">
                    <span>{error}</span>
                    <button onClick={loadData} className="underline font-bold text-xs flex items-center gap-1">
                        <RefreshCw size={12} /> Retry
                    </button>
                </div>
            )}

            <div className="bg-white border border-[#E6E5DC] rounded-lg shadow-sm overflow-hidden">
                {loading && filteredPumps.length === 0 ? (
                    <TableSkeleton rows={5} />
                ) : (
                <div className="overflow-x-auto">
                    <table className="w-full text-left border-collapse text-xs">
                        <thead>
                            <tr className="bg-[#FAF9F5] border-b border-[#E6E5DC] text-[#858A80] uppercase font-bold tracking-wider text-[0.68rem]">
                                <th className="py-3 px-4">Asset ID</th>
                                <th className="py-3 px-4">Status</th>
                                <th className="py-3 px-4">Vibration (mm/s)</th>
                                <th className="py-3 px-4">Temp (°C)</th>
                                <th className="py-3 px-4">Flow (L/min)</th>
                                <th className="py-3 px-4">Pressure (bar)</th>
                                <th className="py-3 px-4">Amps (A)</th>
                                <th className="py-3 px-4">Health</th>
                                <th className="py-3 px-4 text-right">Control</th>
                            </tr>
                        </thead>
                        <tbody className="divide-y divide-[#F0EFEA]">
                            {filteredPumps.length === 0 ? (
                                <tr>
                                    <td colSpan={9} className="py-12 text-center text-[#858A80]">
                                        <Cpu size={24} className="mx-auto mb-2 text-[#858A80]" />
                                        <div className="font-bold text-[#173F35]">0 Live Pumps Found</div>
                                        <div className="text-[0.72rem] mt-1">
                                            Connect your ESP32 edge rig or power on the hotspot to start live packet streaming.
                                        </div>
                                    </td>
                                </tr>
                            ) : (
                                filteredPumps.map((p) => (
                                    <tr key={p.id} className="hover:bg-[#FAF9F5] transition-colors">
                                        <td className="py-3 px-4">
                                            <div className="font-extrabold text-[#173F35]">{p.id}</div>
                                            <div className="text-[0.68rem] text-[#858A80]">{p.name}</div>
                                        </td>
                                        <td className="py-3 px-4">
                                            <span className={`px-2 py-0.5 rounded font-mono font-bold text-[0.68rem] ${
                                                p.status === 'CRITICAL' ? 'bg-[#FDECEC] text-[#D94C45]' :
                                                p.status === 'WARNING' ? 'bg-[#FDF4E6] text-[#925805]' :
                                                'bg-[#DCE7D8] text-[#173F35]'
                                            }`}>
                                                {p.status}
                                            </span>
                                        </td>
                                        <td className="py-3 px-4 font-mono">{Number(p.metrics?.vibrationRms ?? 0).toFixed(2)}</td>
                                        <td className="py-3 px-4 font-mono">{Number(p.metrics?.casingTemp ?? 0).toFixed(1)}</td>
                                        <td className="py-3 px-4 font-mono">{Number(p.metrics?.flowRate ?? 0).toFixed(2)}</td>
                                        <td className="py-3 px-4 font-mono">{Number(p.metrics?.dischargePressure ?? 0).toFixed(2)}</td>
                                        <td className="py-3 px-4 font-mono">{Number(p.metrics?.motorCurrent ?? 0).toFixed(2)}</td>
                                        <td className="py-3 px-4 font-mono font-bold text-[#173F35]">{p.healthScore ?? 100}%</td>
                                        <td className="py-3 px-4 text-right">
                                            <button
                                                onClick={() => setSelectedPump(p)}
                                                className="px-2.5 py-1 rounded bg-[#EFEFE7] hover:bg-[#173F35] hover:text-white text-[#173F35] font-bold transition-colors"
                                            >
                                                Inspect / VFD
                                            </button>
                                        </td>
                                    </tr>
                                ))
                            )}
                        </tbody>
                    </table>
                </div>
                )}
            </div>

            {selectedPump && (
                <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
                    <div className="bg-white rounded-2xl border border-[#D8D7CD] max-w-md w-full p-5 space-y-4 shadow-2xl">
                        <div className="flex items-center justify-between border-b border-[#F0EFEA] pb-3">
                            <div>
                                <div className="font-extrabold text-[#173F35] text-sm">{selectedPump.id} — {selectedPump.name}</div>
                                <div className="text-[0.7rem] text-[#858A80] font-mono">{selectedPump.model}</div>
                            </div>
                            <button onClick={() => setSelectedPump(null)} className="text-[#858A80] hover:text-black">
                                <X size={18} />
                            </button>
                        </div>

                        <div className="space-y-3 text-xs">
                            <div>
                                <div className="flex justify-between font-bold mb-1">
                                    <span>VFD Target Frequency (Hz)</span>
                                    <span className="font-mono text-[#173F35]">{controlFreq} Hz</span>
                                </div>
                                <input
                                    type="range"
                                    min="30"
                                    max="60"
                                    step="0.5"
                                    value={controlFreq}
                                    onChange={(e) => setControlFreq(Number(e.target.value))}
                                    className="w-full accent-[#173F35]"
                                />
                            </div>
                            <div className="flex gap-2">
                                <button
                                    onClick={() => handleControlClick('SET_VFD_FREQUENCY')}
                                    className="flex-1 py-2 rounded-lg bg-[#173F35] text-white font-bold flex items-center justify-center gap-1"
                                >
                                    <Sliders size={14} /> Apply VFD Command
                                </button>
                                <button
                                    onClick={() => handleControlClick('TOGGLE_RUN')}
                                    className="px-3 py-2 rounded-lg bg-[#D94C45] text-white font-bold flex items-center gap-1"
                                >
                                    {pumpRunning ? <Square size={14} /> : <Play size={14} />}
                                    {pumpRunning ? 'Stop' : 'Start'}
                                </button>
                            </div>
                            <button
                                onClick={() => navigate('/diagnostics')}
                                className="w-full py-2 rounded-lg bg-[#EFEFE7] text-[#173F35] font-bold"
                            >
                                Run AI Root-Cause Analysis
                            </button>
                        </div>
                    </div>
                </div>
            )}

            {showSafetyModal && (
                <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
                    <div className="bg-white rounded-2xl max-w-sm w-full p-5 space-y-4 shadow-2xl border border-[#F8B4B1]">
                        <div className="flex items-center gap-2 text-[#9E1F1A] font-extrabold text-sm">
                            <AlertTriangle size={18} />
                            <span>Confirm Control Dispatch</span>
                        </div>
                        <p className="text-xs text-[#555A52]">
                            Dispatch command <strong>{safetyModalAction}</strong> to <strong>{selectedPump?.id}</strong> at {controlFreq} Hz?
                        </p>
                        <div className="flex gap-2 justify-end">
                            <button onClick={() => setShowSafetyModal(false)} className="px-3 py-1.5 rounded bg-[#EFEFE7] text-xs font-bold">Cancel</button>
                            <button onClick={confirmAction} className="px-3 py-1.5 rounded bg-[#173F35] text-white text-xs font-bold flex items-center gap-1">
                                <CheckCircle2 size={13} /> Confirm
                            </button>
                        </div>
                    </div>
                </div>
            )}
        </div>
    );
};

export default LiveOperationsPage;
