import React, { useState, useEffect, useCallback } from 'react';
import {
    Shield, Users, Cookie, DollarSign, Sliders, Cpu,
    RefreshCw, Plus, Trash2, Eye, Check, X, Download, AlertTriangle
} from 'lucide-react';
import {
    ResponsiveContainer, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip
} from 'recharts';
import { adminService } from '../services/api';
import { useSiteConfig } from '../context/SiteConfigContext';

const ROLES = [
    'SUPER_ADMIN',
    'OPERATIONS_ADMIN',
    'RELIABILITY_ENGINEER',
    'FIELD_TECHNICIAN',
    'MAINTENANCE_PLANNER',
    'VIEWER',
];
const PLANS = ['FREE', 'STARTER', 'PRO', 'ENTERPRISE'];

function formatDuration(sec) {
    const s = Math.max(0, Number(sec) || 0);
    if (s < 60) return `${s}s`;
    const m = Math.floor(s / 60);
    const rem = s % 60;
    return `${m}m ${rem}s`;
}

export default function AdminDashboardPage() {
    const { refreshConfig } = useSiteConfig();
    const [activeTab, setActiveTab] = useState('overview');
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState('');
    const [toast, setToast] = useState('');

    // Data state
    const [analytics, setAnalytics] = useState(null);
    const [esp32Devices, setEsp32Devices] = useState([]);
    const [users, setUsers] = useState([]);
    const [transactions, setTransactions] = useState([]);
    const [auditLogs, setAuditLogs] = useState([]);
    const [customForm, setCustomForm] = useState(null);
    const [navItems, setNavItems] = useState([]);

    // Modals / Drawers
    const [selectedSession, setSelectedSession] = useState(null);
    const [visitorSearch, setVisitorSearch] = useState('');
    const [sourceFilter, setSourceFilter] = useState('ALL');

    const [showCreateUser, setShowCreateUser] = useState(false);
    const [newUserForm, setNewUserForm] = useState({
        fullName: '',
        email: '',
        password: '',
        role: 'RELIABILITY_ENGINEER',
        planTier: 'FREE',
        billingStatus: 'ACTIVE',
        monthlyPriceUsd: 0,
        notes: '',
    });

    const [editingUser, setEditingUser] = useState(null);
    const [paymentForm, setPaymentForm] = useState({
        userId: '',
        planTier: 'PRO',
        amountUsd: '49',
        paymentMethod: 'CARD',
        status: 'PAID',
        notes: '',
    });

    const notify = (msg) => {
        setToast(msg);
        setTimeout(() => setToast(''), 3500);
    };

    const loadAll = useCallback(async () => {
        setLoading(true);
        setError('');
        try {
            const [ovRes, usersRes, billRes, logsRes] = await Promise.all([
                adminService.getOverview(),
                adminService.listUsers(),
                adminService.getBilling(),
                adminService.getAuditLogs(),
            ]);
            setAnalytics(ovRes?.data?.analytics || null);
            setEsp32Devices(ovRes?.data?.esp32Devices || []);
            setCustomForm(ovRes?.data?.customizations || null);
            setNavItems(ovRes?.data?.navItems || []);
            const uList = usersRes?.data || [];
            setUsers(uList);
            if (uList.length > 0 && !paymentForm.userId) {
                setPaymentForm((prev) => ({ ...prev, userId: uList[0].id }));
            }
            setTransactions(billRes?.data?.transactions || []);
            setAuditLogs(logsRes?.data || []);
        } catch (err) {
            setError(err?.response?.data?.detail || err?.message || 'Failed to load Admin Control Center.');
        } finally {
            setLoading(false);
        }
    }, [paymentForm.userId]);

    useEffect(() => {
        loadAll();
    }, [loadAll]);

    const openVisitorTimeline = async (sessId) => {
        try {
            const res = await adminService.getVisitorTimeline(sessId);
            setSelectedSession(res?.data || null);
        } catch (err) {
            setError('Could not load visitor journey.');
        }
    };

    const handleCreateUser = async (e) => {
        e.preventDefault();
        try {
            await adminService.createUser({
                ...newUserForm,
                monthlyPriceUsd: Number(newUserForm.monthlyPriceUsd) || 0,
            });
            setShowCreateUser(false);
            setNewUserForm({
                fullName: '',
                email: '',
                password: '',
                role: 'RELIABILITY_ENGINEER',
                planTier: 'FREE',
                billingStatus: 'ACTIVE',
                monthlyPriceUsd: 0,
                notes: '',
            });
            notify('New account created cleanly in Neon PostgreSQL.');
            loadAll();
        } catch (err) {
            setError(err?.response?.data?.detail || 'Failed to create user.');
        }
    };

    const handleSaveUserEdit = async (e) => {
        e.preventDefault();
        if (!editingUser) return;
        try {
            const payload = {
                fullName: editingUser.displayName,
                role: editingUser.role,
                isActive: editingUser.isActive,
                planTier: editingUser.planTier,
                billingStatus: editingUser.billingStatus,
                monthlyPriceUsd: Number(editingUser.monthlyPriceUsd) || 0,
                permissions: editingUser.permissions,
                settings: editingUser.settings,
                notes: editingUser.notes,
            };
            if (editingUser.newPassword && editingUser.newPassword.length >= 6) {
                payload.newPassword = editingUser.newPassword;
            }
            await adminService.updateUser(editingUser.id, payload);
            setEditingUser(null);
            notify('User permissions, role & settings updated.');
            loadAll();
        } catch (err) {
            setError(err?.response?.data?.detail || 'Failed updating user.');
        }
    };

    const handleDeleteUser = async (userId, email) => {
        if (!window.confirm(`Permanently delete user ${email}?`)) return;
        try {
            await adminService.deleteUser(userId);
            notify(`Deleted user ${email}.`);
            loadAll();
        } catch (err) {
            setError(err?.response?.data?.detail || 'Cannot delete user.');
        }
    };

    const handleRecordPayment = async (e) => {
        e.preventDefault();
        try {
            await adminService.recordPayment({
                ...paymentForm,
                amountUsd: Number(paymentForm.amountUsd) || 0,
            });
            notify('Payment recorded & subscription updated.');
            loadAll();
        } catch (err) {
            setError(err?.response?.data?.detail || 'Failed recording payment.');
        }
    };

    const handleSaveCustomizations = async (e) => {
        e.preventDefault();
        if (!customForm) return;
        try {
            await adminService.updateCustomizations(customForm);
            await refreshConfig();
            notify('Site customizations published live across platform.');
        } catch (err) {
            setError(err?.response?.data?.detail || 'Failed saving site customizations.');
        }
    };

    const handleToggleNavVisibility = async (item) => {
        try {
            const res = await adminService.updateNavItem(item.id, { isVisible: !item.isVisible });
            if (Array.isArray(res?.data)) setNavItems(res.data);
            await refreshConfig();
            notify(`Updated navigation visibility for "${item.titleEn}".`);
        } catch (err) {
            setError('Failed updating navigation item.');
        }
    };

    const handlePurge = async (scope) => {
        if (!window.confirm(`Purge "${scope}" records permanently from Neon PostgreSQL?`)) return;
        try {
            await adminService.purgeData(scope);
            notify(`Database purge completed for scope: ${scope}`);
            loadAll();
        } catch (err) {
            setError(err?.response?.data?.detail || 'Purge failed.');
        }
    };

    const exportVisitorsCsv = () => {
        const rows = analytics?.recentSessions || [];
        if (!rows.length) return;
        const header = 'cookie_id,source,entry_path,page_count,dwell_seconds,device,browser,os,ip,user_email,started_at';
        const lines = rows.map((s) =>
            [s.cookieId, s.referrerSource, s.entryPath, s.pageCount, s.totalDurationSec, s.deviceType, s.browser, s.os, s.ipAddress, s.userEmail || 'anonymous', s.startedAt].join(',')
        );
        const blob = new Blob([[header, ...lines].join('\n')], { type: 'text/csv' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `agripulse-visitors-${new Date().toISOString().slice(0, 10)}.csv`;
        a.click();
        URL.revokeObjectURL(url);
    };

    const kpis = analytics?.kpis || {};
    const trafficSources = analytics?.trafficSources || [];
    const topPages = analytics?.topPages || [];
    const recentSessions = (analytics?.recentSessions || []).filter((s) => {
        const q = visitorSearch.toLowerCase();
        const matchQ =
            !q ||
            (s.cookieId || '').toLowerCase().includes(q) ||
            (s.referrerSource || '').toLowerCase().includes(q) ||
            (s.userEmail || '').toLowerCase().includes(q) ||
            (s.ipAddress || '').toLowerCase().includes(q) ||
            (s.entryPath || '').toLowerCase().includes(q);
        const matchSrc = sourceFilter === 'ALL' || s.referrerSource === sourceFilter;
        return matchQ && matchSrc;
    });

    const tabs = [
        { id: 'overview', label: 'Analytics & Sources', icon: Shield },
        { id: 'visitors', label: `Cookies & Visitors (${recentSessions.length})`, icon: Cookie },
        { id: 'users', label: `Accounts & Permissions (${users.length})`, icon: Users },
        { id: 'billing', label: `Paying Accounts & MRR ($${kpis.mrrUsd || 0})`, icon: DollarSign },
        { id: 'customize', label: 'Site Customizations & Nav', icon: Sliders },
        { id: 'hardware', label: `ESP32 Rigs, Purge & Audit (${esp32Devices.length})`, icon: Cpu },
    ];

    return (
        <div className="max-w-7xl mx-auto space-y-6">
            {/* Admin Header */}
            <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 border-b border-[#E6E5DC] pb-4">
                <div>
                    <div className="flex items-center gap-2 mb-1">
                        <span className="text-[0.68rem] font-mono tracking-widest uppercase font-extrabold px-2 py-0.5 rounded bg-[#102D27] text-[#C7F36B]">
                            ADMIN-ONLY CONTROL CENTER
                        </span>
                        <span className="text-[0.68rem] font-mono px-2 py-0.5 rounded bg-[#DCE7D8] text-[#173F35] font-bold">
                            RBAC ENFORCED
                        </span>
                    </div>
                    <h1 className="text-3xl font-extrabold text-[#173F35] tracking-tight">Platform Administration</h1>
                    <p className="text-sm text-[#858A80] mt-0.5">
                        Manage users, subscriptions, first-party visitor cookies, traffic sources, page dwell metrics & site customizations.
                    </p>
                </div>

                <button onClick={loadAll} className="agri-btn agri-btn-outline text-xs bg-white">
                    <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
                    <span>Sync Live Data</span>
                </button>
            </div>

            {toast && (
                <div className="p-3 bg-[#DCE7D8] border border-[#B5CDB0] rounded-lg text-xs text-[#173F35] font-bold flex items-center gap-2">
                    <Check size={15} /> <span>{toast}</span>
                </div>
            )}
            {error && (
                <div className="p-3 bg-[#FDECEC] border border-[#F8B4B1] rounded-lg text-xs text-[#9E1F1A] flex justify-between items-center">
                    <div className="flex items-center gap-2"><AlertTriangle size={15} /><span>{error}</span></div>
                    <button onClick={() => setError('')} className="underline font-bold">Dismiss</button>
                </div>
            )}

            {/* Tab Navigation */}
            <div className="flex flex-wrap gap-2">
                {tabs.map((tb) => {
                    const Icon = tb.icon;
                    return (
                        <button
                            key={tb.id}
                            onClick={() => setActiveTab(tb.id)}
                            className={`px-3.5 py-2 rounded-xl text-xs font-bold flex items-center gap-2 transition-all ${
                                activeTab === tb.id
                                    ? 'bg-[#173F35] text-[#C7F36B] shadow-sm'
                                    : 'bg-white border border-[#D8D7CD] text-[#252B28] hover:bg-[#FAF9F5]'
                            }`}
                        >
                            <Icon size={14} />
                            <span>{tb.label}</span>
                        </button>
                    );
                })}
            </div>

            {/* ================= TAB 1: OVERVIEW & ACQUISITION ANALYTICS ================= */}
            {activeTab === 'overview' && (
                <div className="space-y-6">
                    <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-3">
                        {[
                            { label: 'Unique Cookies', val: kpis.uniqueCookies || 0 },
                            { label: 'Total Sessions', val: kpis.totalSessions || 0 },
                            { label: 'Active Now (5m)', val: kpis.activeNow || 0 },
                            { label: 'Guest / Anon', val: kpis.anonymousSessions || 0 },
                            { label: 'Avg Dwell Time', val: formatDuration(kpis.avgSessionDurationSec) },
                            { label: 'Paying Accounts', val: kpis.payingAccounts || 0 },
                            { label: 'Monthly MRR', val: `$${Number(kpis.mrrUsd || 0).toFixed(0)}` },
                        ].map((k, i) => (
                            <div key={i} className="p-3.5 bg-white border border-[#E6E5DC] rounded-xl shadow-xs">
                                <div className="text-[0.65rem] uppercase font-bold text-[#858A80]">{k.label}</div>
                                <div className="text-xl font-extrabold text-[#173F35] font-mono mt-1">{k.val}</div>
                            </div>
                        ))}
                    </div>

                    <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
                        <div className="lg:col-span-6 bg-white border border-[#E6E5DC] rounded-xl p-5 shadow-sm space-y-3">
                            <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#173F35]">
                                Visitor Acquisition Sources (Google, Facebook, Direct, UTMs)
                            </h3>
                            <div className="h-64">
                                {trafficSources.length === 0 ? (
                                    <div className="h-full flex items-center justify-center text-xs text-[#858A80]">No visitor sessions recorded yet.</div>
                                ) : (
                                    <ResponsiveContainer width="100%" height="100%">
                                        <BarChart data={trafficSources}>
                                            <CartesianGrid strokeDasharray="3 3" stroke="#E6E5DC" />
                                            <XAxis dataKey="source" fontSize={11} />
                                            <YAxis fontSize={11} />
                                            <Tooltip />
                                            <Bar dataKey="sessions" name="Sessions" fill="#173F35" radius={[4, 4, 0, 0]} />
                                            <Bar dataKey="uniqueVisitors" name="Unique Cookies" fill="#2AAB91" radius={[4, 4, 0, 0]} />
                                        </BarChart>
                                    </ResponsiveContainer>
                                )}
                            </div>
                        </div>

                        <div className="lg:col-span-6 bg-white border border-[#E6E5DC] rounded-xl p-5 shadow-sm space-y-3">
                            <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#173F35]">
                                Most Visited Pages & Average Time Spent
                            </h3>
                            <div className="overflow-x-auto max-h-64">
                                <table className="w-full text-xs text-left">
                                    <thead>
                                        <tr className="border-b border-[#E6E5DC] text-[#858A80] uppercase text-[0.65rem]">
                                            <th className="py-2">Page Path</th>
                                            <th className="py-2">Views</th>
                                            <th className="py-2">Unique Cookies</th>
                                            <th className="py-2">Avg Dwell Time</th>
                                        </tr>
                                    </thead>
                                    <tbody className="divide-y divide-[#F0EFEA]">
                                        {topPages.length === 0 ? (
                                            <tr><td colSpan={4} className="py-8 text-center text-[#858A80]">0 page events recorded yet.</td></tr>
                                        ) : (
                                            topPages.map((pg, idx) => (
                                                <tr key={idx}>
                                                    <td className="py-2 font-mono font-bold text-[#173F35]">{pg.path}</td>
                                                    <td className="py-2 font-mono">{pg.views}</td>
                                                    <td className="py-2 font-mono">{pg.uniqueVisitors}</td>
                                                    <td className="py-2 font-mono text-[#2E7D32] font-bold">{formatDuration(pg.avgDwellSec)}</td>
                                                </tr>
                                            ))
                                        )}
                                    </tbody>
                                </table>
                            </div>
                        </div>
                    </div>
                </div>
            )}

            {/* ================= TAB 2: COOKIES & VISITOR JOURNEYS ================= */}
            {activeTab === 'visitors' && (
                <div className="space-y-4">
                    <div className="flex flex-wrap items-center justify-between gap-3 bg-white p-3.5 rounded-xl border border-[#E6E5DC]">
                        <input
                            type="text"
                            value={visitorSearch}
                            onChange={(e) => setVisitorSearch(e.target.value)}
                            placeholder="Search by cookie ID, source, IP, user email, entry page..."
                            className="flex-1 min-w-[220px] px-3 py-1.5 rounded-lg border border-[#D8D7CD] text-xs"
                        />
                        <select
                            value={sourceFilter}
                            onChange={(e) => setSourceFilter(e.target.value)}
                            className="px-3 py-1.5 rounded-lg border border-[#D8D7CD] text-xs bg-white font-semibold"
                        >
                            <option value="ALL">All Referrer Sources</option>
                            {Array.from(new Set((analytics?.recentSessions || []).map((s) => s.referrerSource))).map((src) => (
                                <option key={src} value={src}>{src}</option>
                            ))}
                        </select>
                        <button onClick={exportVisitorsCsv} className="agri-btn agri-btn-outline text-xs">
                            <Download size={13} /> Export CSV
                        </button>
                    </div>

                    <div className="bg-white border border-[#E6E5DC] rounded-xl overflow-hidden shadow-sm">
                        <div className="overflow-x-auto">
                            <table className="w-full text-xs text-left">
                                <thead>
                                    <tr className="bg-[#FAF9F5] border-b border-[#E6E5DC] text-[#858A80] uppercase text-[0.65rem]">
                                        <th className="py-3 px-3">Visitor Cookie / Identity</th>
                                        <th className="py-3 px-3">Acquisition Source</th>
                                        <th className="py-3 px-3">Entry & Pages</th>
                                        <th className="py-3 px-3">Total Stay</th>
                                        <th className="py-3 px-3">Device / IP</th>
                                        <th className="py-3 px-3">Consent</th>
                                        <th className="py-3 px-3">Started</th>
                                        <th className="py-3 px-3 text-right">Journey</th>
                                    </tr>
                                </thead>
                                <tbody className="divide-y divide-[#F0EFEA]">
                                    {recentSessions.length === 0 ? (
                                        <tr><td colSpan={8} className="py-10 text-center text-[#858A80]">0 visitor sessions matching filter.</td></tr>
                                    ) : (
                                        recentSessions.map((s) => (
                                            <tr key={s.id} className="hover:bg-[#FAF9F5]">
                                                <td className="py-2.5 px-3">
                                                    <div className="font-mono font-bold text-[#173F35] text-[0.7rem]">{s.cookieId}</div>
                                                    <div className="text-[0.68rem] text-[#858A80]">
                                                        {s.userEmail ? `${s.userName} (${s.userEmail})` : 'Anonymous Guest (No Account)'}
                                                    </div>
                                                </td>
                                                <td className="py-2.5 px-3">
                                                    <span className="px-2 py-0.5 rounded bg-[#DCE7D8] text-[#173F35] font-bold text-[0.68rem]">
                                                        {s.referrerSource}
                                                    </span>
                                                    {s.utmSource && (
                                                        <div className="text-[0.65rem] font-mono text-[#858A80] mt-0.5">utm: {s.utmSource}</div>
                                                    )}
                                                </td>
                                                <td className="py-2.5 px-3 font-mono text-[0.7rem]">
                                                    <div>{s.entryPath}</div>
                                                    <div className="text-[#858A80]">{s.pageCount} page view(s)</div>
                                                </td>
                                                <td className="py-2.5 px-3 font-mono font-bold text-[#173F35]">
                                                    {formatDuration(s.totalDurationSec)}
                                                </td>
                                                <td className="py-2.5 px-3 text-[0.68rem]">
                                                    <div>{s.deviceType} • {s.browser} ({s.os})</div>
                                                    <div className="font-mono text-[#858A80]">{s.ipAddress || '--'}</div>
                                                </td>
                                                <td className="py-2.5 px-3 font-mono text-[0.68rem] uppercase">{s.cookieConsent}</td>
                                                <td className="py-2.5 px-3 font-mono text-[0.68rem] text-[#858A80]">
                                                    {s.startedAt ? new Date(s.startedAt).toLocaleString() : '--'}
                                                </td>
                                                <td className="py-2.5 px-3 text-right">
                                                    <button
                                                        onClick={() => openVisitorTimeline(s.id)}
                                                        className="px-2.5 py-1 rounded bg-[#173F35] text-[#C7F36B] font-bold text-[0.68rem] inline-flex items-center gap-1"
                                                    >
                                                        <Eye size={12} /> Inspect
                                                    </button>
                                                </td>
                                            </tr>
                                        ))
                                    )}
                                </tbody>
                            </table>
                        </div>
                    </div>
                </div>
            )}

            {/* ================= TAB 3: ACCOUNTS & PERMISSIONS ================= */}
            {activeTab === 'users' && (
                <div className="space-y-4">
                    <div className="flex justify-between items-center">
                        <div className="text-xs text-[#555A52]">
                            Create operator accounts, edit roles/permissions, reset passwords, or manage per-user settings.
                        </div>
                        <button onClick={() => setShowCreateUser(true)} className="agri-btn agri-btn-lime text-xs">
                            <Plus size={14} /> Create New Account
                        </button>
                    </div>

                    <div className="bg-white border border-[#E6E5DC] rounded-xl overflow-hidden shadow-sm">
                        <div className="overflow-x-auto">
                            <table className="w-full text-xs text-left">
                                <thead>
                                    <tr className="bg-[#FAF9F5] border-b border-[#E6E5DC] text-[#858A80] uppercase text-[0.65rem]">
                                        <th className="py-3 px-3">User / Email</th>
                                        <th className="py-3 px-3">Role</th>
                                        <th className="py-3 px-3">Plan & Billing</th>
                                        <th className="py-3 px-3">Status</th>
                                        <th className="py-3 px-3">Last Login</th>
                                        <th className="py-3 px-3 text-right">Actions</th>
                                    </tr>
                                </thead>
                                <tbody className="divide-y divide-[#F0EFEA]">
                                    {users.map((u) => (
                                        <tr key={u.id} className="hover:bg-[#FAF9F5]">
                                            <td className="py-3 px-3">
                                                <div className="font-bold text-[#173F35]">{u.displayName}</div>
                                                <div className="font-mono text-[0.68rem] text-[#858A80]">{u.email}</div>
                                            </td>
                                            <td className="py-3 px-3 font-mono font-bold">{u.role}</td>
                                            <td className="py-3 px-3 font-mono">
                                                <span className="px-2 py-0.5 rounded bg-[#DCE7D8] text-[#173F35] font-bold">{u.planTier}</span>{' '}
                                                <span className="text-[#858A80]">${u.monthlyPriceUsd}/mo ({u.billingStatus})</span>
                                            </td>
                                            <td className="py-3 px-3">
                                                <span className={`px-2 py-0.5 rounded font-mono font-bold text-[0.65rem] ${
                                                    u.isActive ? 'bg-[#DCE7D8] text-[#173F35]' : 'bg-[#FDECEC] text-[#D94C45]'
                                                }`}>
                                                    {u.isActive ? 'ACTIVE' : 'SUSPENDED'}
                                                </span>
                                            </td>
                                            <td className="py-3 px-3 font-mono text-[0.68rem] text-[#858A80]">
                                                {u.lastLoginAt ? new Date(u.lastLoginAt).toLocaleString() : 'Never'}
                                            </td>
                                            <td className="py-3 px-3 text-right space-x-1.5">
                                                <button
                                                    onClick={() => setEditingUser({ ...u, newPassword: '' })}
                                                    className="px-2.5 py-1 rounded bg-[#EFEFE7] hover:bg-[#173F35] hover:text-white font-bold text-[0.68rem]"
                                                >
                                                    Edit / Perms
                                                </button>
                                                {u.email !== 'admin@agripulse.ai' && (
                                                    <button
                                                        onClick={() => handleDeleteUser(u.id, u.email)}
                                                        className="p-1.5 rounded bg-[#FDECEC] text-[#D94C45] hover:bg-[#D94C45] hover:text-white"
                                                    >
                                                        <Trash2 size={13} />
                                                    </button>
                                                )}
                                            </td>
                                        </tr>
                                    ))}
                                </tbody>
                            </table>
                        </div>
                    </div>
                </div>
            )}

            {/* ================= TAB 4: PAYING ACCOUNTS & BILLING ================= */}
            {activeTab === 'billing' && (
                <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
                    <div className="lg:col-span-4 bg-white border border-[#E6E5DC] rounded-xl p-5 shadow-sm space-y-4">
                        <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#173F35] pb-2 border-b border-[#F0EFEA]">
                            Record Payment & Upgrade Subscription
                        </h3>
                        <form onSubmit={handleRecordPayment} className="space-y-3 text-xs">
                            <div>
                                <label className="block font-bold mb-1">Select Account</label>
                                <select
                                    value={paymentForm.userId}
                                    onChange={(e) => setPaymentForm({ ...paymentForm, userId: e.target.value })}
                                    className="w-full p-2 rounded border border-[#D8D7CD] bg-white"
                                >
                                    {users.map((u) => (
                                        <option key={u.id} value={u.id}>{u.displayName} ({u.email})</option>
                                    ))}
                                </select>
                            </div>
                            <div className="grid grid-cols-2 gap-2">
                                <div>
                                    <label className="block font-bold mb-1">Plan Tier</label>
                                    <select
                                        value={paymentForm.planTier}
                                        onChange={(e) => setPaymentForm({ ...paymentForm, planTier: e.target.value })}
                                        className="w-full p-2 rounded border border-[#D8D7CD] bg-white font-mono"
                                    >
                                        {PLANS.map((p) => <option key={p} value={p}>{p}</option>)}
                                    </select>
                                </div>
                                <div>
                                    <label className="block font-bold mb-1">Amount (USD)</label>
                                    <input
                                        type="number"
                                        step="0.01"
                                        value={paymentForm.amountUsd}
                                        onChange={(e) => setPaymentForm({ ...paymentForm, amountUsd: e.target.value })}
                                        className="w-full p-2 rounded border border-[#D8D7CD] font-mono"
                                    />
                                </div>
                            </div>
                            <div className="grid grid-cols-2 gap-2">
                                <div>
                                    <label className="block font-bold mb-1">Method</label>
                                    <select
                                        value={paymentForm.paymentMethod}
                                        onChange={(e) => setPaymentForm({ ...paymentForm, paymentMethod: e.target.value })}
                                        className="w-full p-2 rounded border border-[#D8D7CD] bg-white"
                                    >
                                        <option value="CARD">Card / Stripe</option>
                                        <option value="VODAFONE_CASH">Vodafone Cash</option>
                                        <option value="INSTAPAY">InstaPay</option>
                                        <option value="BANK">Bank Transfer</option>
                                    </select>
                                </div>
                                <div>
                                    <label className="block font-bold mb-1">Status</label>
                                    <select
                                        value={paymentForm.status}
                                        onChange={(e) => setPaymentForm({ ...paymentForm, status: e.target.value })}
                                        className="w-full p-2 rounded border border-[#D8D7CD] bg-white font-mono"
                                    >
                                        <option value="PAID">PAID</option>
                                        <option value="PENDING">PENDING</option>
                                        <option value="REFUNDED">REFUNDED</option>
                                    </select>
                                </div>
                            </div>
                            <div>
                                <label className="block font-bold mb-1">Notes</label>
                                <input
                                    type="text"
                                    value={paymentForm.notes}
                                    onChange={(e) => setPaymentForm({ ...paymentForm, notes: e.target.value })}
                                    placeholder="Invoice note..."
                                    className="w-full p-2 rounded border border-[#D8D7CD]"
                                />
                            </div>
                            <button type="submit" className="w-full py-2.5 rounded-lg bg-[#173F35] text-[#C7F36B] font-extrabold">
                                Record Payment in Neon DB
                            </button>
                        </form>
                    </div>

                    <div className="lg:col-span-8 bg-white border border-[#E6E5DC] rounded-xl p-5 shadow-sm space-y-4">
                        <div className="flex justify-between items-center pb-2 border-b border-[#F0EFEA]">
                            <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#173F35]">
                                Billing & Payment History ({transactions.length})
                            </h3>
                            <span className="font-mono text-xs font-bold text-[#173F35]">
                                Collected Total: ${Number(kpis.totalRevenueUsd || 0).toFixed(2)} USD
                            </span>
                        </div>
                        <div className="overflow-x-auto">
                            <table className="w-full text-xs text-left">
                                <thead>
                                    <tr className="border-b border-[#E6E5DC] text-[#858A80] uppercase text-[0.65rem]">
                                        <th className="py-2">Invoice</th>
                                        <th className="py-2">Customer</th>
                                        <th className="py-2">Plan</th>
                                        <th className="py-2">Amount</th>
                                        <th className="py-2">Method</th>
                                        <th className="py-2">Status</th>
                                        <th className="py-2">Date</th>
                                    </tr>
                                </thead>
                                <tbody className="divide-y divide-[#F0EFEA]">
                                    {transactions.length === 0 ? (
                                        <tr><td colSpan={7} className="py-8 text-center text-[#858A80]">0 billing transactions recorded yet.</td></tr>
                                    ) : (
                                        transactions.map((tx) => (
                                            <tr key={tx.id}>
                                                <td className="py-2 font-mono font-bold">{tx.referenceCode}</td>
                                                <td className="py-2">{tx.userName} ({tx.userEmail})</td>
                                                <td className="py-2 font-mono font-bold">{tx.planTier}</td>
                                                <td className="py-2 font-mono text-[#173F35] font-bold">${tx.amountUsd}</td>
                                                <td className="py-2">{tx.paymentMethod}</td>
                                                <td className="py-2 font-mono font-bold">{tx.status}</td>
                                                <td className="py-2 font-mono text-[0.68rem] text-[#858A80]">
                                                    {tx.createdAt ? new Date(tx.createdAt).toLocaleDateString() : '--'}
                                                </td>
                                            </tr>
                                        ))
                                    )}
                                </tbody>
                            </table>
                        </div>
                    </div>
                </div>
            )}

            {/* ================= TAB 5: SITE CUSTOMIZATIONS & NAV ================= */}
            {activeTab === 'customize' && customForm && (
                <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
                    <form onSubmit={handleSaveCustomizations} className="lg:col-span-7 bg-white border border-[#E6E5DC] rounded-xl p-5 shadow-sm space-y-4 text-xs">
                        <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#173F35] pb-2 border-b border-[#F0EFEA]">
                            Global Platform Customizations & Feature Toggles
                        </h3>

                        <div className="grid grid-cols-2 gap-3">
                            <div>
                                <label className="block font-bold mb-1">Site Name</label>
                                <input
                                    type="text"
                                    value={customForm.siteTitle || ''}
                                    onChange={(e) => setCustomForm({ ...customForm, siteTitle: e.target.value })}
                                    className="w-full p-2 rounded border border-[#D8D7CD]"
                                />
                            </div>
                            <div>
                                <label className="block font-bold mb-1">Tagline</label>
                                <input
                                    type="text"
                                    value={customForm.siteTagline || ''}
                                    onChange={(e) => setCustomForm({ ...customForm, siteTagline: e.target.value })}
                                    className="w-full p-2 rounded border border-[#D8D7CD]"
                                />
                            </div>
                        </div>

                        <div>
                            <label className="block font-bold mb-1">Global Top Announcement Banner Text</label>
                            <input
                                type="text"
                                value={customForm.bannerText || ''}
                                onChange={(e) => setCustomForm({ ...customForm, bannerText: e.target.value })}
                                className="w-full p-2 rounded border border-[#D8D7CD]"
                                placeholder="e.g., Live graduation demo running now on Sector Delta-7"
                            />
                        </div>

                        <div>
                            <label className="block font-bold mb-1">Cookie Consent Notice Message</label>
                            <textarea
                                rows={2}
                                value={customForm.cookieBannerText || ''}
                                onChange={(e) => setCustomForm({ ...customForm, cookieBannerText: e.target.value })}
                                className="w-full p-2 rounded border border-[#D8D7CD]"
                            />
                        </div>

                        <div className="grid grid-cols-2 gap-3 pt-2">
                            {[
                                { k: 'bannerEnabled', label: 'Show Global Announcement Banner' },
                                { k: 'allowPublicSignup', label: 'Allow Public Account Registration' },
                                { k: 'enableCookieTracker', label: 'Collect First-Party Cookies & Page Dwell' },
                                { k: 'cookieBannerEnabled', label: 'Show Cookie Consent Popup Notice' },
                                { k: 'maintenanceMode', label: 'Enable Site Maintenance Notice' },
                                { k: 'enableAICopilot', label: 'Enable AI Diagnostics (RAG)' },
                                { k: 'enableFieldVision', label: 'Enable Field Vision (CV)' },
                                { k: 'enableLiveControls', label: 'Enable VFD / Pump Remote Controls' },
                            ].map((opt) => (
                                <label key={opt.k} className="flex items-center gap-2 p-2.5 rounded bg-[#FAF9F5] border border-[#E6E5DC] cursor-pointer font-semibold">
                                    <input
                                        type="checkbox"
                                        checked={Boolean(customForm[opt.k])}
                                        onChange={(e) => setCustomForm({ ...customForm, [opt.k]: e.target.checked })}
                                        className="accent-[#173F35]"
                                    />
                                    <span>{opt.label}</span>
                                </label>
                            ))}
                            <label className="flex items-center gap-2 p-2.5 rounded bg-[#FAF9F5] border border-[#E6E5DC] cursor-pointer font-semibold">
                                <input
                                    type="checkbox"
                                    checked={Boolean(customForm.customConfig?.requireLogin)}
                                    onChange={(e) =>
                                        setCustomForm({
                                            ...customForm,
                                            customConfig: { ...(customForm.customConfig || {}), requireLogin: e.target.checked },
                                        })
                                    }
                                    className="accent-[#173F35]"
                                />
                                <span>Force Login Before Viewing Dashboards</span>
                            </label>
                        </div>

                        <button type="submit" className="w-full py-2.5 rounded-lg bg-[#173F35] text-[#C7F36B] font-extrabold">
                            Save & Apply Site Customizations
                        </button>
                    </form>

                    <div className="lg:col-span-5 bg-white border border-[#E6E5DC] rounded-xl p-5 shadow-sm space-y-3">
                        <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#173F35] pb-2 border-b border-[#F0EFEA]">
                            Sidebar Navigation Visibility Manager
                        </h3>
                        <div className="space-y-2 text-xs">
                            {navItems.map((item) => (
                                <div key={item.id} className="p-2.5 rounded-lg bg-[#FAF9F5] border border-[#E6E5DC] flex items-center justify-between">
                                    <div>
                                        <div className="font-bold text-[#173F35]">{item.titleEn}</div>
                                        <div className="text-[0.68rem] font-mono text-[#858A80]">
                                            {item.routePath} • Role: {item.requiredRole}
                                        </div>
                                    </div>
                                    <button
                                        onClick={() => handleToggleNavVisibility(item)}
                                        className={`px-3 py-1 rounded font-mono font-bold text-[0.68rem] ${
                                            item.isVisible ? 'bg-[#DCE7D8] text-[#173F35]' : 'bg-[#FDECEC] text-[#D94C45]'
                                        }`}
                                    >
                                        {item.isVisible ? 'VISIBLE' : 'HIDDEN'}
                                    </button>
                                </div>
                            ))}
                        </div>
                    </div>
                </div>
            )}

            {/* ================= TAB 6: ESP32 HARDWARE, PURGE & AUDIT ================= */}
            {activeTab === 'hardware' && (
                <div className="space-y-6">
                    <div className="bg-white border border-[#E6E5DC] rounded-xl p-5 shadow-sm space-y-3">
                        <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#173F35]">
                            Live ESP32 Hardware Nodes ({esp32Devices.length})
                        </h3>
                        {esp32Devices.length === 0 ? (
                            <div className="py-6 text-xs text-[#858A80] text-center">
                                0 ESP32 packets received yet — enable mobile hotspot (3bdo) to register hardware node automatically.
                            </div>
                        ) : (
                            <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                                {esp32Devices.map((d) => (
                                    <div key={d.deviceId} className="p-3.5 rounded-lg bg-[#FAF9F5] border border-[#E6E5DC] space-y-1 font-mono">
                                        <div className="flex justify-between font-bold text-[#173F35]">
                                            <span>{d.deviceId} (Pump {d.pumpId})</span>
                                            <span>{d.packetsReceived} packets</span>
                                        </div>
                                        <div className="text-[0.68rem] text-[#555A52]">
                                            Firmware: {d.firmwareVersion} • RSSI: {d.lastRssi} dBm • IP: {d.lastIp}
                                        </div>
                                        <div className="text-[0.68rem] text-[#858A80]">
                                            Last seen: {d.lastSeenAt ? new Date(d.lastSeenAt).toLocaleString() : '--'}
                                        </div>
                                    </div>
                                ))}
                            </div>
                        )}
                    </div>

                    <div className="bg-white border border-[#F8B4B1] rounded-xl p-5 shadow-sm space-y-3">
                        <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#9E1F1A]">
                            Database Zeroing & Purge Controls
                        </h3>
                        <p className="text-xs text-[#555A52]">
                            Safely clear operational tables at any time while keeping user accounts & site customizations intact.
                        </p>
                        <div className="flex flex-wrap gap-2">
                            {[
                                { scope: 'all_operational', label: 'Zero ALL Operational Telemetry & Pumps' },
                                { scope: 'telemetry', label: 'Clear Sensor Telemetry Only' },
                                { scope: 'alerts', label: 'Clear Alerts' },
                                { scope: 'work_orders', label: 'Clear Work Orders' },
                                { scope: 'crop_scans', label: 'Clear Field Vision Scans' },
                                { scope: 'visitors', label: 'Clear Cookie & Visitor Logs' },
                            ].map((p) => (
                                <button
                                    key={p.scope}
                                    onClick={() => handlePurge(p.scope)}
                                    className="px-3 py-1.5 rounded-lg bg-[#FDECEC] hover:bg-[#D94C45] hover:text-white text-[#9E1F1A] border border-[#F8B4B1] text-xs font-bold transition-colors"
                                >
                                    {p.label}
                                </button>
                            ))}
                        </div>
                    </div>

                    <div className="bg-white border border-[#E6E5DC] rounded-xl p-5 shadow-sm space-y-3">
                        <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#173F35]">
                            Security & Admin Audit Logs ({auditLogs.length})
                        </h3>
                        <div className="max-h-64 overflow-y-auto divide-y divide-[#F0EFEA] text-xs font-mono">
                            {auditLogs.map((lg) => (
                                <div key={lg.id} className="py-2 flex justify-between gap-2">
                                    <span>
                                        <strong className="text-[#173F35]">{lg.action}</strong> • {lg.actorEmail} • {lg.entityType}/{lg.entityId}
                                    </span>
                                    <span className="text-[#858A80] text-[0.68rem]">
                                        {lg.createdAt ? new Date(lg.createdAt).toLocaleString() : '--'}
                                    </span>
                                </div>
                            ))}
                        </div>
                    </div>
                </div>
            )}

            {/* ================= MODAL: VISITOR PAGE-BY-PAGE JOURNEY ================= */}
            {selectedSession && (
                <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
                    <div className="bg-white rounded-2xl max-w-2xl w-full p-5 max-h-[85vh] overflow-y-auto space-y-4 shadow-2xl">
                        <div className="flex justify-between items-center pb-3 border-b border-[#E6E5DC]">
                            <div>
                                <div className="text-xs font-extrabold text-[#173F35]">Visitor Session Journey</div>
                                <div className="text-[0.68rem] font-mono text-[#858A80]">
                                    Cookie: {selectedSession.session?.cookieId} • Source: {selectedSession.session?.referrerSource}
                                </div>
                            </div>
                            <button onClick={() => setSelectedSession(null)}><X size={18} /></button>
                        </div>

                        <div className="p-3 rounded-lg bg-[#FAF9F5] border border-[#E6E5DC] text-xs font-mono space-y-1">
                            <div><strong>Raw Referrer:</strong> {selectedSession.session?.referrerRaw || 'Direct Navigation'}</div>
                            <div><strong>Device/OS:</strong> {selectedSession.session?.deviceType} / {selectedSession.session?.os} / {selectedSession.session?.browser}</div>
                            <div><strong>Client IP:</strong> {selectedSession.session?.ipAddress || '--'}</div>
                            <div><strong>Cookies Captured:</strong> {JSON.stringify(selectedSession.session?.cookiesSnapshot || {})}</div>
                        </div>

                        <div className="space-y-2">
                            <div className="text-xs font-bold text-[#173F35] uppercase">Chronological Page & Action Timeline</div>
                            {(selectedSession.events || []).map((ev) => (
                                <div key={ev.id} className="p-2.5 rounded border border-[#E6E5DC] flex justify-between items-center text-xs">
                                    <div>
                                        <span className="px-1.5 py-0.5 rounded bg-[#DCE7D8] text-[#173F35] font-mono font-bold text-[0.65rem] mr-2">
                                            {ev.eventType.toUpperCase()}
                                        </span>
                                        <span className="font-mono font-bold">{ev.pagePath}</span>
                                        {ev.actionName && <span className="ml-2 text-[#925805] font-mono">({ev.actionName})</span>}
                                        <div className="text-[0.68rem] text-[#858A80] font-mono mt-0.5">
                                            {ev.enteredAt ? new Date(ev.enteredAt).toLocaleString() : ''}
                                        </div>
                                    </div>
                                    <div className="font-mono font-bold text-[#173F35]">
                                        {formatDuration(ev.durationSeconds)}
                                    </div>
                                </div>
                            ))}
                        </div>
                    </div>
                </div>
            )}

            {/* ================= MODAL: CREATE NEW ACCOUNT ================= */}
            {showCreateUser && (
                <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
                    <div className="bg-white rounded-2xl max-w-md w-full p-6 space-y-4 shadow-2xl">
                        <div className="flex justify-between items-center pb-2 border-b border-[#E6E5DC]">
                            <h3 className="font-extrabold text-sm text-[#173F35]">Create New Account</h3>
                            <button onClick={() => setShowCreateUser(false)}><X size={18} /></button>
                        </div>
                        <form onSubmit={handleCreateUser} className="space-y-3 text-xs">
                            <input
                                type="text"
                                required
                                placeholder="Full Name"
                                value={newUserForm.fullName}
                                onChange={(e) => setNewUserForm({ ...newUserForm, fullName: e.target.value })}
                                className="w-full p-2 rounded border border-[#D8D7CD]"
                            />
                            <input
                                type="email"
                                required
                                placeholder="Email Address"
                                value={newUserForm.email}
                                onChange={(e) => setNewUserForm({ ...newUserForm, email: e.target.value })}
                                className="w-full p-2 rounded border border-[#D8D7CD]"
                            />
                            <input
                                type="password"
                                required
                                minLength={6}
                                placeholder="Initial Password (min 6 chars)"
                                value={newUserForm.password}
                                onChange={(e) => setNewUserForm({ ...newUserForm, password: e.target.value })}
                                className="w-full p-2 rounded border border-[#D8D7CD]"
                            />
                            <div className="grid grid-cols-2 gap-2">
                                <select
                                    value={newUserForm.role}
                                    onChange={(e) => setNewUserForm({ ...newUserForm, role: e.target.value })}
                                    className="w-full p-2 rounded border border-[#D8D7CD] bg-white font-mono"
                                >
                                    {ROLES.map((r) => <option key={r} value={r}>{r}</option>)}
                                </select>
                                <select
                                    value={newUserForm.planTier}
                                    onChange={(e) => setNewUserForm({ ...newUserForm, planTier: e.target.value })}
                                    className="w-full p-2 rounded border border-[#D8D7CD] bg-white font-mono"
                                >
                                    {PLANS.map((p) => <option key={p} value={p}>{p}</option>)}
                                </select>
                            </div>
                            <input
                                type="number"
                                step="0.01"
                                placeholder="Monthly Price USD (0 for Free)"
                                value={newUserForm.monthlyPriceUsd}
                                onChange={(e) => setNewUserForm({ ...newUserForm, monthlyPriceUsd: e.target.value })}
                                className="w-full p-2 rounded border border-[#D8D7CD] font-mono"
                            />
                            <button type="submit" className="w-full py-2.5 rounded-lg bg-[#173F35] text-[#C7F36B] font-extrabold">
                                Create Account
                            </button>
                        </form>
                    </div>
                </div>
            )}

            {/* ================= MODAL: EDIT USER PERMISSIONS & SETTINGS ================= */}
            {editingUser && (
                <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
                    <div className="bg-white rounded-2xl max-w-lg w-full p-6 space-y-4 shadow-2xl max-h-[90vh] overflow-y-auto">
                        <div className="flex justify-between items-center pb-2 border-b border-[#E6E5DC]">
                            <h3 className="font-extrabold text-sm text-[#173F35]">Edit Account: {editingUser.email}</h3>
                            <button onClick={() => setEditingUser(null)}><X size={18} /></button>
                        </div>
                        <form onSubmit={handleSaveUserEdit} className="space-y-3 text-xs">
                            <div className="grid grid-cols-2 gap-2">
                                <div>
                                    <label className="block font-bold mb-1">Full Name</label>
                                    <input
                                        type="text"
                                        value={editingUser.displayName || ''}
                                        onChange={(e) => setEditingUser({ ...editingUser, displayName: e.target.value })}
                                        className="w-full p-2 rounded border border-[#D8D7CD]"
                                    />
                                </div>
                                <div>
                                    <label className="block font-bold mb-1">Role</label>
                                    <select
                                        value={editingUser.role}
                                        onChange={(e) => setEditingUser({ ...editingUser, role: e.target.value })}
                                        className="w-full p-2 rounded border border-[#D8D7CD] bg-white font-mono"
                                    >
                                        {ROLES.map((r) => <option key={r} value={r}>{r}</option>)}
                                    </select>
                                </div>
                            </div>

                            <div className="grid grid-cols-3 gap-2">
                                <div>
                                    <label className="block font-bold mb-1">Plan Tier</label>
                                    <select
                                        value={editingUser.planTier}
                                        onChange={(e) => setEditingUser({ ...editingUser, planTier: e.target.value })}
                                        className="w-full p-2 rounded border border-[#D8D7CD] bg-white font-mono"
                                    >
                                        {PLANS.map((p) => <option key={p} value={p}>{p}</option>)}
                                    </select>
                                </div>
                                <div>
                                    <label className="block font-bold mb-1">Billing Status</label>
                                    <select
                                        value={editingUser.billingStatus}
                                        onChange={(e) => setEditingUser({ ...editingUser, billingStatus: e.target.value })}
                                        className="w-full p-2 rounded border border-[#D8D7CD] bg-white font-mono"
                                    >
                                        <option value="ACTIVE">ACTIVE</option>
                                        <option value="PAID">PAID</option>
                                        <option value="PAST_DUE">PAST_DUE</option>
                                        <option value="CANCELLED">CANCELLED</option>
                                    </select>
                                </div>
                                <div>
                                    <label className="block font-bold mb-1">Monthly USD</label>
                                    <input
                                        type="number"
                                        step="0.01"
                                        value={editingUser.monthlyPriceUsd || 0}
                                        onChange={(e) => setEditingUser({ ...editingUser, monthlyPriceUsd: e.target.value })}
                                        className="w-full p-2 rounded border border-[#D8D7CD] font-mono"
                                    />
                                </div>
                            </div>

                            <label className="flex items-center gap-2 p-2 rounded bg-[#FAF9F5] border border-[#E6E5DC] font-bold">
                                <input
                                    type="checkbox"
                                    checked={Boolean(editingUser.isActive)}
                                    onChange={(e) => setEditingUser({ ...editingUser, isActive: e.target.checked })}
                                    className="accent-[#173F35]"
                                />
                                <span>Account Active (Uncheck to suspend access immediately)</span>
                            </label>

                            <div>
                                <div className="font-bold mb-1">Granular Permissions</div>
                                <div className="grid grid-cols-2 gap-2">
                                    {[
                                        'canControlPumps',
                                        'canExportData',
                                        'canUseRAG',
                                        'canUseVision',
                                        'canEditThresholds',
                                        'canAccessAdmin',
                                    ].map((permKey) => (
                                        <label key={permKey} className="flex items-center gap-1.5 p-1.5 rounded bg-[#FAF9F5] border border-[#E6E5DC] font-mono text-[0.68rem]">
                                            <input
                                                type="checkbox"
                                                checked={Boolean(editingUser.permissions?.[permKey])}
                                                onChange={(e) =>
                                                    setEditingUser({
                                                        ...editingUser,
                                                        permissions: { ...(editingUser.permissions || {}), [permKey]: e.target.checked },
                                                    })
                                                }
                                            />
                                            <span>{permKey}</span>
                                        </label>
                                    ))}
                                </div>
                            </div>

                            <input
                                type="password"
                                placeholder="Reset Password (optional, min 6 chars)"
                                value={editingUser.newPassword || ''}
                                onChange={(e) => setEditingUser({ ...editingUser, newPassword: e.target.value })}
                                className="w-full p-2 rounded border border-[#D8D7CD]"
                            />

                            <textarea
                                rows={2}
                                placeholder="Admin internal notes on this user..."
                                value={editingUser.notes || ''}
                                onChange={(e) => setEditingUser({ ...editingUser, notes: e.target.value })}
                                className="w-full p-2 rounded border border-[#D8D7CD]"
                            />

                            <button type="submit" className="w-full py-2.5 rounded-lg bg-[#173F35] text-[#C7F36B] font-extrabold">
                                Save User Changes
                            </button>
                        </form>
                    </div>
                </div>
            )}
        </div>
    );
}
