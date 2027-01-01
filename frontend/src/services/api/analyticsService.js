/**
 * AgriPulse First-Party Visitor, Referrer & Page-Dwell Analytics Service (Strict Explicit Opt-In)
 * Non-essential cookies and analytics telemetry remain disabled until the user explicitly chooses "Accept All Cookies".
 */

import { API_BASE_URL } from './config';

const VISITOR_COOKIE_NAME = 'agripulse_vid';
const CONSENT_STORAGE_KEY = 'agripulse_cookie_consent';
const SESSION_STORAGE_KEY = 'agripulse_session_meta';

function generateUuid() {
    if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
        return crypto.randomUUID();
    }
    const bytes = new Uint8Array(16);
    if (typeof crypto !== 'undefined' && typeof crypto.getRandomValues === 'function') {
        crypto.getRandomValues(bytes);
    }
    bytes[6] = (bytes[6] & 0x0f) | 0x40;
    bytes[8] = (bytes[8] & 0x3f) | 0x80;
    const hex = Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('');
    return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
}

function readCookie(name) {
    if (typeof document === 'undefined' || !document.cookie) return '';
    for (const part of document.cookie.split(';')) {
        const idx = part.indexOf('=');
        if (idx > 0 && part.slice(0, idx).trim() === name) {
            try {
                return decodeURIComponent(part.slice(idx + 1).trim());
            } catch {
                return part.slice(idx + 1).trim();
            }
        }
    }
    return '';
}

function writeCookie(name, value, days = 365) {
    if (typeof document === 'undefined') return;
    const expires = new Date(Date.now() + days * 86400 * 1000).toUTCString();
    const secure = typeof window !== 'undefined' && window.location.protocol === 'https:' ? '; Secure' : '';
    document.cookie = `${name}=${encodeURIComponent(value)}; expires=${expires}; path=/; SameSite=Lax${secure}`;
}

function deleteCookie(name) {
    if (typeof document === 'undefined') return;
    document.cookie = `${name}=; expires=Thu, 01 Jan 1970 00:00:00 UTC; path=/; SameSite=Lax`;
}

export function getCookieConsent() {
    try {
        return localStorage.getItem(CONSENT_STORAGE_KEY) || readCookie(CONSENT_STORAGE_KEY) || 'PENDING';
    } catch {
        return 'PENDING';
    }
}

export function hasAnalyticsConsent() {
    return getCookieConsent() === 'ACCEPTED';
}

export function setCookieConsent(status) {
    const val = status === 'ACCEPTED' ? 'ACCEPTED' : 'ESSENTIAL_ONLY';
    try {
        localStorage.setItem(CONSENT_STORAGE_KEY, val);
    } catch {}
    writeCookie(CONSENT_STORAGE_KEY, val, 365);

    if (val !== 'ACCEPTED') {
        // Purge non-essential tracking cookie when rejected
        deleteCookie(VISITOR_COOKIE_NAME);
        try {
            localStorage.removeItem(VISITOR_COOKIE_NAME);
            sessionStorage.removeItem(SESSION_STORAGE_KEY);
        } catch {}
    }
    return val;
}

export function getOrCreateVisitorCookieId() {
    if (!hasAnalyticsConsent()) return '';
    let vid = readCookie(VISITOR_COOKIE_NAME);
    if (!vid) {
        try {
            vid = localStorage.getItem(VISITOR_COOKIE_NAME) || '';
        } catch {}
    }
    if (!vid) {
        vid = `vid_${generateUuid()}`;
    }
    writeCookie(VISITOR_COOKIE_NAME, vid, 180);
    try {
        localStorage.setItem(VISITOR_COOKIE_NAME, vid);
    } catch {}
    return vid;
}

export function getOrCreateSessionMeta() {
    if (typeof window === 'undefined' || !hasAnalyticsConsent()) {
        return { sessionId: '', referrer: '', landingUrl: '' };
    }
    try {
        const raw = sessionStorage.getItem(SESSION_STORAGE_KEY);
        if (raw) return JSON.parse(raw);
    } catch {}

    const urlParams = new URLSearchParams(window.location.search || '');
    const meta = {
        sessionId: generateUuid(),
        referrer: document.referrer || '',
        landingUrl: window.location.href || '',
        utm_source: urlParams.get('utm_source') || null,
        utm_medium: urlParams.get('utm_medium') || null,
        utm_campaign: urlParams.get('utm_campaign') || null,
        utm_term: urlParams.get('utm_term') || null,
        utm_content: urlParams.get('utm_content') || null,
    };
    try {
        sessionStorage.setItem(SESSION_STORAGE_KEY, JSON.stringify(meta));
    } catch {}
    return meta;
}

