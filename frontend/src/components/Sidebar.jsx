import React, { useState, useEffect } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import {
    LayoutDashboard,
    Activity,
    BrainCircuit,
    Sparkles,
    ScanEye,
    Layers,
    Wrench,
    BarChart3,
    Settings,
    Lock,
    LogOut,
    ChevronLeft,
    ChevronRight,
    Shield,
} from 'lucide-react';
import AgriPulseBrandMark from './AgriPulseBrandMark';
import { authService, pumpService } from '../services/api';
import { useSiteConfig } from '../context/SiteConfigContext';
import LanguageSwitcher from './LanguageSwitcher';
import { useTranslation } from 'react-i18next';
import './Sidebar.css';

const TELEMETRY_NAV_ITEMS = [
    { id: 'overview', key: 'overview', label: 'Overview', path: '/', icon: LayoutDashboard, badge: null },
    { id: 'operations', key: 'operations', label: 'Live Operations', path: '/operations', icon: Activity, badge: 'LIVE' },
    { id: 'predictive', key: 'predictive', label: 'Predictive Intelligence', path: '/predictive', icon: BrainCircuit, badge: 'RUL', isAlert: true },
    { id: 'diagnostics', key: 'diagnostics', label: 'AI Diagnostics', path: '/diagnostics', icon: Sparkles, badge: 'RAG' },
    { id: 'field-vision', key: 'fieldVision', label: 'Field Vision', path: '/field-vision', icon: ScanEye, badge: 'CV' },
];

const WORKFLOW_NAV_ITEMS = [
    { id: 'assets', key: 'assets', label: 'Pump Assets', path: '/assets', icon: Layers, badge: null },
    { id: 'maintenance', key: 'maintenance', label: 'Maintenance', path: '/maintenance', icon: Wrench, badge: null },
    { id: 'analytics', key: 'analytics', label: 'Analytics', path: '/analytics', icon: BarChart3, badge: null },
    { id: 'settings', key: 'settings', label: 'Settings', path: '/settings', icon: Settings, badge: null },
];

