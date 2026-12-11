import React, { useEffect, useRef, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { Cookie, ShieldCheck, X } from 'lucide-react';
import analyticsService from '../services/api/analyticsService';
import { useSiteConfig } from '../context/SiteConfigContext';

/**
 * First-party cookie, acquisition source, and page-dwell time tracker.
 * Runs for ALL visitors (anonymous guests and authenticated users) across every route.
 */
export default function VisitorTracker() {
    const location = useLocation();
    const { customizations } = useSiteConfig();

    const activeRouteRef = useRef({
        path: location.pathname,
        title: typeof document !== 'undefined' ? document.title : 'AgriPulse',
        enteredAt: Date.now(),
    });

    const [consentState, setConsentState] = useState(() => analyticsService.getCookieConsent());

    const trackingEnabled = customizations?.enableCookieTracker !== false;
    const showBanner = trackingEnabled && customizations?.cookieBannerEnabled !== false && consentState === 'PENDING';

    useEffect(() => {
        if (!trackingEnabled) return;

        // Flush previous route dwell time if route actually changed
        const prev = activeRouteRef.current;
        const currentFullPath = `${location.pathname}${location.search || ''}`;

        if (prev.path && prev.path !== currentFullPath) {
            const elapsedSec = (Date.now() - prev.enteredAt) / 1000;
            analyticsService.trackPageLeave(prev.path, prev.title, elapsedSec, false);
        }

        // Start timing new route and record page_view immediately
        const pageTitle = (typeof document !== 'undefined' && document.title) || currentFullPath;
        activeRouteRef.current = {
            path: currentFullPath,
            title: pageTitle,
            enteredAt: Date.now(),
        };
        analyticsService.trackPageView(currentFullPath, pageTitle);
    }, [location.pathname, location.search, trackingEnabled]);

    useEffect(() => {
        if (!trackingEnabled) return;

        const handleVisibilityOrUnload = () => {
            const cur = activeRouteRef.current;
            if (!cur) return;
            const elapsedSec = (Date.now() - cur.enteredAt) / 1000;
            if (elapsedSec >= 0.5) {
                analyticsService.trackPageLeave(cur.path, cur.title, elapsedSec, true);
                activeRouteRef.current.enteredAt = Date.now();
            }
        };

        const onVisibility = () => {
            if (document.visibilityState === 'hidden') {
                handleVisibilityOrUnload();
            } else {
                activeRouteRef.current.enteredAt = Date.now();
            }
        };

        window.addEventListener('pagehide', handleVisibilityOrUnload);
        window.addEventListener('beforeunload', handleVisibilityOrUnload);
        document.addEventListener('visibilitychange', onVisibility);

        return () => {
            window.removeEventListener('pagehide', handleVisibilityOrUnload);
            window.removeEventListener('beforeunload', handleVisibilityOrUnload);
            document.removeEventListener('visibilitychange', onVisibility);
        };
    }, [trackingEnabled]);

    const handleChoice = (choice) => {
        const next = analyticsService.setCookieConsent(choice);
        setConsentState(next);
        analyticsService.trackAction(`cookie_consent_${choice.toLowerCase()}`, location.pathname, { choice: next });
    };

    if (!showBanner) return null;

    return (
        <div className="fixed bottom-16 md:bottom-4 right-3 left-3 md:left-auto md:max-w-md z-50 animate-fadeIn">
            <div className="bg-[#102D27] text-white border border-[#2B6658] rounded-2xl shadow-2xl p-4">
                <div className="flex items-start gap-3">
                    <div className="w-9 h-9 rounded-xl bg-[#1C4B40] text-[#C7F36B] flex items-center justify-center shrink-0 mt-0.5">
                        <Cookie size={18} />
                    </div>
                    <div className="flex-1 min-w-0">
                        <div className="flex items-center justify-between gap-2">
                            <span className="text-xs font-extrabold text-[#C7F36B] tracking-tight flex items-center gap-1.5">
                                <ShieldCheck size={13} />
                                First-Party Telemetry & Cookies
                            </span>
                            <button
                                type="button"
                                onClick={() => handleChoice('ESSENTIAL_ONLY')}
                                className="text-[#A0ABA4] hover:text-white p-0.5"
                                aria-label="Dismiss cookie notice"
                            >
                                <X size={14} />
                            </button>
                        </div>
                        <p className="text-[0.72rem] text-[#DCE7D8] leading-relaxed mt-1">
                            {customizations?.cookieBannerText ||
                                'We use first-party session cookies & anonymous page telemetry to monitor system reliability, diagnose faults, and understand visitor journeys.'}
                        </p>
                        <div className="flex items-center gap-2 mt-3">
                            <button
                                type="button"
                                onClick={() => handleChoice('ACCEPTED')}
                                className="px-3 py-1.5 rounded-lg bg-[#C7F36B] hover:bg-[#B5E655] text-[#102D27] text-xs font-extrabold transition-colors"
                            >
                                Accept All Cookies
                            </button>
                            <button
                                type="button"
                                onClick={() => handleChoice('ESSENTIAL_ONLY')}
                                className="px-3 py-1.5 rounded-lg bg-[#1C4B40] hover:bg-[#255F52] text-[#DCE7D8] text-xs font-semibold transition-colors"
                            >
                                Essential Only
                            </button>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    );
}
