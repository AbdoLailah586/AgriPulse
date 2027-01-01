/**
 * AgriPulse Client Crash, Stale-Chunk & Slow-Page Watchdog.
 * Suppresses background-tab and phone-lock LCP false positives, bounds per-session volume,
 * and sends minimal sanitized diagnostics (zero PII/tokens).
 */

const CHUNK_RELOAD_KEY = 'agripulse_chunk_reload_v1';
const MAX_REPORTS_PER_PAGE = 5;
let reportCount = 0;

function resolveClientErrorEndpoint() {
    const base =
        (typeof import.meta !== 'undefined' && import.meta.env?.VITE_API_BASE_URL) ||
        'https://agripulse-production-b71c44e1.up.railway.app/api/v1';
    return `${String(base).replace(/\/+$/, '')}/security/client-error`;
}

export function isStaleChunkLoadError(message = '') {
    const msg = String(message || '').toLowerCase();
    return (
        msg.includes('failed to fetch dynamically imported module') ||
        msg.includes('importing a module script failed') ||
        msg.includes('error loading dynamically imported module') ||
        msg.includes('chunkloaderror') ||
        msg.includes('loading chunk')
    );
}

export function tryReloadForStaleChunk() {
    if (typeof window === 'undefined' || typeof sessionStorage === 'undefined') return false;
    try {
        const lastAttempt = Number(sessionStorage.getItem(CHUNK_RELOAD_KEY) || '0');
        if (lastAttempt && Date.now() - lastAttempt < 20_000) {
            return false; // Prevent reload loop
        }
        sessionStorage.setItem(CHUNK_RELOAD_KEY, String(Date.now()));
        window.location.reload();
        return true;
    } catch {
        return false;
    }
}

function sendWatchdogBeacon(payload) {
    if (reportCount >= MAX_REPORTS_PER_PAGE) return;
    reportCount += 1;
    const url = resolveClientErrorEndpoint();
    const body = JSON.stringify({
        kind: payload.kind || 'error',
        path: String(payload.path || '/').split('?')[0].slice(0, 160),
        message: String(payload.message || '').slice(0, 220),
        lcpMs: typeof payload.lcpMs === 'number' ? Math.round(payload.lcpMs) : undefined,
        isHidden: Boolean(payload.isHidden),
    });

    if (typeof navigator !== 'undefined' && typeof navigator.sendBeacon === 'function') {
        try {
            const blob = new Blob([body], { type: 'application/json' });
            if (navigator.sendBeacon(url, blob)) return;
        } catch {
            // Fall through to fetch
        }
    }
    if (typeof fetch === 'function') {
        fetch(url, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body,
            keepalive: true,
        }).catch(() => {});
    }
}

export function reportBoundaryCrash(error, componentStack = '') {
    const isHidden = typeof document !== 'undefined' && document.visibilityState !== 'visible';
    sendWatchdogBeacon({
        kind: 'error',
        path: typeof window !== 'undefined' ? window.location.pathname : '/',
        message: `${error?.name || 'Error'}: ${error?.message || 'UI render failure'}`,
        isHidden,
    });
}

export function installClientWatchdog() {
    if (typeof window === 'undefined' || window.__agripulseWatchdogInstalled) return;
    window.__agripulseWatchdogInstalled = true;

    let pageWasHidden = typeof document !== 'undefined' && document.visibilityState !== 'visible';
    const onVisibilityChange = () => {
        if (document.visibilityState !== 'visible') {
            pageWasHidden = true;
        }
    };
    document.addEventListener('visibilitychange', onVisibilityChange);

    window.addEventListener('error', (event) => {
        const msg = String(event?.message || event?.error?.message || '');
        if (!msg) return;
        if (isStaleChunkLoadError(msg) && tryReloadForStaleChunk()) return;
        if (/ResizeObserver loop/i.test(msg)) return;
        sendWatchdogBeacon({
            kind: 'error',
            path: window.location.pathname,
            message: msg,
            isHidden: document.visibilityState !== 'visible',
        });
    });

    window.addEventListener('unhandledrejection', (event) => {
        const reason = event?.reason;
        const msg = String(reason?.message || reason || '');
        if (!msg) return;
        if (isStaleChunkLoadError(msg) && tryReloadForStaleChunk()) return;
        // Ignore user navigation cancellations or aborted polls
        if (/AbortError|cancelled|Network Error/i.test(msg)) return;
        sendWatchdogBeacon({
            kind: 'rejection',
            path: window.location.pathname,
            message: msg,
            isHidden: document.visibilityState !== 'visible',
        });
    });

    if (typeof PerformanceObserver !== 'undefined') {
        try {
            let latestLcp = 0;
            const po = new PerformanceObserver((list) => {
                for (const entry of list.getEntries()) {
                    if (document.visibilityState !== 'visible' || pageWasHidden) continue;
                    latestLcp = Math.max(latestLcp, Number(entry.startTime || 0));
                }
            });
            po.observe({ type: 'largest-contentful-paint', buffered: true });

            const reportLcpOnHide = () => {
                if (pageWasHidden || document.visibilityState !== 'visible') return;
                if (latestLcp > 4500 && latestLcp <= 60_000) {
                    sendWatchdogBeacon({
                        kind: 'lcp',
                        path: window.location.pathname,
                        lcpMs: latestLcp,
                        message: `Slow visible LCP (${Math.round(latestLcp)} ms)`,
                        isHidden: false,
                    });
                }
            };
            window.addEventListener('pagehide', reportLcpOnHide, { once: true });
        } catch {
            // Unsupported browser observer
        }
    }
}
