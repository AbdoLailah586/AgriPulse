import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
    Shield, Users, Cookie, DollarSign, Sliders, Cpu,
    Lock, MessageCircle, Scale, Search, Moon, Sun, Languages, RefreshCw
} from 'lucide-react';
import { filterAdminSearchIndex } from './adminSearchIndex';

const ADMIN_DARK_KEY = 'agripulse_admin_dark_v1';
const ADMIN_LANG_KEY = 'agripulse_admin_lang_v1';

export const ADMIN_SECTION_GROUPS = [
    {
        groupAr: 'الإدارة والتشغيل',
        groupEn: 'Management',
        items: [
            { key: 'overview', labelAr: 'نظرة عامة', labelEn: 'Overview & Sources', icon: Shield },
            { key: 'hardware', labelAr: 'الهاردوير وتنقية البيانات', labelEn: 'ESP32 Rigs & Purge', icon: Cpu },
        ],
    },
    {
        groupAr: 'المستخدمون والزوار',
        groupEn: 'Users & Visitors',
        items: [
            { key: 'visitors', labelAr: 'الكوكيز والزوار', labelEn: 'Cookies & Visitors', icon: Cookie },
            { key: 'users', labelAr: 'الحسابات والصلاحيات', labelEn: 'Accounts & RBAC', icon: Users },
            { key: 'billing', labelAr: 'الاشتراكات والمدفوعات', labelEn: 'Billing & MRR', icon: DollarSign },
        ],
    },
    {
        groupAr: 'الأمان والاتصالات',
        groupEn: 'Security & Comms',
        items: [
            { key: 'security', labelAr: 'الأمان و2FA والبلاغات', labelEn: 'Security, 2FA & Alerts', icon: Lock },
            { key: 'whatsapp', labelAr: 'إشعارات واتساب برو', labelEn: 'WhatsApp Pro Alerts', icon: MessageCircle },
        ],
    },
    {
        groupAr: 'الإعدادات والقانون',
        groupEn: 'Settings & Compliance',
        items: [
            { key: 'customize', labelAr: 'تخصيص الموقع والقوائم', labelEn: 'Site & Nav Config', icon: Sliders },
            { key: 'legal', labelAr: 'الخصوصية والقانون وGA4', labelEn: 'Legal, Privacy & GA4', icon: Scale },
        ],
    },
];

