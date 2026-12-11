import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import adminService from '../services/api/adminService';

const DEFAULT_CUSTOMIZATIONS = {
    siteTitle: 'AgriPulse',
    siteTagline: 'Living Intelligence for Smart Irrigation',
    primaryColor: '#173F35',
    accentColor: '#C7F36B',
    bannerEnabled: false,
    bannerText: '',
    bannerType: 'INFO',
    maintenanceMode: false,
    allowPublicSignup: true,
    showDemoLogin: false,
    enableCookieTracker: true,
    cookieBannerEnabled: true,
    cookieBannerText: 'AgriPulse uses first-party cookies & analytics to secure sessions, measure engagement across pages, and optimize live telemetry.',
    enableAICopilot: true,
    enableFieldVision: true,
    enableWorkOrders: true,
    enableLiveControls: true,
    defaultLanguage: 'en',
    supportEmail: 'admin@agripulse.ai',
    footerText: 'AgriPulse Cyber-Physical Platform',
    customConfig: { requireLogin: false },
};

const SiteConfigContext = createContext({
    customizations: DEFAULT_CUSTOMIZATIONS,
    navItems: [],
    loadingConfig: true,
    refreshConfig: async () => {},
});

export function SiteConfigProvider({ children }) {
    const [customizations, setCustomizations] = useState(DEFAULT_CUSTOMIZATIONS);
    const [navItems, setNavItems] = useState([]);
    const [loadingConfig, setLoadingConfig] = useState(true);

    const refreshConfig = useCallback(async () => {
        try {
            const res = await adminService.getPublicConfig();
            if (res?.success && res?.data) {
                if (res.data.customizations && Object.keys(res.data.customizations).length > 0) {
                    setCustomizations((prev) => ({
                        ...prev,
                        ...res.data.customizations,
                        customConfig: {
                            ...prev.customConfig,
                            ...(res.data.customizations.customConfig || {}),
                        },
                    }));
                }
                if (Array.isArray(res.data.navItems)) {
                    setNavItems(res.data.navItems);
                }
            }
        } catch (e) {
            // Safe defaults
        } finally {
            setLoadingConfig(false);
        }
    }, []);

    useEffect(() => {
        refreshConfig();
    }, [refreshConfig]);

    return (
        <SiteConfigContext.Provider value={{ customizations, navItems, loadingConfig, refreshConfig }}>
            {children}
        </SiteConfigContext.Provider>
    );
}

export function useSiteConfig() {
    return useContext(SiteConfigContext);
}

export default SiteConfigContext;