const Sidebar = ({ isCollapsed, onToggleCollapse }) => {
    const navigate = useNavigate();
    const location = useLocation();
    const { t } = useTranslation();
    const { customizations, navItems } = useSiteConfig();

    const user = authService.getCurrentUser();
    const isUserAdmin = authService.isAdmin(user);
    const [pumpCount, setPumpCount] = useState(0);

    useEffect(() => {
        pumpService.getPumps().then((res) => {
            if (Array.isArray(res?.data)) {
                setPumpCount(res.data.length);
            }
        }).catch(() => {});
    }, [location.pathname]);

    const applyNavConfig = (items) => {
        if (!Array.isArray(navItems) || navItems.length === 0) return items;
        return items
            .map((item) => {
                const match = navItems.find((n) => n.routePath === item.path);
                if (match && match.isVisible === false) return null;
                return match ? { ...item, label: match.titleEn || item.label } : item;
            })
            .filter(Boolean);
    };

    const telemetryItems = applyNavConfig(
        TELEMETRY_NAV_ITEMS.map((item) =>
            item.id === 'operations' ? { ...item, badge: pumpCount > 0 ? String(pumpCount) : '0' } : item
        )
    );

    const workflowBase = [...WORKFLOW_NAV_ITEMS];
    if (isUserAdmin) {
        workflowBase.push({
            id: 'admin',
            key: 'admin',
            label: 'Admin Dashboard',
            path: '/admin',
            icon: Shield,
            badge: 'ADMIN',
            isAlert: true,
        });
    } else if (!user) {
        workflowBase.push({
            id: 'login',
            key: 'login',
            label: 'Sign In',
            path: '/login',
            icon: Lock,
            badge: null,
        });
    }
    const workflowItems = applyNavConfig(workflowBase);

    const isActive = (path) => {
        if (path === '/') return location.pathname === '/' || location.pathname === '/overview';
        if (path === '/operations' && location.pathname.startsWith('/transactions')) return true;
        if (path === '/diagnostics' && (location.pathname.startsWith('/copilot') || location.pathname.startsWith('/copilots'))) return true;
        if (path === '/maintenance' && location.pathname.startsWith('/budgets-goals')) return true;
        if (path === '/assets' && location.pathname.startsWith('/pumps')) return true;
        return location.pathname.startsWith(path);
    };

    const renderNavSection = (items, sectionKey, defaultSectionTitle) => (
        <>
            <div className="agri-nav-section-title">
                {!isCollapsed && <span>{t(`agriPulse.nav.${sectionKey}`, defaultSectionTitle)}</span>}
            </div>
            {items.map((item) => {
                const active = isActive(item.path);
                const IconComponent = item.icon;
                const localizedLabel = t(`agriPulse.nav.${item.key}`, item.label);

                return (
                    <button
                        key={item.id}
                        type="button"
                        className={`agri-nav-item ${active ? 'active' : ''}`}
                        onClick={() => navigate(item.path)}
                        title={isCollapsed ? localizedLabel : undefined}
                    >
                        <span className="agri-nav-icon-wrapper">
                            <IconComponent size={18} className="agri-nav-icon" />
                        </span>

                        {!isCollapsed && (
                            <span className="agri-nav-label-container">
                                <span className="agri-nav-label">{localizedLabel}</span>
                                {item.badge && (
                                    <span className={`agri-nav-badge ${item.isAlert ? 'badge-alert' : ''}`}>
                                        {item.badge}
                                    </span>
                                )}
                            </span>
                        )}

                        {active && <span className="agri-active-bar" />}
                    </button>
                );
            })}
        </>
    );

    return (
        <aside className={`agri-sidebar ${isCollapsed ? 'collapsed' : ''}`}>
            <div className="agri-sidebar-header">
                <div className="cursor-pointer flex items-center gap-2.5" onClick={() => navigate('/')}>
                    <AgriPulseBrandMark
                        size={30}
                        showText={!isCollapsed}
                        textVariant="dark"
                        subtitle={customizations?.siteTagline || 'Living Intelligence'}
                    />
                </div>
                <button
                    type="button"
                    onClick={onToggleCollapse}
                    className="agri-sidebar-collapse-btn"
                    title={isCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
                >
                    {isCollapsed ? <ChevronRight size={14} /> : <ChevronLeft size={14} />}
                </button>
            </div>

            <nav className="agri-sidebar-nav">
                {renderNavSection(telemetryItems, 'telemetrySection', 'Telemetry & AI')}
                <div className="my-1 border-t border-[#E6E5DC]/50" />
                {renderNavSection(workflowItems, 'assetsSection', 'Assets & Workflows')}
            </nav>

            <div className="agri-sidebar-footer">
                {!isCollapsed && (
                    <div className="agri-user-plate">
                        <div className="agri-user-avatar">
                            {user ? (user.displayName || user.email || 'U').charAt(0).toUpperCase() : 'G'}
                        </div>
                        <div className="agri-user-info min-w-0">
                            <div className="agri-user-name truncate">
                                {user ? user.displayName || user.email : 'Guest Observer'}
                            </div>
                            <div className="agri-user-role truncate">
                                {user ? user.role : 'Read-Only Telemetry'}
                            </div>
                        </div>
                    </div>
                )}

                {!isCollapsed && (
                    <div className="mb-2">
                        <LanguageSwitcher />
                    </div>
                )}

                <div className={`agri-footer-controls ${isCollapsed ? 'collapsed' : ''}`}>
                    {user ? (
                        <button
                            type="button"
                            onClick={() => authService.logout()}
                            className="agri-footer-btn text-[#D94C45] hover:bg-[#FDECEC]"
                            title={t('agriPulse.nav.signOut', 'Sign Out')}
                        >
                            <LogOut size={16} />
                            {!isCollapsed && <span>{t('agriPulse.nav.signOut', 'Sign Out')}</span>}
                        </button>
                    ) : (
                        <button
                            type="button"
                            onClick={() => navigate('/login')}
                            className="agri-footer-btn text-[#173F35] hover:bg-[#DCE7D8]"
                            title="Sign In"
                        >
                            <Lock size={16} />
                            {!isCollapsed && <span>Sign In / Register</span>}
                        </button>
                    )}
                </div>
            </div>
        </aside>
    );
};

export default Sidebar;
