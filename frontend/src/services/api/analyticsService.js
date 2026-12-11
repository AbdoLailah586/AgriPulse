/**
 * AgriPulse First-Party Visitor, Cookie, Referrer & Page-Dwell Analytics Service
 */

import { API_BASE_URL } from './config';

const VISITOR_COOKIE_NAME = 'agripulse_vid';
const CONSENT_STORAGE_KEY = 'agripulse_cookie_consent';
const SESSION_STORAGE_KEY = 'agripulse_session_meta';

function generateUuid() {
    if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
        return crypto.randomUUID();
    }
    return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (c) => {
        const r = (Math.random() * 16) | 0;
        const v = c === 'x' ? r : (r & 0x3) | 0x8;
        return v.toString(16);
    });
}

function readAllCookiesObject() {
    const out = {};
    if (typeof document === 'undefined' || !document.cookie) return out;
    for (const part of document.cookie.split(';')) {
        const idx = part.indexOf('=');
        if (idx > 0) {
            const k = part.slice(0, idx).trim();
            const v = part.slice(idx + 1).trim();
            try {
                out[k] = decodeURIComponent(v);
            } catch {
                out[k] = v;
            }
        }
    }
    return out;
}

function readCookie(name) {
    return readAllCookiesObject()[name] || '';
}

function writeCookie(name, value, days = 365) {
    if (typeof document === 'undefined') return;
    const expires = new Date(Date.now() + days * 86400 * 1000).toUTCString();
    const secure = typeof window !== 'undefined' && window.location.protocol === 'https:' ? '; Secure' : '';
    document.cookie = `${name}=${encodeURIComponent(value)}; expires=${expires}; path=/; SameSite=Lax${secure}`;
}

export function getOrCreateVisitorCookieId() {
    let vid = readCookie(VISITOR_COOKIE_NAME);
    if (!vid) {
        try {
            vid = localStorage.getItem(VISITOR_COOKIE_NAME) || '';
        } catch (e) {}
    }
    if (!vid) {
        vid = `vid_${generateUuid()}`;
    }
    writeCookie(VISITOR_COOKIE_NAME, vid, 365);
    try {
        localStorage.setItem(VISITOR_COOKIE_NAME, vid);
    } catch (e) {}
    return vid;
}

export function getOrCreateSessionMeta() {
    if (typeof window === 'undefined') {
        return { sessionId: generateUuid(), referrer: '', landingUrl: '' };
    }
    try {
        const raw = sessionStorage.getItem(SESSION_STORAGE_KEY);
        if (raw) return JSON.parse(raw);
    } catch (e) {}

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
    } catch (e) {}
    return meta;
}

function saveServerSessionId(sid) {
    if (!sid || typeof window === 'undefined') return;
    try {
        const cur = getOrCreateSessionMeta();
        if (cur.sessionId !== sid) {
            cur.sessionId = sid;
            sessionStorage.setItem(SESSION_STORAGE_KEY, JSON.stringify(cur));
        }
    } catch (e) {}
}

export function getCookieConsent() {
    try {
        return localStorage.getItem(CONSENT_STORAGE_KEY) || readCookie(CONSENT_STORAGE_KEY) || 'PENDING';
    } catch (e) {
        return 'PENDING';
    }
}

export function setCookieConsent(status) {
    const val = status === 'ACCEPTED' ? 'ACCEPTED' : 'ESSENTIAL_ONLY';
    try {
        localStorage.setItem(CONSENT_STORAGE_KEY, val);
    } catch (e) {}
    writeCookie(CONSENT_STORAGE_KEY, val, 365);
    return val;
}

function sendAnalyticsPayload(payload, useBeacon = false) {
    const endpoint = `${API_BASE_URL}/analytics/track`;
    const body = JSON.stringify(payload);
    if (useBeacon && typeof navigator !== 'undefined' && typeof navigator.sendBeacon === 'function') {
        try {
            const blob = new Blob([body], { type: 'application/json' });
            if (navigator.sendBeacon(endpoint, blob)) return;
        } catch (e) {}
    }

    const headers = { 'Content-Type': 'application/json' };
    try {
        const token = localStorage.getItem('token');
        if (token) headers.Authorization = `Bearer ${token}`;
    } catch (e) {}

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
    } catch (e) {}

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
        cookie_consent: getCookieConsent().toLowerCase(),
        cookies: readAllCookiesObject(),
    };
}

export const analyticsService = {
    getVisitorCookieId: getOrCreateVisitorCookieId,
    getCookieConsent,
    setCookieConsent,

    trackPageView: (pagePath, pageTitle = '') => {
        sendAnalyticsPayload({
            ...buildBaseEnvelope(),
            event_type: 'pageview',
            page_path: pagePath || '/',
            page_title: pageTitle || (typeof document !== 'undefined' ? document.title : ''),
            duration_seconds: 0,
        });
    },

    trackPageLeave: (pagePath, pageTitle, durationSeconds, useBeacon = false) => {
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