export default function AdminShell({
    activeSection,
    onSelectSection,
    visibleSections = [],
    onRefresh,
    loading = false,
    lang: controlledLang,
    onToggleLang,
    children,
}) {
    const [darkMode, setDarkMode] = useState(() => {
        try {
            return localStorage.getItem(ADMIN_DARK_KEY) === '1';
        } catch {
            return false;
        }
    });
    const [localLang, setLocalLang] = useState(() => {
        try {
            return localStorage.getItem(ADMIN_LANG_KEY) || 'ar';
        } catch {
            return 'ar';
        }
    });
    const lang = controlledLang || localLang;
    const isAr = lang === 'ar';

    const [searchQuery, setSearchQuery] = useState('');
    const [searchFocused, setSearchFocused] = useState(false);
    const searchTimerRef = useRef(null);

    useEffect(() => {
        try {
            localStorage.setItem(ADMIN_DARK_KEY, darkMode ? '1' : '0');
        } catch {}
    }, [darkMode]);

    const toggleLang = () => {
        const next = isAr ? 'en' : 'ar';
        setLocalLang(next);
        try {
            localStorage.setItem(ADMIN_LANG_KEY, next);
        } catch {}
        if (onToggleLang) onToggleLang(next);
    };

    const allowedSet = useMemo(() => new Set(visibleSections), [visibleSections]);
    const searchHits = useMemo(
        () => filterAdminSearchIndex(searchQuery, visibleSections),
        [searchQuery, visibleSections]
    );

    const scrollToMatch = (matchText) => {
        if (!matchText || typeof document === 'undefined') return;
        let attempts = 0;
        const maxAttempts = 14;
        const tryFind = () => {
            attempts += 1;
            const candidates = Array.from(
                document.querySelectorAll('[data-search-anchor], h1, h2, h3, h4, label')
            );
            const found = candidates.find((el) =>
                (el.textContent || '').toLowerCase().includes(matchText.toLowerCase())
            );
            if (found) {
                found.scrollIntoView({ behavior: 'smooth', block: 'center' });
                found.classList.add('ring-2', 'ring-amber-400', 'ring-offset-2', 'rounded-md');
                setTimeout(() => {
                    found.classList.remove('ring-2', 'ring-amber-400', 'ring-offset-2');
                }, 2600);
                return;
            }
            if (attempts < maxAttempts) {
                searchTimerRef.current = setTimeout(tryFind, 160);
            }
        };
        if (searchTimerRef.current) clearTimeout(searchTimerRef.current);
        searchTimerRef.current = setTimeout(tryFind, 90);
    };

    useEffect(() => () => {
        if (searchTimerRef.current) clearTimeout(searchTimerRef.current);
    }, []);

    const handlePickSearchHit = (hit) => {
        setSearchQuery('');
        setSearchFocused(false);
        onSelectSection(hit.section);
        scrollToMatch(hit.matchText || hit.labelEn);
    };

    return (
        <div
            dir={isAr ? 'rtl' : 'ltr'}
            className={`max-w-7xl mx-auto rounded-2xl transition-colors ${
                darkMode ? 'agri-admin-dark-shell p-3 sm:p-4' : ''
            }`}
        >
            {/* Shell Header Bar */}
            <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 border-b border-[#E6E5DC] pb-4 mb-5">
                <div>
                    <div className="flex flex-wrap items-center gap-2 mb-1">
                        <span className="text-[0.68rem] font-mono tracking-widest uppercase font-extrabold px-2 py-0.5 rounded bg-[#102D27] text-[#C7F36B]">
                            {isAr ? 'مركز إدارة المنصة والأمان' : 'ADMIN CONTROL CENTER'}
                        </span>
                        <span className="text-[0.68rem] font-mono px-2 py-0.5 rounded bg-[#DCE7D8] text-[#173F35] font-bold">
                            RBAC & 2FA ENFORCED
                        </span>
                    </div>
                    <h1 className="text-2xl md:text-3xl font-extrabold text-[#173F35] tracking-tight">
                        {isAr ? 'لوحة الإدارة الشاملة — AgriPulse' : 'Platform Administration'}
                    </h1>
                </div>

                {/* Normalized Search + Controls */}
                <div className="flex flex-wrap items-center gap-2">
                    <div className="relative w-full sm:w-72">
                        <Search size={14} className={`absolute top-2.5 ${isAr ? 'right-3' : 'left-3'} text-[#858A80]`} />
                        <input
                            type="search"
                            value={searchQuery}
                            onChange={(e) => setSearchQuery(e.target.value)}
                            onFocus={() => setSearchFocused(true)}
                            onBlur={() => setTimeout(() => setSearchFocused(false), 180)}
                            placeholder={isAr ? 'ابحث في كل الإعدادات والأقسام...' : 'Search settings & sections...'}
                            aria-label={isAr ? 'بحث شامل في لوحة الإدارة' : 'Search admin sections and settings'}
                            className={`w-full ${isAr ? 'pr-9 pl-3' : 'pl-9 pr-3'} py-2 rounded-xl border border-[#D8D7CD] bg-white text-xs`}
                        />
                        {searchFocused && searchHits.length > 0 && (
                            <div className="absolute z-40 mt-1 w-full bg-white border border-[#D8D7CD] rounded-xl shadow-xl overflow-hidden">
                                {searchHits.map((hit) => (
                                    <button
                                        key={hit.id}
                                        type="button"
                                        onMouseDown={() => handlePickSearchHit(hit)}
                                        className="w-full text-start px-3 py-2 text-xs hover:bg-[#FAF9F5] border-b last:border-0 border-[#F0EFEA] flex flex-col"
                                    >
                                        <span className="font-bold text-[#173F35]">{isAr ? hit.labelAr : hit.labelEn}</span>
                                        <span className="text-[0.65rem] text-[#858A80] font-mono uppercase">{hit.section}</span>
                                    </button>
                                ))}
                            </div>
                        )}
                    </div>

                    <button
                        type="button"
                        onClick={() => setDarkMode((d) => !d)}
                        title={isAr ? 'تبديل الوضع المريح للعين' : 'Toggle eye-comfort dark mode'}
                        className="px-3 py-2 rounded-xl border border-[#D8D7CD] bg-white text-xs font-bold text-[#173F35] flex items-center gap-1.5"
                    >
                        {darkMode ? <Sun size={14} /> : <Moon size={14} />}
                        <span>{isAr ? (darkMode ? 'نهاري' : 'داكن') : (darkMode ? 'Light' : 'Dark')}</span>
                    </button>

                    <button
                        type="button"
                        onClick={toggleLang}
                        className="px-3 py-2 rounded-xl border border-[#D8D7CD] bg-white text-xs font-bold text-[#173F35] flex items-center gap-1.5"
                    >
                        <Languages size={14} />
                        <span>{isAr ? 'EN' : 'عربي'}</span>
                    </button>

                    <button
                        type="button"
                        onClick={onRefresh}
                        className="px-3 py-2 rounded-xl border border-[#D8D7CD] bg-white text-xs font-bold text-[#173F35] flex items-center gap-1.5"
                    >
                        <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
                        <span>{isAr ? 'تحديث' : 'Sync'}</span>
                    </button>
                </div>
            </div>

            {/* Grouped Responsive Layout */}
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
                <aside className="lg:col-span-3 space-y-4 bg-white border border-[#E6E5DC] rounded-2xl p-3 shadow-sm">
                    {ADMIN_SECTION_GROUPS.map((grp) => {
                        const visibleItems = grp.items.filter((i) => allowedSet.has(i.key));
                        if (!visibleItems.length) return null;
                        return (
                            <div key={grp.groupEn} className="space-y-1">
                                <div className="px-2.5 pt-1 text-[0.65rem] font-extrabold uppercase tracking-wider text-[#858A80]">
                                    {isAr ? grp.groupAr : grp.groupEn}
                                </div>
                                {visibleItems.map((item) => {
                                    const Icon = item.icon;
                                    const active = activeSection === item.key;
                                    return (
                                        <button
                                            key={item.key}
                                            type="button"
                                            onClick={() => onSelectSection(item.key)}
                                            className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-bold transition-all ${
                                                active
                                                    ? 'bg-[#173F35] text-[#C7F36B] shadow-xs'
                                                    : 'text-[#252B28] hover:bg-[#FAF9F5]'
                                            }`}
                                        >
                                            <Icon size={15} />
                                            <span>{isAr ? item.labelAr : item.labelEn}</span>
                                        </button>
                                    );
                                })}
                            </div>
                        );
                    })}
                </aside>

                <section className="lg:col-span-9 space-y-5 min-w-0">
                    {children}
                </section>
            </div>
        </div>
    );
}
