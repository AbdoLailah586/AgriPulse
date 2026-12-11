import React, { useState, useEffect, useCallback } from 'react';
import {
    Wrench, Plus, Clock, User, ShieldAlert, X,
    RefreshCw, Sparkles
} from 'lucide-react';
import { workOrderService, pumpService, authService } from '../services/api';

const MaintenancePage = () => {
    const [workOrders, setWorkOrders] = useState([]);
    const [pumps, setPumps] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState(null);
    const [filterStatus, setFilterStatus] = useState('ALL');
    const [showCreateModal, setShowCreateModal] = useState(false);
    const [isSubmitting, setIsSubmitting] = useState(false);
    const [isGeneratingAI, setIsGeneratingAI] = useState(false);

    const activeUser = authService.getCurrentUser();
    const [targetPumpId, setTargetPumpId] = useState('P-04');
    const [title, setTitle] = useState('');
    const [priority, setPriority] = useState('P1_CRITICAL');
    const [technician, setTechnician] = useState(activeUser?.displayName || 'Field Engineer');
    const [downtime, setDowntime] = useState('2.5');
    const [safetyNotes, setSafetyNotes] = useState('Lockout/Tagout (LOTO) & Zero-Energy Verification required.');
    const [formError, setFormError] = useState('');

    const fetchOrders = useCallback(async () => {
        setLoading(true);
        setError(null);
        try {
            const [res, pRes] = await Promise.all([
                workOrderService.getWorkOrders(),
                pumpService.getPumps(),
            ]);
            setWorkOrders(Array.isArray(res?.data) ? res.data : []);
            const pList = Array.isArray(pRes?.data) ? pRes.data : [];
            setPumps(pList);
            if (pList.length > 0) setTargetPumpId(pList[0].id);
        } catch (err) {
            setError(err?.userMessage || 'Could not load work orders');
        } finally {
            setLoading(false);
        }
    }, []);

    useEffect(() => {
        fetchOrders();
    }, [fetchOrders]);

    const filteredOrders = workOrders.filter((wo) =>
        filterStatus === 'ALL' ? true : wo.status === filterStatus
    );

    const handleCreateWorkOrder = async (e) => {
        e.preventDefault();
        setFormError('');
        if (!title.trim()) {
            setFormError('Please enter a work order title.');
            return;
        }
        const downtimeNum = parseFloat(downtime);
        if (isNaN(downtimeNum) || downtimeNum <= 0) {
            setFormError('Please enter a valid positive downtime.');
            return;
        }

        setIsSubmitting(true);
        try {
            const res = await workOrderService.createWorkOrder({
                pumpId: targetPumpId,
                title: title.trim(),
                priority,
                status: 'SCHEDULED',
                assignedTechnician: technician.trim() || 'Field Engineer',
                estimatedDowntimeHours: downtimeNum,
                targetCompletion: 'Within 48h',
                spareParts: [],
                safetyRequirements: safetyNotes.trim(),
            });
            if (res?.data) {
                setWorkOrders((prev) => [res.data, ...prev]);
            }
            setShowCreateModal(false);
            setTitle('');
        } catch (err) {
            setFormError(err?.userMessage || 'Failed to create work order.');
        } finally {
            setIsSubmitting(false);
        }
    };

    const handleGenerateAIWorkOrder = async () => {
        setIsGeneratingAI(true);
        setError(null);
        try {
            await workOrderService.generateAIWorkOrder({ pumpId: targetPumpId });
            await fetchOrders();
        } catch (err) {
            setError(err?.userMessage || 'Could not generate AI work order');
        } finally {
            setIsGeneratingAI(false);
        }
    };

    const handleMarkVerified = async (woId) => {
        setWorkOrders((prev) => prev.map((item) => (item.id === woId ? { ...item, status: 'VERIFIED' } : item)));
        try {
            await workOrderService.updateWorkOrder(woId, { status: 'VERIFIED' });
        } catch (err) {}
    };

    return (
        <div className="max-w-7xl mx-auto space-y-6">
            <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 border-b border-[#E6E5DC] pb-4">
                <div>
                    <div className="flex items-center gap-2 mb-1">
                        <span className="text-[0.68rem] font-mono tracking-widest uppercase font-extrabold px-2 py-0.5 rounded bg-[#173F35] text-[#C7F36B]">
                            FIELD MAINTENANCE WORKSPACE
                        </span>
                        <span className="text-[0.68rem] font-mono px-2 py-0.5 rounded bg-[#DCE7D8] text-[#173F35] font-bold">
                            {workOrders.length} LIVE ORDERS
                        </span>
                    </div>
                    <h1 className="text-3xl font-extrabold text-[#173F35] tracking-tight">Maintenance & Work Orders</h1>
                    <p className="text-sm text-[#858A80] mt-0.5">
                        Create real CMMS work orders or draft automated LOTO repair plans from live ML anomalies.
                    </p>
                </div>

                <div className="flex items-center gap-2">
                    <button
                        onClick={handleGenerateAIWorkOrder}
                        disabled={isGeneratingAI}
                        className="agri-btn agri-btn-primary text-xs disabled:opacity-50"
                    >
                        <Sparkles size={14} className={isGeneratingAI ? 'animate-spin' : ''} />
                        <span>{isGeneratingAI ? 'Drafting AI Order...' : 'AI Draft Work Order'}</span>
                    </button>
                    <button onClick={() => setShowCreateModal(true)} className="agri-btn agri-btn-lime text-xs">
                        <Plus size={15} />
                        <span>Create Work Order</span>
                    </button>
                </div>
            </div>

            {error && (
                <div className="p-3 bg-[#FDECEC] border border-[#F8B4B1] rounded-lg text-xs text-[#9E1F1A] flex justify-between">
                    <span>{error}</span>
                    <button onClick={fetchOrders} className="underline font-bold">Retry</button>
                </div>
            )}

            <div className="flex items-center gap-2 text-xs font-semibold flex-wrap">
                <span className="text-[#858A80]">Filter Status:</span>
                {['ALL', 'SCHEDULED', 'IN_PROGRESS', 'BACKLOG', 'VERIFIED'].map((st) => (
                    <button
                        key={st}
                        onClick={() => setFilterStatus(st)}
                        className={`px-3 py-1 rounded transition-colors ${
                            filterStatus === st ? 'bg-[#173F35] text-white' : 'bg-white border border-[#D8D7CD] text-[#555]'
                        }`}
                    >
                        {st.replace('_', ' ')}
                    </button>
                ))}
            </div>

            {loading ? (
                <div className="py-12 text-center text-xs text-[#858A80]">Loading work orders from Neon DB...</div>
            ) : filteredOrders.length === 0 ? (
                <div className="bg-white border border-[#E6E5DC] rounded-xl p-10 text-center space-y-3">
                    <Wrench size={32} className="mx-auto text-[#858A80]" />
                    <h3 className="font-bold text-sm text-[#252B28]">0 Work Orders in Neon DB</h3>
                    <p className="text-xs text-[#858A80] max-w-sm mx-auto">
                        Create a new work order or wait for ML / CV correlation triggers to generate field tasks automatically.
                    </p>
                </div>
            ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
                    {filteredOrders.map((wo) => {
                        const isCritical = wo.priority === 'P1_CRITICAL';
                        return (
                            <div
                                key={wo.id}
                                className={`p-5 rounded-lg border bg-white shadow-sm flex flex-col justify-between space-y-4 ${
                                    isCritical ? 'border-[#F8B4B1]' : 'border-[#E6E5DC]'
                                }`}
                            >
                                <div>
                                    <div className="flex items-center justify-between">
                                        <span className="font-mono text-xs font-extrabold text-[#173F35] bg-[#DCE7D8] px-2 py-0.5 rounded">
                                            {wo.id} • {wo.pumpId}
                                        </span>
                                        <span className={`text-[0.65rem] font-bold font-mono px-2 py-0.5 rounded ${
                                            isCritical ? 'bg-[#FDECEC] text-[#D94C45]' : 'bg-[#EFEFE7] text-[#555]'
                                        }`}>
                                            {wo.priority}
                                        </span>
                                    </div>
                                    <h3 className="font-bold text-sm text-[#252B28] mt-3 leading-snug">{wo.title}</h3>
                                    <div className="mt-3 space-y-1.5 text-xs text-[#555A52]">
                                        <div className="flex items-center gap-1.5">
                                            <User size={13} className="text-[#858A80]" />
                                            <span><strong>Tech:</strong> {wo.assignedTechnician}</span>
                                        </div>
                                        <div className="flex items-center gap-1.5">
                                            <Clock size={13} className="text-[#858A80]" />
                                            <span><strong>Downtime:</strong> {wo.estimatedDowntimeHours} Hours</span>
                                        </div>
                                        <div className="flex items-center gap-1.5">
                                            <ShieldAlert size={13} className="text-[#D94C45]" />
                                            <span className="text-[0.7rem] font-mono text-[#7A1C18]">{wo.safetyRequirements}</span>
                                        </div>
                                    </div>
                                </div>

                                <div className="pt-3 border-t border-[#F0EFEA] flex items-center justify-between text-xs">
                                    <span className={`font-mono text-[0.68rem] font-bold ${
                                        wo.status === 'VERIFIED' ? 'text-[#2E7D32]' : 'text-[#858A80]'
                                    }`}>
                                        Status: {wo.status}
                                    </span>
                                    {wo.status !== 'VERIFIED' && (
                                        <button
                                            onClick={() => handleMarkVerified(wo.id)}
                                            className="text-[0.7rem] font-bold text-[#173F35] hover:underline"
                                        >
                                            Mark Verified
                                        </button>
                                    )}
                                </div>
                            </div>
                        );
                    })}
                </div>
            )}

            {showCreateModal && (
                <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
                    <div className="bg-white rounded-lg max-w-lg w-full p-6 border border-[#D8D7CD] shadow-2xl space-y-4">
                        <div className="flex items-center justify-between pb-3 border-b border-[#F0EFEA]">
                            <h3 className="font-extrabold text-base text-[#173F35]">Create Work Order</h3>
                            <button onClick={() => setShowCreateModal(false)}><X size={18} /></button>
                        </div>

                        {formError && (
                            <div className="p-2.5 bg-[#FDECEC] border border-[#F8B4B1] rounded-lg text-xs text-[#9E1F1A]">{formError}</div>
                        )}

                        <form onSubmit={handleCreateWorkOrder} className="space-y-3.5 text-xs">
                            <div>
                                <label className="block font-bold mb-1">Target Pump ID</label>
                                {pumps.length > 0 ? (
                                    <select value={targetPumpId} onChange={(e) => setTargetPumpId(e.target.value)} className="w-full p-2 rounded border border-[#D8D7CD] bg-white font-mono">
                                        {pumps.map((p) => (
                                            <option key={p.id} value={p.id}>{p.id} — {p.name}</option>
                                        ))}
                                    </select>
                                ) : (
                                    <input
                                        type="text"
                                        value={targetPumpId}
                                        onChange={(e) => setTargetPumpId(e.target.value)}
                                        className="w-full p-2 rounded border border-[#D8D7CD] font-mono"
                                    />
                                )}
                            </div>
                            <div>
                                <label className="block font-bold mb-1">Work Order Title</label>
                                <input
                                    type="text"
                                    value={title}
                                    onChange={(e) => setTitle(e.target.value)}
                                    required
                                    className="w-full p-2 rounded border border-[#D8D7CD]"
                                    placeholder="e.g., Inspect coupling alignment"
                                />
                            </div>
                            <div className="grid grid-cols-2 gap-3">
                                <div>
                                    <label className="block font-bold mb-1">Priority</label>
                                    <select value={priority} onChange={(e) => setPriority(e.target.value)} className="w-full p-2 rounded border border-[#D8D7CD] bg-white">
                                        <option value="P1_CRITICAL">P1 Critical</option>
                                        <option value="P2_HIGH">P2 High</option>
                                        <option value="P3_ROUTINE">P3 Routine</option>
                                    </select>
                                </div>
                                <div>
                                    <label className="block font-bold mb-1">Est. Downtime (h)</label>
                                    <input type="number" step="0.5" value={downtime} onChange={(e) => setDowntime(e.target.value)} className="w-full p-2 rounded border border-[#D8D7CD]" />
                                </div>
                            </div>
                            <div>
                                <label className="block font-bold mb-1">Assigned Technician</label>
                                <input type="text" value={technician} onChange={(e) => setTechnician(e.target.value)} className="w-full p-2 rounded border border-[#D8D7CD]" />
                            </div>
                            <div>
                                <label className="block font-bold mb-1">Safety / LOTO Notes</label>
                                <input type="text" value={safetyNotes} onChange={(e) => setSafetyNotes(e.target.value)} className="w-full p-2 rounded border border-[#D8D7CD]" />
                            </div>
                            <div className="flex justify-end gap-2 pt-2">
                                <button type="button" onClick={() => setShowCreateModal(false)} className="px-4 py-2 rounded bg-[#EFEFE7] font-bold">Cancel</button>
                                <button type="submit" disabled={isSubmitting} className="px-4 py-2 rounded bg-[#173F35] text-white font-bold">
                                    {isSubmitting ? 'Saving...' : 'Create Order'}
                                </button>
                            </div>
                        </form>
                    </div>
                </div>
            )}
        </div>
    );
};

export default MaintenancePage;
