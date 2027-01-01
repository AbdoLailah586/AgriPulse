import React, { useState, useEffect, useCallback, useRef } from 'react';
import { Plus, Trash2, Eye, Check, X, Download, AlertTriangle, ChevronLeft, ChevronRight, Lock } from 'lucide-react';
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip } from 'recharts';
import { adminService, authService } from '../services/api';
import { useSiteConfig } from '../context/SiteConfigContext';
import AdminShell from './admin/AdminShell';
import SecurityPanel from './admin/SecurityPanel';
import WhatsAppAdminPanel from './admin/WhatsAppAdminPanel';
import LegalAnalyticsPanel from './admin/LegalAnalyticsPanel';
import { ALL_ADMIN_SECTIONS } from '../services/api/authService';
import { downloadSafeCsv } from '../utils/safeExport';
import { CardGridSkeleton, TableSkeleton } from '../components/Skeletons';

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
    const currentUser = authService.getCurrentUser();
    const isFullAdmin = authService.isFullAdmin(currentUser);
    const visibleSections = authService.permittedAdminSections(currentUser);

    const [activeSection, setActiveSection] = useState(() => visibleSections[0] || 'overview');
    const [lang, setLang] = useState(() => {
        try {
            return localStorage.getItem('agripulse_admin_lang_v1') || 'ar';
        } catch {
            return 'ar';
        }
    });
    const isAr = lang === 'ar';

    const [loading, setLoading] = useState(true);
    const [error, setError] = useState('');
    const [toast, setToast] = useState('');

    // Core Admin Data
    const [analytics, setAnalytics] = useState(null);
    const [esp32Devices, setEsp32Devices] = useState([]);
    const [customForm, setCustomForm] = useState(null);
    const [navItems, setNavItems] = useState([]);
    const [transactions, setTransactions] = useState([]);
    const [auditLogs, setAuditLogs] = useState([]);

    // Server-side Paginated Visitors
    const [visitorsPage, setVisitorsPage] = useState(1);
    const [visitorsData, setVisitorsData] = useState({ items: [], total: 0, totalPages: 1 });
    const [visitorSearch, setVisitorSearch] = useState('');
    const [sourceFilter, setSourceFilter] = useState('ALL');

    // Server-side Paginated Users
    const [usersPage, setUsersPage] = useState(1);
    const [usersData, setUsersData] = useState({ items: [], total: 0, totalPages: 1 });
    const [allUsersForBilling, setAllUsersForBilling] = useState([]);
    const [userSearch, setUserSearch] = useState('');

    // Debounced inline Site Customizations patch queue (joe-store 600ms pattern)
    const pendingPatchRef = useRef({});
    const patchTimerRef = useRef(null);

    // Modals / Drawers
    const [selectedSession, setSelectedSession] = useState(null);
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

    const notify = useCallback((msg) => {
        setToast(msg);
        setTimeout(() => setToast(''), 3500);
    }, []);

    const flushCustomPatch = useCallback(async () => {
        if (patchTimerRef.current) {
            clearTimeout(patchTimerRef.current);
            patchTimerRef.current = null;
        }
        const patch = { ...pendingPatchRef.current };
        if (Object.keys(patch).length === 0) return;
        pendingPatchRef.current = {};
        try {
            await adminService.updateCustomizations(patch);
            await refreshConfig();
            notify(isAr ? 'تم حفظ التعديلات تلقائياً.' : 'Changes auto-saved.');
        } catch (err) {
            setError(err?.response?.data?.detail || 'Auto-save failed.');
        }
    }, [refreshConfig, notify, isAr]);

    const queueCustomPatch = useCallback((patch) => {
        setCustomForm((prev) => ({ ...(prev || {}), ...patch }));
        pendingPatchRef.current = { ...pendingPatchRef.current, ...patch };
        if (patchTimerRef.current) clearTimeout(patchTimerRef.current);
        patchTimerRef.current = setTimeout(() => {
            flushCustomPatch();
        }, 600);
    }, [flushCustomPatch]);

    useEffect(() => () => {
        flushCustomPatch();
    }, [flushCustomPatch]);

    const loadAll = useCallback(async () => {
        setLoading(true);
        setError('');
        try {
            const tasks = [adminService.getOverview()];
            if (visibleSections.includes('users') || visibleSections.includes('billing')) {
                tasks.push(adminService.listUsersPaginated({ page: usersPage, limit: 50, search: userSearch }));
            } else {
                tasks.push(Promise.resolve(null));
            }
            if (visibleSections.includes('visitors')) {
                tasks.push(adminService.listVisitorsPaginated({ page: visitorsPage, limit: 50, search: visitorSearch, source: sourceFilter }));
            } else {
                tasks.push(Promise.resolve(null));
            }
            if (visibleSections.includes('billing')) {
                tasks.push(adminService.getBilling());
            } else {
                tasks.push(Promise.resolve(null));
            }
            if (visibleSections.includes('security')) {
                tasks.push(adminService.getAuditLogs());
            } else {
                tasks.push(Promise.resolve(null));
            }

            const [ovRes, usersRes, visitorsRes, billRes, logsRes] = await Promise.all(tasks);
            setAnalytics(ovRes?.data?.analytics || null);
            setEsp32Devices(ovRes?.data?.esp32Devices || []);
            setCustomForm(ovRes?.data?.customizations || null);
            setNavItems(ovRes?.data?.navItems || []);

            if (usersRes?.data) {
                setUsersData(usersRes.data);
                setAllUsersForBilling(usersRes.data.items || []);
                if (usersRes.data.items?.length > 0 && !paymentForm.userId) {
                    setPaymentForm((prev) => ({ ...prev, userId: usersRes.data.items[0].id }));
                }
            }
            if (visitorsRes?.data) {
                setVisitorsData(visitorsRes.data);
            }
            if (billRes?.data) {
                setTransactions(billRes.data.transactions || []);
                if (Array.isArray(billRes.data.users) && billRes.data.users.length > 0) {
                    setAllUsersForBilling(billRes.data.users);
                }
            }
            if (logsRes?.data) {
                setAuditLogs(logsRes.data || []);
            }
        } catch (err) {
            setError(err?.response?.data?.detail || err?.message || 'Failed to load Admin Control Center.');
        } finally {
            setLoading(false);
        }
    }, [usersPage, userSearch, visitorsPage, visitorSearch, sourceFilter, paymentForm.userId]);

    useEffect(() => {
        const timer = setTimeout(() => {
            loadAll();
        }, 250);
        return () => clearTimeout(timer);
    }, [loadAll]);

    const handleSectionSelect = (secKey) => {
        flushCustomPatch();
        setActiveSection(secKey);
    };

    const openVisitorTimeline = async (sessId) => {
        try {
            const res = await adminService.getVisitorTimeline(sessId);
            setSelectedSession(res?.data || null);
        } catch {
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
            notify(isAr ? 'تم إنشاء الحساب بنجاح.' : 'New account created cleanly in Neon PostgreSQL.');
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
            if (editingUser.newPassword && editingUser.newPassword.length >= 8) {
                payload.newPassword = editingUser.newPassword;
            }
            await adminService.updateUser(editingUser.id, payload);
            setEditingUser(null);
            notify(isAr ? 'تم تحديث بيانات وصلاحيات المستخدم.' : 'User permissions, role & settings updated.');
            loadAll();
        } catch (err) {
            setError(err?.response?.data?.detail || 'Failed updating user.');
        }
    };

    const handleDeleteUser = async (userId, email) => {
        if (!window.confirm(isAr ? `حذف المستخدم ${email} نهائياً؟` : `Permanently delete user ${email}?`)) return;
        try {
            await adminService.deleteUser(userId);
            notify(isAr ? `تم حذف ${email}` : `Deleted user ${email}.`);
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
            notify(isAr ? 'تم تسجيل الدفع وتحديث الباقة.' : 'Payment recorded & subscription updated.');
            loadAll();
        } catch (err) {
            setError(err?.response?.data?.detail || 'Failed recording payment.');
        }
    };

    const handleSaveCustomizations = async (e) => {
        e.preventDefault();
        if (!customForm) return;
        try {
            pendingPatchRef.current = {};
            await adminService.updateCustomizations(customForm);
            await refreshConfig();
            notify(isAr ? 'تم حفظ إعدادات الموقع ونشرها مباشرة.' : 'Site customizations published live across platform.');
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
        } catch {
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

    const exportVisitorsSafeCsv = () => {
        const rows = visitorsData.items || [];
        if (!rows.length) return;
        downloadSafeCsv(
            `agripulse-visitors-${new Date().toISOString().slice(0, 10)}.csv`,
            ['cookie_id', 'source', 'entry_path', 'page_count', 'dwell_seconds', 'device', 'browser', 'os', 'ip', 'user_email', 'started_at'],
            rows.map((s) => [
                s.cookieId,
                s.referrerSource,
                s.entryPath,
                s.pageCount,
                s.totalDurationSec,
                s.deviceType,
                s.browser,
                s.os,
                s.ipAddress,
                s.userEmail || 'anonymous',
                s.startedAt,
            ])
        );
    };

    const kpis = analytics?.kpis || {};
    const trafficSources = analytics?.trafficSources || [];
    const topPages = analytics?.topPages || [];

    return (
        <AdminShell
            activeSection={activeSection}
            onSelectSection={handleSectionSelect}
            visibleSections={visibleSections}
            onRefresh={loadAll}
            loading={loading}
            lang={lang}
            onToggleLang={setLang}
        >
            {toast && (
                <div role="status" className="p-3 bg-[#DCE7D8] border border-[#B5CDB0] rounded-xl text-xs text-[#173F35] font-bold flex items-center gap-2">
                    <Check size={15} /> <span>{toast}</span>
                </div>
            )}
            {error && (
                <div role="alert" className="p-3 bg-[#FDECEC] border border-[#F8B4B1] rounded-xl text-xs text-[#9E1F1A] flex justify-between items-center">
                    <div className="flex items-center gap-2"><AlertTriangle size={15} /><span>{error}</span></div>
                    <button type="button" onClick={() => setError('')} className="underline font-bold">Dismiss</button>
                </div>
            )}

            {/* ================= 1. OVERVIEW ================= */}
            {activeSection === 'overview' && (
                loading && !analytics ? (
                    <CardGridSkeleton count={4} />
                ) : (
                    <div className="space-y-6">
                        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                            {[
                                { label: isAr ? 'الكوكيز الفريدة' : 'Unique Cookies', val: kpis.uniqueCookies || 0 },
                                { label: isAr ? 'إجمالي الجلسات' : 'Total Sessions', val: kpis.totalSessions || 0 },
                                { label: isAr ? 'النشطون الآن' : 'Active Now (5m)', val: kpis.activeNow || 0 },
                                { label: isAr ? 'متوسط البقاء' : 'Avg Dwell Time', val: formatDuration(kpis.avgSessionDurationSec) },
                                { label: isAr ? 'حسابات مدفوعة' : 'Paying Accounts', val: kpis.payingAccounts || 0 },
                                { label: isAr ? 'العائد الشهري MRR' : 'Monthly MRR', val: `$${Number(kpis.mrrUsd || 0).toFixed(0)}` },
                                { label: isAr ? 'بوابات ESP32' : 'ESP32 Rigs', val: kpis.esp32Rigs || 0 },
                                { label: isAr ? 'إجمالي الحسابات' : 'Total Accounts', val: kpis.totalUsers || 0 },
                            ].map((k, i) => (
                                <div key={i} className="p-3.5 bg-white border border-[#E6E5DC] rounded-xl shadow-xs">
                                    <div className="text-[0.65rem] uppercase font-bold text-[#858A80]">{k.label}</div>
                                    <div className="text-xl font-extrabold text-[#173F35] font-mono mt-1">{k.val}</div>
                                </div>
                            ))}
                        </div>

                        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
                            <div className="lg:col-span-6 bg-white border border-[#E6E5DC] rounded-xl p-5 shadow-sm space-y-3">
                                <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#173F35]" data-search-anchor="sources">
                                    Visitor Acquisition Sources (Google, Facebook, Direct, UTMs)
                                </h3>
                                <div className="h-64">
                                    {trafficSources.length === 0 ? (
                                        <div className="h-full flex items-center justify-center text-xs text-[#858A80]">
                                            {isAr ? 'لا توجد جلسات بموافقة الكوكيز بعد.' : 'No consented visitor sessions recorded yet.'}
                                        </div>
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
                                    {isAr ? 'الصفحات الأكثر زيارة ومدة البقاء' : 'Most Visited Pages & Average Dwell Time'}
                                </h3>
                                <div className="overflow-x-auto max-h-64">
                                    <table className="w-full text-xs text-start">
                                        <thead>
                                            <tr className="border-b border-[#E6E5DC] text-[#858A80] uppercase text-[0.65rem]">
                                                <th className="py-2">Page Path</th>
                                                <th className="py-2">Views</th>
                                                <th className="py-2">Avg Dwell</th>
                                            </tr>
                                        </thead>
                                        <tbody className="divide-y divide-[#F0EFEA]">
                                            {topPages.length === 0 ? (
                                                <tr><td colSpan={3} className="py-8 text-center text-[#858A80]">0 consented events yet.</td></tr>
                                            ) : (
                                                topPages.map((pg, idx) => (
                                                    <tr key={idx}>
                                                        <td className="py-2 font-mono font-bold text-[#173F35]">{pg.path}</td>
                                                        <td className="py-2 font-mono">{pg.views}</td>
                                                        <td className="py-2 font-mono text-[#173F35] font-bold">{formatDuration(pg.avgDwellSec)}</td>
                                                    </tr>
                                                ))
                                            )}
                                        </tbody>
                                    </table>
                                </div>
                            </div>
                        </div>
                    </div>
                )
            )}

            {/* ================= 2. VISITORS (PAGINATED + SAFE CSV) ================= */}
            {activeSection === 'visitors' && (
                <div className="space-y-4">
                    <div className="flex flex-wrap items-center justify-between gap-3 bg-white p-3.5 rounded-xl border border-[#E6E5DC]">
                        <h3 className="text-xs font-extrabold uppercase text-[#173F35] w-full sm:w-auto" data-search-anchor="visitors">
                            Anonymous & Authenticated Cookie Sessions ({visitorsData.total})
                        </h3>
                        <input
                            type="text"
                            value={visitorSearch}
                            onChange={(e) => { setVisitorSearch(e.target.value); setVisitorsPage(1); }}
                            placeholder="Search cookie, source, IP, email..."
                            className="flex-1 min-w-[200px] px-3 py-1.5 rounded-lg border border-[#D8D7CD] text-xs"
                        />
                        <select
                            value={sourceFilter}
                            onChange={(e) => { setSourceFilter(e.target.value); setVisitorsPage(1); }}
                            className="px-3 py-1.5 rounded-lg border border-[#D8D7CD] text-xs bg-white font-semibold"
                        >
                            <option value="ALL">All Sources</option>
                            {trafficSources.map((s) => (
                                <option key={s.source} value={s.source}>{s.source}</option>
                            ))}
                        </select>
                        <button type="button" onClick={exportVisitorsSafeCsv} className="agri-btn agri-btn-outline text-xs">
                            <Download size={13} /> Safe CSV
                        </button>
                    </div>

                    {loading ? <TableSkeleton rows={5} /> : (
                        <div className="bg-white border border-[#E6E5DC] rounded-xl overflow-hidden shadow-sm">
                            <div className="overflow-x-auto">
                                <table className="w-full text-xs text-start">
                                    <thead>
                                        <tr className="bg-[#FAF9F5] border-b border-[#E6E5DC] text-[#858A80] uppercase text-[0.65rem]">
                                            <th className="py-3 px-3">Visitor / Identity</th>
                                            <th className="py-3 px-3">Source</th>
                                            <th className="py-3 px-3">Entry / Pages</th>
                                            <th className="py-3 px-3">Dwell</th>
                                            <th className="py-3 px-3">Device / IP</th>
                                            <th className="py-3 px-3 text-end">Journey</th>
                                        </tr>
                                    </thead>
                                    <tbody className="divide-y divide-[#F0EFEA]">
                                        {(visitorsData.items || []).length === 0 ? (
                                            <tr><td colSpan={6} className="py-10 text-center text-[#858A80]">0 consented visitor sessions matching filter.</td></tr>
                                        ) : (
                                            visitorsData.items.map((s) => (
                                                <tr key={s.id} className="hover:bg-[#FAF9F5]">
                                                    <td className="py-2.5 px-3">
                                                        <div className="font-mono font-bold text-[#173F35] text-[0.7rem]">{s.cookieId}</div>
                                                        <div className="text-[0.68rem] text-[#858A80]">{s.userEmail || 'Anonymous Guest'}</div>
                                                    </td>
                                                    <td className="py-2.5 px-3">
                                                        <span className="px-2 py-0.5 rounded bg-[#DCE7D8] text-[#173F35] font-bold text-[0.68rem]">{s.referrerSource}</span>
                                                    </td>
                                                    <td className="py-2.5 px-3 font-mono text-[0.7rem]">
                                                        <div>{s.entryPath}</div>
                                                        <div className="text-[#858A80]">{s.pageCount} page(s)</div>
                                                    </td>
                                                    <td className="py-2.5 px-3 font-mono font-bold text-[#173F35]">{formatDuration(s.totalDurationSec)}</td>
                                                    <td className="py-2.5 px-3 text-[0.68rem]">{s.deviceType} • {s.browser} ({s.ipAddress || '--'})</td>
                                                    <td className="py-2.5 px-3 text-end">
                                                        <button
                                                            type="button"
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
                            <div className="flex items-center justify-between px-4 py-2.5 border-t border-[#E6E5DC] text-xs">
                                <span className="text-[#858A80]">Page {visitorsData.page} / {visitorsData.totalPages} ({visitorsData.total} records)</span>
                                <div className="flex gap-1.5">
                                    <button type="button" disabled={visitorsPage <= 1} onClick={() => setVisitorsPage((p) => p - 1)} className="px-2.5 py-1 rounded border border-[#D8D7CD] disabled:opacity-40"><ChevronLeft size={14} /></button>
                                    <button type="button" disabled={visitorsPage >= visitorsData.totalPages} onClick={() => setVisitorsPage((p) => p + 1)} className="px-2.5 py-1 rounded border border-[#D8D7CD] disabled:opacity-40"><ChevronRight size={14} /></button>
                                </div>
                            </div>
                        </div>
                    )}
                </div>
            )}

            {/* ================= 3. USERS & SECTION RBAC ================= */}
            {activeSection === 'users' && (
                <div className="space-y-4">
                    <div className="flex flex-wrap justify-between items-center gap-2 bg-white p-3.5 rounded-xl border border-[#E6E5DC]">
                        <h3 className="text-xs font-extrabold uppercase text-[#173F35]" data-search-anchor="users">
                            Registered Platform Accounts ({usersData.total})
                        </h3>
                        <input
                            type="text"
                            value={userSearch}
                            onChange={(e) => { setUserSearch(e.target.value); setUsersPage(1); }}
                            placeholder="Search user email or name..."
                            className="flex-1 min-w-[180px] px-3 py-1.5 rounded-lg border border-[#D8D7CD] text-xs"
                        />
                        {isFullAdmin && (
                            <button type="button" onClick={() => setShowCreateUser(true)} className="agri-btn agri-btn-lime text-xs">
                                <Plus size={14} /> Create Account
                            </button>
                        )}
                    </div>

                    {loading ? <TableSkeleton rows={5} /> : (
                        <div className="bg-white border border-[#E6E5DC] rounded-xl overflow-hidden shadow-sm">
                            <div className="overflow-x-auto">
                                <table className="w-full text-xs text-start">
                                    <thead>
                                        <tr className="bg-[#FAF9F5] border-b border-[#E6E5DC] text-[#858A80] uppercase text-[0.65rem]">
                                            <th className="py-3 px-3">User / Email</th>
                                            <th className="py-3 px-3">Role & 2FA</th>
                                            <th className="py-3 px-3">Plan & Billing</th>
                                            <th className="py-3 px-3">Status</th>
                                            <th className="py-3 px-3 text-end">Actions</th>
                                        </tr>
                                    </thead>
                                    <tbody className="divide-y divide-[#F0EFEA]">
                                        {(usersData.items || []).map((u) => {
                                            const lockedOwner = Boolean(u.isOwner || u.email === 'admin@agripulse.ai');
                                            const isSelf = currentUser?.id === u.id;
                                            return (
                                                <tr key={u.id} className="hover:bg-[#FAF9F5]">
                                                    <td className="py-3 px-3">
                                                        <div className="font-bold text-[#173F35] flex items-center gap-1.5">
                                                            <span>{u.displayName}</span>
                                                            {lockedOwner && (
                                                                <span className="px-1.5 py-0.5 rounded bg-[#102D27] text-[#C7F36B] text-[0.6rem] font-mono">OWNER</span>
                                                            )}
                                                        </div>
                                                        <div className="font-mono text-[0.68rem] text-[#858A80]">{u.email}</div>
                                                    </td>
                                                    <td className="py-3 px-3 font-mono font-bold">
                                                        <div>{u.role}</div>
                                                        {u.totpEnabled && <span className="text-[0.62rem] text-[#173F35]">✓ 2FA</span>}
                                                    </td>
                                                    <td className="py-3 px-3 font-mono">
                                                        <span className="px-2 py-0.5 rounded bg-[#DCE7D8] text-[#173F35] font-bold">{u.planTier}</span>{' '}
                                                        <span className="text-[#858A80]">${u.monthlyPriceUsd}/mo</span>
                                                    </td>
                                                    <td className="py-3 px-3">
                                                        <span className={`px-2 py-0.5 rounded font-mono font-bold text-[0.65rem] ${
                                                            u.isActive ? 'bg-[#DCE7D8] text-[#173F35]' : 'bg-[#FDECEC] text-[#D94C45]'
                                                        }`}>
                                                            {u.isActive ? 'ACTIVE' : 'SUSPENDED'}
                                                        </span>
                                                    </td>
                                                    <td className="py-3 px-3 text-end space-x-1.5">
                                                        {isFullAdmin && (
                                                            <button
                                                                type="button"
                                                                onClick={() => setEditingUser({ ...u, newPassword: '' })}
                                                                className="px-2.5 py-1 rounded bg-[#EFEFE7] hover:bg-[#173F35] hover:text-white font-bold text-[0.68rem]"
                                                            >
                                                                Edit / RBAC
                                                            </button>
                                                        )}
                                                        {isFullAdmin && !lockedOwner && !isSelf && (
                                                            <button
                                                                type="button"
                                                                onClick={() => handleDeleteUser(u.id, u.email)}
                                                                className="p-1.5 rounded bg-[#FDECEC] text-[#D94C45] hover:bg-[#D94C45] hover:text-white"
                                                                aria-label={`Delete ${u.email}`}
                                                            >
                                                                <Trash2 size={13} />
                                                            </button>
                                                        )}
                                                    </td>
                                                </tr>
                                            );
                                        })}
                                    </tbody>
                                </table>
                            </div>
                            <div className="flex items-center justify-between px-4 py-2.5 border-t border-[#E6E5DC] text-xs">
                                <span className="text-[#858A80]">Page {usersData.page} / {usersData.totalPages} ({usersData.total} accounts)</span>
                                <div className="flex gap-1.5">
                                    <button type="button" disabled={usersPage <= 1} onClick={() => setUsersPage((p) => p - 1)} className="px-2.5 py-1 rounded border border-[#D8D7CD] disabled:opacity-40"><ChevronLeft size={14} /></button>
                                    <button type="button" disabled={usersPage >= usersData.totalPages} onClick={() => setUsersPage((p) => p + 1)} className="px-2.5 py-1 rounded border border-[#D8D7CD] disabled:opacity-40"><ChevronRight size={14} /></button>
                                </div>
                            </div>
                        </div>
                    )}
                </div>
            )}

            {/* ================= 4. BILLING ================= */}
            {activeSection === 'billing' && (
                <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
                    <div className="lg:col-span-4 bg-white border border-[#E6E5DC] rounded-xl p-5 shadow-sm space-y-4">
                        <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#173F35] pb-2 border-b border-[#F0EFEA]" data-search-anchor="billing">
                            Record Subscription Payment
                        </h3>
                        <form onSubmit={handleRecordPayment} className="space-y-3 text-xs">
                            <div>
                                <label className="block font-bold mb-1">Select Account</label>
                                <select value={paymentForm.userId} onChange={(e) => setPaymentForm({ ...paymentForm, userId: e.target.value })} className="w-full p-2 rounded border border-[#D8D7CD] bg-white">
                                    {allUsersForBilling.map((u) => (
                                        <option key={u.id} value={u.id}>{u.displayName} ({u.email})</option>
                                    ))}
                                </select>
                            </div>
                            <div className="grid grid-cols-2 gap-2">
                                <select value={paymentForm.planTier} onChange={(e) => setPaymentForm({ ...paymentForm, planTier: e.target.value })} className="p-2 rounded border border-[#D8D7CD] bg-white font-mono">
                                    {PLANS.map((p) => <option key={p} value={p}>{p}</option>)}
                                </select>
                                <input type="number" step="0.01" value={paymentForm.amountUsd} onChange={(e) => setPaymentForm({ ...paymentForm, amountUsd: e.target.value })} className="p-2 rounded border border-[#D8D7CD] font-mono" />
                            </div>
                            <div className="grid grid-cols-2 gap-2">
                                <select value={paymentForm.paymentMethod} onChange={(e) => setPaymentForm({ ...paymentForm, paymentMethod: e.target.value })} className="p-2 rounded border border-[#D8D7CD] bg-white">
                                    <option value="CARD">Card / Stripe</option>
                                    <option value="VODAFONE_CASH">Vodafone Cash</option>
                                    <option value="INSTAPAY">InstaPay</option>
                                    <option value="BANK">Bank Transfer</option>
                                </select>
                                <select value={paymentForm.status} onChange={(e) => setPaymentForm({ ...paymentForm, status: e.target.value })} className="p-2 rounded border border-[#D8D7CD] bg-white font-mono">
                                    <option value="PAID">PAID</option>
                                    <option value="PENDING">PENDING</option>
                                    <option value="REFUNDED">REFUNDED</option>
                                </select>
                            </div>
                            <input type="text" value={paymentForm.notes} onChange={(e) => setPaymentForm({ ...paymentForm, notes: e.target.value })} placeholder="Invoice note..." className="w-full p-2 rounded border border-[#D8D7CD]" />
                            <button type="submit" className="w-full py-2.5 rounded-lg bg-[#173F35] text-[#C7F36B] font-extrabold">
                                Record Payment in Neon DB
                            </button>
                        </form>
                    </div>

                    <div className="lg:col-span-8 bg-white border border-[#E6E5DC] rounded-xl p-5 shadow-sm space-y-4">
                        <div className="flex justify-between items-center pb-2 border-b border-[#F0EFEA]">
                            <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#173F35]">Billing History ({transactions.length})</h3>
                            <span className="font-mono text-xs font-bold text-[#173F35]">Total: ${Number(kpis.totalRevenueUsd || 0).toFixed(2)} USD</span>
                        </div>
                        <div className="overflow-x-auto">
                            <table className="w-full text-xs text-start">
                                <thead>
                                    <tr className="border-b border-[#E6E5DC] text-[#858A80] uppercase text-[0.65rem]">
                                        <th className="py-2">Invoice</th>
                                        <th className="py-2">Customer</th>
                                        <th className="py-2">Plan</th>
                                        <th className="py-2">Amount</th>
                                        <th className="py-2">Status</th>
                                    </tr>
                                </thead>
                                <tbody className="divide-y divide-[#F0EFEA]">
                                    {transactions.length === 0 ? (
                                        <tr><td colSpan={5} className="py-8 text-center text-[#858A80]">0 billing transactions recorded yet.</td></tr>
                                    ) : (
                                        transactions.map((tx) => (
                                            <tr key={tx.id}>
                                                <td className="py-2 font-mono font-bold">{tx.referenceCode}</td>
                                                <td className="py-2">{tx.userName} ({tx.userEmail})</td>
                                                <td className="py-2 font-mono">{tx.planTier}</td>
                                                <td className="py-2 font-mono font-bold text-[#173F35]">${tx.amountUsd}</td>
                                                <td className="py-2 font-mono font-bold">{tx.status}</td>
                                            </tr>
                                        ))
                                    )}
                                </tbody>
                            </table>
                        </div>
                    </div>
                </div>
            )}

            {/* ================= 5. SECURITY, 2FA, BREACH REPORTS & AUDIT ================= */}
            {activeSection === 'security' && (
                <div className="space-y-5">
                    <SecurityPanel isAr={isAr} onNotify={notify} />
                    <div className="agri-card space-y-3">
                        <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#173F35]">Security & Admin Audit Logs ({auditLogs.length})</h3>
                        <div className="max-h-64 overflow-y-auto divide-y divide-[#F0EFEA] text-xs font-mono">
                            {auditLogs.map((lg) => (
                                <div key={lg.id} className="py-2 flex justify-between gap-2">
                                    <span><strong className="text-[#173F35]">{lg.action}</strong> • {lg.actorEmail} • {lg.entityType}/{lg.entityId}</span>
                                    <span className="text-[#858A80] text-[0.68rem]">{lg.createdAt ? new Date(lg.createdAt).toLocaleString() : '--'}</span>
                                </div>
                            ))}
                        </div>
                    </div>
                </div>
            )}

            {/* ================= 6. WHATSAPP PRO ALERTS ================= */}
            {activeSection === 'whatsapp' && (
                <WhatsAppAdminPanel isAr={isAr} onNotify={notify} />
            )}

            {/* ================= 7. CUSTOMIZE & NAV (WITH 600ms DEBOUNCE) ================= */}
            {activeSection === 'customize' && customForm && (
                <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
                    <form onSubmit={handleSaveCustomizations} className="lg:col-span-7 bg-white border border-[#E6E5DC] rounded-xl p-5 shadow-sm space-y-4 text-xs">
                        <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#173F35] pb-2 border-b border-[#F0EFEA]" data-search-anchor="customize">
                            Site Identity & Access Switches
                        </h3>
                        <div className="grid grid-cols-2 gap-3">
                            <div>
                                <label className="block font-bold mb-1">Site Name</label>
                                <input type="text" value={customForm.siteTitle || ''} onChange={(e) => queueCustomPatch({ siteTitle: e.target.value })} className="w-full p-2 rounded border border-[#D8D7CD]" />
                            </div>
                            <div>
                                <label className="block font-bold mb-1">Tagline</label>
                                <input type="text" value={customForm.siteTagline || ''} onChange={(e) => queueCustomPatch({ siteTagline: e.target.value })} className="w-full p-2 rounded border border-[#D8D7CD]" />
                            </div>
                        </div>
                        <div>
                            <label className="block font-bold mb-1">Announcement Banner Text</label>
                            <input type="text" value={customForm.bannerText || ''} onChange={(e) => queueCustomPatch({ bannerText: e.target.value })} className="w-full p-2 rounded border border-[#D8D7CD]" />
                        </div>
                        <div>
                            <label className="block font-bold mb-1">Cookie Consent Notice</label>
                            <textarea rows={2} value={customForm.cookieBannerText || ''} onChange={(e) => queueCustomPatch({ cookieBannerText: e.target.value })} className="w-full p-2 rounded border border-[#D8D7CD]" />
                        </div>
                        <div className="grid grid-cols-2 gap-3 pt-1">
                            {[
                                { k: 'bannerEnabled', label: 'Show Banner' },
                                { k: 'allowPublicSignup', label: 'Allow Public Registration' },
                                { k: 'enableCookieTracker', label: 'Enable Opt-In Analytics' },
                                { k: 'cookieBannerEnabled', label: 'Show Consent Popup' },
                                { k: 'maintenanceMode', label: 'Maintenance Notice' },
                                { k: 'enableAICopilot', label: 'AI Diagnostics (RAG)' },
                                { k: 'enableFieldVision', label: 'Field Vision (CV)' },
                                { k: 'enableLiveControls', label: 'Remote VFD Controls' },
                            ].map((opt) => (
                                <label key={opt.k} className="flex items-center gap-2 p-2.5 rounded bg-[#FAF9F5] border border-[#E6E5DC] cursor-pointer font-semibold">
                                    <input
                                        type="checkbox"
                                        checked={Boolean(customForm[opt.k])}
                                        onChange={(e) => queueCustomPatch({ [opt.k]: e.target.checked })}
                                        className="accent-[#173F35]"
                                    />
                                    <span>{opt.label}</span>
                                </label>
                            ))}
                            <label className="flex items-center gap-2 p-2.5 rounded bg-[#FAF9F5] border border-[#E6E5DC] cursor-pointer font-semibold col-span-2">
                                <input
                                    type="checkbox"
                                    checked={Boolean(customForm.customConfig?.requireLogin)}
                                    onChange={(e) =>
                                        queueCustomPatch({
                                            customConfig: { ...(customForm.customConfig || {}), requireLogin: e.target.checked },
                                        })
                                    }
                                    className="accent-[#173F35]"
                                />
                                <span>Force Login Before Viewing Dashboards</span>
                            </label>
                        </div>
                        <button type="submit" className="w-full py-2.5 rounded-lg bg-[#173F35] text-[#C7F36B] font-extrabold">
                            Publish Site Customizations Now
                        </button>
                    </form>

                    <div className="lg:col-span-5 bg-white border border-[#E6E5DC] rounded-xl p-5 shadow-sm space-y-3">
                        <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#173F35] pb-2 border-b border-[#F0EFEA]" data-search-anchor="nav-control">
                            Sidebar Navigation Control
                        </h3>
                        <div className="space-y-2 text-xs">
                            {navItems.map((item) => (
                                <div key={item.id} className="p-2.5 rounded-lg bg-[#FAF9F5] border border-[#E6E5DC] flex items-center justify-between">
                                    <div>
                                        <div className="font-bold text-[#173F35]">{item.titleEn}</div>
                                        <div className="text-[0.68rem] font-mono text-[#858A80]">{item.routePath} • {item.requiredRole}</div>
                                    </div>
                                    <button
                                        type="button"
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

            {/* ================= 8. LEGAL, PRIVACY & GA4 ================= */}
            {activeSection === 'legal' && customForm && (
                <LegalAnalyticsPanel customForm={customForm} isAr={isAr} onSaved={loadAll} onNotify={notify} />
            )}

            {/* ================= 9. HARDWARE & PURGE ================= */}
            {activeSection === 'hardware' && (
                <div className="space-y-6">
                    <div className="bg-white border border-[#E6E5DC] rounded-xl p-5 shadow-sm space-y-3">
                        <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#173F35]" data-search-anchor="hardware">
                            Connected ESP32 Field Gateways ({esp32Devices.length})
                        </h3>
                        {esp32Devices.length === 0 ? (
                            <div className="py-6 text-xs text-[#858A80] text-center">0 ESP32 packets received yet.</div>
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
                                    </div>
                                ))}
                            </div>
                        )}
                    </div>

                    {isFullAdmin && (
                        <div className="bg-white border border-[#F8B4B1] rounded-xl p-5 shadow-sm space-y-3">
                            <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#9E1F1A]">Database Zeroing & Purge</h3>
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
                                        type="button"
                                        onClick={() => handlePurge(p.scope)}
                                        className="px-3 py-1.5 rounded-lg bg-[#FDECEC] hover:bg-[#D94C45] hover:text-white text-[#9E1F1A] border border-[#F8B4B1] text-xs font-bold transition-colors"
                                    >
                                        {p.label}
                                    </button>
                                ))}
                            </div>
                        </div>
                    )}
                </div>
            )}

            {/* MODAL: VISITOR JOURNEY */}
            {selectedSession && (
                <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
                    <div className="bg-white rounded-2xl max-w-2xl w-full p-5 max-h-[85vh] overflow-y-auto space-y-4 shadow-2xl">
                        <div className="flex justify-between items-center pb-3 border-b border-[#E6E5DC]">
                            <div>
                                <div className="text-xs font-extrabold text-[#173F35]">Visitor Session Journey</div>
                                <div className="text-[0.68rem] font-mono text-[#858A80]">Cookie: {selectedSession.session?.cookieId} • Source: {selectedSession.session?.referrerSource}</div>
                            </div>
                            <button type="button" onClick={() => setSelectedSession(null)}><X size={18} /></button>
                        </div>
                        <div className="space-y-2">
                            {(selectedSession.events || []).map((ev) => (
                                <div key={ev.id} className="p-2.5 rounded border border-[#E6E5DC] flex justify-between items-center text-xs">
                                    <div>
                                        <span className="px-1.5 py-0.5 rounded bg-[#DCE7D8] text-[#173F35] font-mono font-bold text-[0.65rem] mr-2">{ev.eventType.toUpperCase()}</span>
                                        <span className="font-mono font-bold">{ev.pagePath}</span>
                                    </div>
                                    <div className="font-mono font-bold text-[#173F35]">{formatDuration(ev.durationSeconds)}</div>
                                </div>
                            ))}
                        </div>
                    </div>
                </div>
            )}

            {/* MODAL: CREATE ACCOUNT */}
            {showCreateUser && (
                <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
                    <div className="bg-white rounded-2xl max-w-md w-full p-6 space-y-4 shadow-2xl">
                        <div className="flex justify-between items-center pb-2 border-b border-[#E6E5DC]">
                            <h3 className="font-extrabold text-sm text-[#173F35]">Create New Account</h3>
                            <button type="button" onClick={() => setShowCreateUser(false)}><X size={18} /></button>
                        </div>
                        <form onSubmit={handleCreateUser} className="space-y-3 text-xs">
                            <input type="text" required placeholder="Full Name" value={newUserForm.fullName} onChange={(e) => setNewUserForm({ ...newUserForm, fullName: e.target.value })} className="w-full p-2 rounded border border-[#D8D7CD]" />
                            <input type="email" required placeholder="Email Address" value={newUserForm.email} onChange={(e) => setNewUserForm({ ...newUserForm, email: e.target.value })} className="w-full p-2 rounded border border-[#D8D7CD]" />
                            <input type="password" required minLength={8} placeholder="Initial Password (min 8 chars + number)" value={newUserForm.password} onChange={(e) => setNewUserForm({ ...newUserForm, password: e.target.value })} className="w-full p-2 rounded border border-[#D8D7CD]" />
                            <div className="grid grid-cols-2 gap-2">
                                <select value={newUserForm.role} onChange={(e) => setNewUserForm({ ...newUserForm, role: e.target.value })} className="w-full p-2 rounded border border-[#D8D7CD] bg-white font-mono">
                                    {ROLES.map((r) => <option key={r} value={r}>{r}</option>)}
                                </select>
                                <select value={newUserForm.planTier} onChange={(e) => setNewUserForm({ ...newUserForm, planTier: e.target.value })} className="w-full p-2 rounded border border-[#D8D7CD] bg-white font-mono">
                                    {PLANS.map((p) => <option key={p} value={p}>{p}</option>)}
                                </select>
                            </div>
                            <button type="submit" className="w-full py-2.5 rounded-lg bg-[#173F35] text-[#C7F36B] font-extrabold">Create Account</button>
                        </form>
                    </div>
                </div>
            )}

            {/* MODAL: EDIT USER & DELEGATED ADMIN SECTION RBAC */}
            {editingUser && (
                <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
                    <div className="bg-white rounded-2xl max-w-lg w-full p-6 space-y-4 shadow-2xl max-h-[90vh] overflow-y-auto">
                        <div className="flex justify-between items-center pb-2 border-b border-[#E6E5DC]">
                            <h3 className="font-extrabold text-sm text-[#173F35]">Edit Account: {editingUser.email}</h3>
                            <button type="button" onClick={() => setEditingUser(null)}><X size={18} /></button>
                        </div>
                        <form onSubmit={handleSaveUserEdit} className="space-y-3 text-xs">
                            <div className="grid grid-cols-2 gap-2">
                                <div>
                                    <label className="block font-bold mb-1">Full Name</label>
                                    <input type="text" value={editingUser.displayName || ''} onChange={(e) => setEditingUser({ ...editingUser, displayName: e.target.value })} className="w-full p-2 rounded border border-[#D8D7CD]" />
                                </div>
                                <div>
                                    <label className="block font-bold mb-1">Role</label>
                                    <select
                                        disabled={Boolean(editingUser.isOwner || editingUser.email === 'admin@agripulse.ai' || currentUser?.id === editingUser.id)}
                                        value={editingUser.role}
                                        onChange={(e) => setEditingUser({ ...editingUser, role: e.target.value })}
                                        className="w-full p-2 rounded border border-[#D8D7CD] bg-white font-mono disabled:opacity-60"
                                    >
                                        {ROLES.map((r) => <option key={r} value={r}>{r}</option>)}
                                    </select>
                                </div>
                            </div>

                            <div>
                                <div className="font-bold mb-1 flex items-center gap-1"><Lock size={12} /> <span>Delegated Admin Sections (Server RBAC)</span></div>
                                <div className="grid grid-cols-3 gap-1.5">
                                    {ALL_ADMIN_SECTIONS.map((sec) => {
                                        const curSecs = editingUser.permissions?.adminSections || [];
                                        const checked = curSecs.includes(sec);
                                        return (
                                            <label key={sec} className="flex items-center gap-1.5 p-1.5 rounded bg-[#FAF9F5] border border-[#E6E5DC] font-mono text-[0.65rem]">
                                                <input
                                                    type="checkbox"
                                                    checked={checked}
                                                    onChange={(e) => {
                                                        const nextSecs = e.target.checked
                                                            ? Array.from(new Set([...curSecs, sec]))
                                                            : curSecs.filter((x) => x !== sec);
                                                        setEditingUser({
                                                            ...editingUser,
                                                            permissions: {
                                                                ...(editingUser.permissions || {}),
                                                                adminSections: nextSecs,
                                                                canAccessAdmin: nextSecs.length > 0,
                                                            },
                                                        });
                                                    }}
                                                />
                                                <span>{sec}</span>
                                            </label>
                                        );
                                    })}
                                </div>
                            </div>

                            <input type="password" placeholder="Reset Password (min 8 chars + number, revokes sessions)" value={editingUser.newPassword || ''} onChange={(e) => setEditingUser({ ...editingUser, newPassword: e.target.value })} className="w-full p-2 rounded border border-[#D8D7CD]" />
                            <button type="submit" className="w-full py-2.5 rounded-lg bg-[#173F35] text-[#C7F36B] font-extrabold">Save User Changes</button>
                        </form>
                    </div>
                </div>
            )}
        </AdminShell>
    );
}