function saveServerSessionId(sid) {
    if (!sid || typeof window === 'undefined' || !hasAnalyticsConsent()) return;
    try {
        const cur = getOrCreateSessionMeta();
        if (cur.sessionId !== sid) {
            cur.sessionId = sid;
            sessionStorage.setItem(SESSION_STORAGE_KEY, JSON.stringify(cur));
        }
    } catch {}
}

function sendAnalyticsPayload(payload, useBeacon = false) {
    if (!hasAnalyticsConsent()) return;
    const endpoint = `${API_BASE_URL}/analytics/track`;
    const body = JSON.stringify(payload);
    if (useBeacon && typeof navigator !== 'undefined' && typeof navigator.sendBeacon === 'function') {
        try {
            const blob = new Blob([body], { type: 'application/json' });
            if (navigator.sendBeacon(endpoint, blob)) return;
        } catch {}
    }

    const headers = { 'Content-Type': 'application/json' };
    try {
        const token = localStorage.getItem('token');
        if (token) headers.Authorization = `Bearer ${token}`;
    } catch {}

    if (typeof fetch === 'function') {
        fetch(endpoint, { method: 'POST', headers, body, keepalive: true })
            .then((r) => (r.ok ? r.json() : null))
            .then((json) => {
                if (json?.data?.session_id) saveServerSessionId(json.data.session_id);
            })
            .catch(() => {});
    }
}

function buildBaseEnvelope() {
    const vid = getOrCreateVisitorCookieId();
    const sMeta = getOrCreateSessionMeta();
    let userId = null;
    try {
        const u = JSON.parse(localStorage.getItem('user') || 'null');
        userId = u?.id || null;
    } catch {}

    return {
        visitor_cookie_id: vid,
        session_id: sMeta.sessionId,
        user_id: userId,
        referrer: sMeta.referrer,
        landing_url: sMeta.landingUrl,
        utm_source: sMeta.utm_source,
        utm_medium: sMeta.utm_medium,
        utm_campaign: sMeta.utm_campaign,
        utm_term: sMeta.utm_term,
        utm_content: sMeta.utm_content,
        screen_resolution: typeof window !== 'undefined' && window.screen ? `${window.screen.width}x${window.screen.height}` : '',
        language: typeof navigator !== 'undefined' ? navigator.language : '',
        timezone: typeof Intl !== 'undefined' ? Intl.DateTimeFormat().resolvedOptions().timeZone : '',
        cookie_consent: 'accepted',
        cookies: vid ? { agripulse_vid: vid } : {},
    };
}

export const analyticsService = {
    getVisitorCookieId: getOrCreateVisitorCookieId,
    getCookieConsent,
    hasAnalyticsConsent,
    setCookieConsent,

    trackPageView: (pagePath, pageTitle = '') => {
        if (!hasAnalyticsConsent()) return;
        sendAnalyticsPayload({
            ...buildBaseEnvelope(),
            event_type: 'pageview',
            page_path: pagePath || '/',
            page_title: pageTitle || (typeof document !== 'undefined' ? document.title : ''),
            duration_seconds: 0,
        });
    },

    trackPageLeave: (pagePath, pageTitle, durationSeconds, useBeacon = false) => {
        if (!hasAnalyticsConsent()) return;
        const cleanDuration = Math.max(1, Math.round(Number(durationSeconds) || 0));
        sendAnalyticsPayload(
            {
                ...buildBaseEnvelope(),
                event_type: 'leave',
                page_path: pagePath || '/',
                page_title: pageTitle || '',
                duration_seconds: cleanDuration,
            },
            useBeacon
        );
    },

    trackAction: (actionName, pagePath = '/', actionMeta = {}) => {
        if (!hasAnalyticsConsent()) return;
        sendAnalyticsPayload({
            ...buildBaseEnvelope(),
            event_type: 'action',
            page_path: pagePath || (typeof window !== 'undefined' ? window.location.pathname : '/'),
            page_title: typeof document !== 'undefined' ? document.title : '',
            action_name: actionName,
            action_meta: actionMeta,
        });
    },
};

export default analyticsService;
