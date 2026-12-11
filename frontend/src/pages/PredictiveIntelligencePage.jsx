import React, { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import {
    BrainCircuit, AlertTriangle, ArrowRight,
    Sparkles, CheckCircle2, Wrench, Calendar, Info, RefreshCw, Cpu
} from 'lucide-react';
import {
    ResponsiveContainer, Line, XAxis, YAxis,
    CartesianGrid, Tooltip, AreaChart, Area
} from 'recharts';
import { pumpService, workOrderService } from '../services/api';

const PredictiveIntelligencePage = () => {
    const navigate = useNavigate();
    const [pumps, setPumps] = useState([]);
    const [workOrders, setWorkOrders] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState(null);
    const [selectedPumpId, setSelectedPumpId] = useState('');
    const [rulData, setRulData] = useState(null);
    const [aiConfig, setAiConfig] = useState(null);
    const [predictResult, setPredictResult] = useState(null);
    const [predictLoading, setPredictLoading] = useState(false);

    const loadPumps = useCallback(async () => {
        setLoading(true);
        setError(null);
        try {
            const [res, woRes] = await Promise.all([
                pumpService.getPumps(),
                workOrderService.getWorkOrders(),
            ]);
            const list = Array.isArray(res?.data) ? res.data : [];
            setPumps(list);
            setWorkOrders(Array.isArray(woRes?.data) ? woRes.data : []);
            if (list.length > 0) {
                const sorted = [...list].sort((a, b) => (a.rulHours ?? 9999) - (b.rulHours ?? 9999));
                setSelectedPumpId((prev) => (prev && list.some((p) => p.id === prev) ? prev : sorted[0].id));
            } else {
                setSelectedPumpId('');
            }
        } catch (err) {
            setError(err?.userMessage || 'Could not load predictive telemetry');
        } finally {
            setLoading(false);
        }
    }, []);

    useEffect(() => {
        loadPumps();
        pumpService.getAIModelConfig().then((res) => {
            if (res?.data) setAiConfig(res.data);
        }).catch(() => {});
    }, [loadPumps]);

    useEffect(() => {
        if (!selectedPumpId) {
            setRulData(null);
            return;
        }
        pumpService.getPumpRul(selectedPumpId)
            .then((res) => setRulData(res?.data || null))
            .catch(() => setRulData(null));
    }, [selectedPumpId]);

    const atRiskPumps = [...pumps].sort((a, b) => (a.rulHours ?? 9999) - (b.rulHours ?? 9999));
    const selectedPump = pumps.find((p) => p.id === selectedPumpId) || atRiskPumps[0] || null;

    const handleRunPrediction = async () => {
        if (!selectedPump) return;
        setPredictLoading(true);
        try {
            const m = selectedPump.metrics || {};
            const res = await pumpService.predictPumpHealth({
                pump_id: selectedPump.id,
                mode: 'prototype',
                sensor_00: Number(m.vibrationRms ?? 0),
                sensor_04: Number(m.rpm ?? 2500),
                sensor_05: Number(m.motorCurrent ?? 0),
                sensor_11: Number(m.motorCurrent ?? 0),
                sensor_13: Number(m.vibrationRms ?? 0),
                sensor_28: Number(m.flowRate ?? 0),
                sensor_40: Number(m.casingTemp ?? 0),
                sensor_48: m.dischargePressure ?? null,
            }, { hydrate: true });
            setPredictResult(res.data);
        } catch (err) {
            setError(err?.message || 'Prediction inference error');
        } finally {
            setPredictLoading(false);
        }
    };

    return (
        <div className="max-w-7xl mx-auto space-y-7">
            <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 border-b border-[#E6E5DC] pb-5">
                <div>
                    <div className="flex items-center gap-2 mb-1.5">
                        <span className="text-[0.68rem] font-mono tracking-widest uppercase font-extrabold px-2 py-0.5 rounded bg-[#173F35] text-[#C7F36B]">
                            RELIABILITY FORESIGHT WORKSPACE
                        </span>
                        <span className="text-[0.68rem] font-mono px-2 py-0.5 rounded bg-[#DCE7D8] text-[#173F35] font-bold">
                            LIVE WEIBULL + EXTRATREES
                        </span>
                    </div>
                    <h1 className="text-3xl font-extrabold text-[#173F35] tracking-tight">
                        Predictive Intelligence & RUL Analysis
                    </h1>
                    <p className="text-sm text-[#858A80] mt-1 max-w-2xl leading-relaxed">
                        Physics-informed Remaining Useful Life (RUL) projections computed strictly from live Neon PostgreSQL telemetry.
                    </p>
                </div>

                <div className="flex items-center gap-2.5">
                    <button onClick={() => navigate('/diagnostics')} className="agri-btn agri-btn-lime text-xs">
                        <Sparkles size={14} /> Run AI Diagnostic Query
                    </button>
                    <button onClick={() => navigate('/maintenance')} className="agri-btn agri-btn-outline text-xs">
                        <Wrench size={14} /> Manage Work Orders
                    </button>
                </div>
            </div>

            {error && (
                <div className="p-3 bg-[#FDECEC] border border-[#F8B4B1] rounded-lg text-xs text-[#9E1F1A] flex items-center justify-between">
                    <div className="flex items-center gap-2"><AlertTriangle size={15} /><span>{error}</span></div>
                    <button onClick={loadPumps} className="underline font-bold text-xs flex items-center gap-1">
                        <RefreshCw size={12} /> Retry
                    </button>
                </div>
            )}

            <div className="bg-[#EFEFE7] border border-[#D8D7CD] rounded-md p-3.5 flex items-start gap-3 text-xs text-[#555A52]">
                <Info size={16} className="text-[#173F35] flex-shrink-0 mt-0.5" />
                <div>
                    <strong className="text-[#173F35]">Zero-Fake-Data Model Mode:</strong> RUL decay curves and subsystem health indices are calculated live from ESP32 packets stored in Neon PostgreSQL.
                </div>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
                {/* Left: Live Monitored Pumps */}
                <div className="lg:col-span-4 bg-white border border-[#E6E5DC] rounded-lg p-5 shadow-sm flex flex-col justify-between">
                    <div>
                        <div className="flex items-center justify-between pb-3 border-b border-[#F0EFEA]">
                            <h3 className="text-xs font-extrabold tracking-wider text-[#173F35] uppercase">
                                Live Ranked Assets ({loading ? '...' : atRiskPumps.length})
                            </h3>
                            <span className="text-[0.68rem] font-mono text-[#173F35] font-bold">Sorted by RUL</span>
                        </div>

                        {atRiskPumps.length === 0 ? (
                            <div className="p-8 text-center text-xs text-[#858A80] space-y-2">
                                <Cpu size={24} className="mx-auto text-[#858A80]" />
                                <div className="font-bold text-[#173F35]">0 Pumps In Database</div>
                                <div>Connect your ESP32 hardware rig to generate real ML & Weibull RUL profiles.</div>
                            </div>
                        ) : (
                            <div className="divide-y divide-[#F6F5EF] mt-3 space-y-1">
                                {atRiskPumps.map((p, idx) => {
                                    const isSelected = selectedPump?.id === p.id;
                                    return (
                                        <button
                                            key={p.id}
                                            onClick={() => setSelectedPumpId(p.id)}
                                            className={`w-full text-left p-3 rounded-md transition-all ${
                                                isSelected ? 'bg-[#173F35] text-white shadow-sm' : 'hover:bg-[#F6F5EF] text-[#252B28]'
                                            }`}
                                        >
                                            <div className="flex items-start justify-between">
                                                <div className="flex items-center gap-2">
                                                    <span className={`w-5 h-5 rounded-full flex items-center justify-center text-[0.65rem] font-bold font-mono ${
                                                        isSelected ? 'bg-[#C7F36B] text-[#173F35]' : 'bg-[#EFEFE7] text-[#555]'
                                                    }`}>
                                                        #{idx + 1}
                                                    </span>
                                                    <div>
                                                        <div className="font-extrabold text-xs">{p.id} — {p.name}</div>
                                                        <div className={`text-[0.68rem] ${isSelected ? 'text-[#DCE7D8]' : 'text-[#858A80]'}`}>
                                                            {p.model || 'ESP32 Rig'}
                                                        </div>
                                                    </div>
                                                </div>
                                                <span className={`text-[0.65rem] font-bold font-mono px-1.5 py-0.5 rounded ${
                                                    p.status === 'CRITICAL' ? 'bg-[#D94C45] text-white' :
                                                    p.status === 'WARNING' ? 'bg-[#E7A944] text-[#252B28]' : 'bg-[#DCE7D8] text-[#173F35]'
                                                }`}>
                                                    {p.status}
                                                </span>
                                            </div>
                                            <div className={`mt-2 text-xs font-medium ${isSelected ? 'text-[#C7F36B]' : 'text-[#173F35]'}`}>
                                                {p.failureMode || 'Nominal Live Operation'}
                                            </div>
                                            <div className="mt-1.5 flex items-center justify-between text-[0.7rem] font-mono">
                                                <span className={isSelected ? 'text-[#DCE7D8]' : 'text-[#858A80]'}>
                                                    RUL: <strong>{p.rulHours != null ? `${p.rulHours}h` : '--'}</strong>
                                                </span>
                                                <span className={isSelected ? 'text-[#C7F36B]' : 'text-[#173F35]'}>
                                                    Health: {p.healthScore ?? '--'}%
                                                </span>
                                            </div>
                                        </button>
                                    );
                                })}
                            </div>
                        )}
                    </div>
                </div>

                {/* Right: Live RUL Curve & Causal ML Panel */}
                <div className="lg:col-span-8 space-y-6">
                    <div className="bg-white border border-[#E6E5DC] rounded-lg p-5 shadow-sm">
                        <div className="flex flex-wrap items-center justify-between pb-3 border-b border-[#F0EFEA] gap-2">
                            <div>
                                <h3 className="text-xs font-extrabold tracking-wider text-[#173F35] uppercase">
                                    Remaining Useful Life Curve {selectedPump ? `— ${selectedPump.id}` : ''}
                                </h3>
                                <p className="text-[0.72rem] text-[#858A80] mt-0.5">
                                    {rulData ? `Window: ${rulData.rulWindow} • Urgency: ${rulData.maintenanceUrgency || rulData.urgency}` : 'Select an active pump to evaluate live Weibull curve'}
                                </p>
                            </div>
                            {rulData?.fmeaReference && (
                                <span className="text-xs font-mono font-bold text-[#173F35] bg-[#DCE7D8] px-2 py-1 rounded">
                                    {rulData.fmeaReference}
                                </span>
                            )}
                        </div>

                        <div className="h-64 mt-4 w-full">
                            {rulData?.decayCurve ? (
                                <ResponsiveContainer width="100%" height="100%">
                                    <AreaChart data={rulData.decayCurve} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                                        <defs>
                                            <linearGradient id="rulGrad" x1="0" y1="0" x2="0" y2="1">
                                                <stop offset="5%" stopColor="#173F35" stopOpacity={0.3} />
                                                <stop offset="95%" stopColor="#173F35" stopOpacity={0.0} />
                                            </linearGradient>
                                        </defs>
                                        <CartesianGrid strokeDasharray="3 3" stroke="#E6E5DC" vertical={false} />
                                        <XAxis dataKey="hoursOperating" stroke="#858A80" fontSize={11} tickLine={false} unit="h" />
                                        <YAxis stroke="#858A80" fontSize={11} tickLine={false} unit="%" />
                                        <Tooltip />
                                        <Area type="monotone" dataKey="projectedDecay" stroke="#173F35" strokeWidth={2.5} fill="url(#rulGrad)" />
                                        <Line type="monotone" dataKey="thresholdWarning" stroke="#E7A944" strokeDasharray="4 4" dot={false} />
                                    </AreaChart>
                                </ResponsiveContainer>
                            ) : (
                                <div className="h-full flex flex-col items-center justify-center bg-[#FAF9F5] rounded border border-[#E6E5DC] text-xs text-[#858A80]">
                                    <CheckCircle2 size={22} className="mb-2 text-[#173F35]" />
                                    <span>No RUL decay curve available until live pump telemetry arrives.</span>
                                </div>
                            )}
                        </div>

                        {rulData?.recommendedAction && (
                            <div className="mt-3 p-3 rounded bg-[#F6F5EF] border border-[#E6E5DC] text-xs text-[#173F35]">
                                <strong>Prescribed Engineering Action:</strong> {rulData.recommendedAction}
                            </div>
                        )}
                    </div>

                    {/* Live Causal ML Inference Runner */}
                    <div className="bg-[#102D27] text-white border border-[#1C4B40] rounded-lg p-5 shadow-lg space-y-4">
                        <div className="flex flex-wrap items-center justify-between pb-3 border-b border-[#1C4B40] gap-2">
                            <div className="flex items-center gap-2">
                                <BrainCircuit size={18} className="text-[#C7F36B]" />
                                <div>
                                    <h3 className="text-xs font-extrabold tracking-wider text-[#C7F36B] uppercase">
                                        Live Causal AI Engine (ExtraTrees + Weibull RUL)
                                    </h3>
                                    <div className="text-[0.68rem] text-[#A0ABA4] font-mono mt-0.5">
                                        Model: {aiConfig?.model_metadata?.model_architecture || 'ExtraTreesClassifier'}
                                    </div>
                                </div>
                            </div>
                            <button
                                onClick={handleRunPrediction}
                                disabled={predictLoading || !selectedPump}
                                className="px-3 py-1.5 rounded bg-[#C7F36B] text-[#173F35] font-extrabold text-xs flex items-center gap-1.5 hover:bg-[#b5e357] disabled:opacity-50"
                            >
                                <RefreshCw size={13} className={predictLoading ? 'animate-spin' : ''} />
                                {predictLoading ? 'Evaluating...' : 'Run Live Inference'}
                            </button>
                        </div>

                        {predictResult ? (
                            <div className="grid grid-cols-2 md:grid-cols-5 gap-3 text-xs font-mono">
                                <div className="p-3 bg-[#0B231E] rounded border border-[#1C4B40]">
                                    <div className="text-[#A0ABA4] text-[0.65rem]">Classification</div>
                                    <div className="text-base font-bold text-[#C7F36B] mt-1">{predictResult.status}</div>
                                </div>
                                <div className="p-3 bg-[#0B231E] rounded border border-[#1C4B40]">
                                    <div className="text-[#A0ABA4] text-[0.65rem]">Health Index</div>
                                    <div className="text-base font-bold mt-1">{predictResult.health_index_pct?.toFixed(1) ?? '--'}%</div>
                                </div>
                                <div className="p-3 bg-[#0B231E] rounded border border-[#1C4B40]">
                                    <div className="text-[#A0ABA4] text-[0.65rem]">Risk Score</div>
                                    <div className="text-base font-bold text-[#C7F36B] mt-1">{predictResult.risk_score?.toFixed(4) ?? '0.0000'}</div>
                                </div>
                                <div className="p-3 bg-[#0B231E] rounded border border-[#1C4B40]">
                                    <div className="text-[#A0ABA4] text-[0.65rem]">RUL Estimate</div>
                                    <div className="text-base font-bold mt-1">{predictResult.rul_hours != null ? `${predictResult.rul_hours}h` : '--'}</div>
                                </div>
                                <div className="p-3 bg-[#0B231E] rounded border border-[#1C4B40]">
                                    <div className="text-[#A0ABA4] text-[0.65rem]">Attributed Sensor</div>
                                    <div className="text-sm font-bold mt-1">{predictResult.attributed_sensor || 'Nominal'}</div>
                                </div>
                            </div>
                        ) : (
                            <div className="text-xs text-[#A0ABA4] font-mono bg-[#0B231E] p-3 rounded border border-[#1C4B40]">
                                {selectedPump
                                    ? `Ready to evaluate live telemetry from ${selectedPump.id} against ExtraTrees model.`
                                    : 'Waiting for an online pump in Neon DB before running ML inference.'}
                            </div>
                        )}
                    </div>
                </div>
            </div>

            {/* Live Work Orders Intervention Timeline */}
            <div className="bg-white border border-[#E6E5DC] rounded-lg p-5 shadow-sm">
                <div className="flex items-center justify-between pb-3 border-b border-[#F0EFEA]">
                    <div className="flex items-center gap-2">
                        <Calendar size={16} className="text-[#173F35]" />
                        <h3 className="text-xs font-extrabold tracking-wider text-[#173F35] uppercase">
                            Active Maintenance Work Orders ({workOrders.length})
                        </h3>
                    </div>
                    <button onClick={() => navigate('/maintenance')} className="text-xs font-bold text-[#173F35] flex items-center gap-1 hover:underline">
                        Open CMMS <ArrowRight size={12} />
                    </button>
                </div>

                {workOrders.length === 0 ? (
                    <div className="py-8 text-center text-xs text-[#858A80]">
                        0 Scheduled Work Orders — AI-triggered or manual maintenance tasks appear here.
                    </div>
                ) : (
                    <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mt-4">
                        {workOrders.slice(0, 6).map((wo) => (
                            <div key={wo.id} className="p-3.5 rounded-lg border bg-[#FAF9F5] border-[#E6E5DC] text-xs space-y-2">
                                <div className="flex justify-between items-center">
                                    <span className="font-mono font-bold text-[#173F35]">{wo.pumpId}</span>
                                    <span className="font-mono text-[0.65rem] px-1.5 py-0.5 rounded bg-[#DCE7D8] text-[#173F35] font-bold">{wo.status}</span>
                                </div>
                                <div className="font-bold text-[#252B28]">{wo.title}</div>
                                <div className="text-[0.7rem] text-[#858A80]">{wo.safetyRequirements}</div>
                            </div>
                        ))}
                    </div>
                )}
            </div>
        </div>
    );
};

export default PredictiveIntelligencePage;
