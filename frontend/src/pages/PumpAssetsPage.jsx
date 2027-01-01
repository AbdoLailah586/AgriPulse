import React, { useState, useEffect, useCallback } from 'react';
import { Layers, Search, FileText, RefreshCw, Cpu } from 'lucide-react';
import { pumpService } from '../services/api';
import { TableSkeleton } from '../components/Skeletons';

const PumpAssetsPage = () => {
    const [pumps, setPumps] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState(null);
    const [search, setSearch] = useState('');
    const [selectedPump, setSelectedPump] = useState(null);

    const loadPumps = useCallback(async () => {
        setLoading(true);
        setError(null);
        try {
            const res = await pumpService.getPumps();
            const list = Array.isArray(res?.data) ? res.data : [];
            setPumps(list);
            setSelectedPump((prev) => (prev && list.some((p) => p.id === prev.id) ? list.find((p) => p.id === prev.id) : list[0] || null));
        } catch (err) {
            setError(err?.userMessage || 'Could not load pump assets');
        } finally {
            setLoading(false);
        }
    }, []);

    useEffect(() => {
        loadPumps();
    }, [loadPumps]);

    const filtered = pumps.filter((p) =>
        (p.id || '').toLowerCase().includes(search.toLowerCase()) ||
        (p.name || '').toLowerCase().includes(search.toLowerCase()) ||
        (p.model || '').toLowerCase().includes(search.toLowerCase())
    );

    return (
        <div className="max-w-7xl mx-auto space-y-6">
            <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 border-b border-[#E6E5DC] pb-4">
                <div>
                    <div className="flex items-center gap-2 mb-1">
                        <span className="text-[0.68rem] font-mono tracking-widest uppercase font-extrabold px-2 py-0.5 rounded bg-[#173F35] text-[#C7F36B]">
                            INDUSTRIAL EQUIPMENT REGISTRY
                        </span>
                        <span className="text-[0.68rem] font-mono px-2 py-0.5 rounded bg-[#DCE7D8] text-[#173F35] font-bold">
                            {pumps.length} REGISTERED ASSETS
                        </span>
                    </div>
                    <h1 className="text-3xl font-extrabold text-[#173F35] tracking-tight">
                        Pump Assets & Live Specifications
                    </h1>
                    <p className="text-sm text-[#858A80] mt-0.5">
                        Assets auto-registered dynamically from Neon DB and live ESP32 devices.
                    </p>
                </div>

                <div className="flex items-center gap-2">
                    <div className="relative w-64">
                        <Search size={14} className="absolute left-3 top-2.5 text-[#858A80]" />
                        <input
                            type="text"
                            value={search}
                            onChange={(e) => setSearch(e.target.value)}
                            placeholder="Search assets..."
                            className="w-full pl-8 pr-3 py-1.5 rounded-md border border-[#D8D7CD] bg-white text-xs"
                        />
                    </div>
                    <button onClick={loadPumps} className="p-2 rounded border border-[#D8D7CD] bg-white">
                        <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
                    </button>
                </div>
            </div>

            {error && (
                <div className="p-3 bg-[#FDECEC] border border-[#F8B4B1] rounded-lg text-xs text-[#9E1F1A] flex justify-between">
                    <span>{error}</span>
                    <button onClick={loadPumps} className="underline font-bold">Retry</button>
                </div>
            )}

            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
                <div className="lg:col-span-5 bg-white border border-[#E6E5DC] rounded-lg p-4 shadow-sm divide-y divide-[#F6F5EF] max-h-[700px] overflow-y-auto">
                    {loading && filtered.length === 0 ? (
                        <TableSkeleton rows={4} />
                    ) : filtered.length === 0 ? (
                        <div className="p-10 text-center text-xs text-[#858A80] space-y-2">
                            <Cpu size={24} className="mx-auto text-[#858A80]" />
                            <div className="font-bold text-[#173F35]">0 Pump Assets Registered</div>
                            <div>Live assets appear here automatically on first ESP32 telemetry transmission.</div>
                        </div>
                    ) : (
                        filtered.map((p) => {
                            const isSelected = selectedPump?.id === p.id;
                            return (
                                <div
                                    key={p.id}
                                    onClick={() => setSelectedPump(p)}
                                    className={`p-3 rounded-md cursor-pointer transition-colors ${
                                        isSelected ? 'bg-[#173F35] text-white' : 'hover:bg-[#F6F5EF] text-[#252B28]'
                                    }`}
                                >
                                    <div className="flex items-center justify-between">
                                        <div className="font-extrabold text-xs">{p.id} — {p.name}</div>
                                        <span className={`text-[0.65rem] font-mono font-bold px-1.5 py-0.2 rounded ${
                                            isSelected ? 'bg-[#C7F36B] text-[#173F35]' : 'bg-[#EFEFE7] text-[#555]'
                                        }`}>
                                            {p.status}
                                        </span>
                                    </div>
                                    <div className={`text-[0.7rem] mt-1 ${isSelected ? 'text-[#DCE7D8]' : 'text-[#858A80]'}`}>
                                        Model: {p.model} • SN: {p.serial}
                                    </div>
                                </div>
                            );
                        })
                    )}
                </div>

                {selectedPump ? (
                    <div className="lg:col-span-7 bg-white border border-[#E6E5DC] rounded-lg p-6 shadow-sm space-y-6">
                        <div className="flex items-start justify-between pb-4 border-b border-[#F0EFEA]">
                            <div>
                                <span className="text-[0.68rem] font-mono text-[#858A80] uppercase font-extrabold">ASSET SPECIFICATION SHEET</span>
                                <h2 className="text-2xl font-extrabold text-[#173F35]">{selectedPump.name}</h2>
                                <div className="text-xs text-[#858A80] mt-0.5 font-mono">Serial: {selectedPump.serial}</div>
                            </div>
                            <span className="text-xs font-bold font-mono px-2.5 py-1 rounded bg-[#DCE7D8] text-[#173F35]">
                                {selectedPump.status}
                            </span>
                        </div>

                        <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs font-mono">
                            <div className="p-3 rounded bg-[#F6F5EF] border border-[#E6E5DC]">
                                <div className="text-[0.68rem] text-[#858A80] font-sans">Model</div>
                                <div className="font-bold text-[#173F35] mt-1">{selectedPump.model}</div>
                            </div>
                            <div className="p-3 rounded bg-[#F6F5EF] border border-[#E6E5DC]">
                                <div className="text-[0.68rem] text-[#858A80] font-sans">Live Power</div>
                                <div className="font-bold text-[#173F35] mt-1">{selectedPump.metrics?.powerKw ?? 0} kW</div>
                            </div>
                            <div className="p-3 rounded bg-[#F6F5EF] border border-[#E6E5DC]">
                                <div className="text-[0.68rem] text-[#858A80] font-sans">Live Flow</div>
                                <div className="font-bold text-[#173F35] mt-1">{selectedPump.metrics?.flowRate ?? 0} L/min</div>
                            </div>
                            <div className="p-3 rounded bg-[#F6F5EF] border border-[#E6E5DC]">
                                <div className="text-[0.68rem] text-[#858A80] font-sans">Health Score</div>
                                <div className="font-bold text-[#173F35] mt-1">{selectedPump.healthScore ?? 100}%</div>
                            </div>
                            <div className="p-3 rounded bg-[#F6F5EF] border border-[#E6E5DC]">
                                <div className="text-[0.68rem] text-[#858A80] font-sans">RUL Estimate</div>
                                <div className="font-bold text-[#173F35] mt-1">{selectedPump.rulHours ?? '--'}h</div>
                            </div>
                            <div className="p-3 rounded bg-[#F6F5EF] border border-[#E6E5DC]">
                                <div className="text-[0.68rem] text-[#858A80] font-sans">Commissioned</div>
                                <div className="font-bold text-[#173F35] mt-1">{selectedPump.installationDate || '--'}</div>
                            </div>
                        </div>

                        <div className="pt-3 border-t border-[#F0EFEA] flex justify-end">
                            <button onClick={() => window.print()} className="agri-btn agri-btn-outline text-xs">
                                <FileText size={14} /> <span>Print Datasheet</span>
                            </button>
                        </div>
                    </div>
                ) : (
                    <div className="lg:col-span-7 bg-white border border-[#E6E5DC] rounded-lg p-12 text-center text-xs text-[#858A80]">
                        Select a registered pump on the left to inspect its live parameters.
                    </div>
                )}
            </div>
        </div>
    );
};

export default PumpAssetsPage;
