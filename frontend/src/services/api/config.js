/**
 * AgriPulse Live API Configuration
 *
 * Resolves live Railway / Local / Same-Origin Unified Gateway URLs and WebSocket endpoints.
 * Mock data mode is permanently disabled in production builds unless explicitly set via env.
 */

const env = (typeof import.meta !== 'undefined' && import.meta.env) ? import.meta.env : {};
const isBrowser = typeof window !== 'undefined';
const isLocalHost = isBrowser && ['localhost', '127.0.0.1'].includes(window.location.hostname);

const rawEnvApi = env.VITE_API_BASE_URL || env.VITE_API_URL || '';
const isRawEnvLocal = rawEnvApi.includes('localhost') || rawEnvApi.includes('127.0.0.1');

// Railway / Unified Server Gateway URL (uses same-origin '' when VITE_SAME_ORIGIN='true')
export const AI_API_BASE_URL = (env.VITE_SAME_ORIGIN === 'true'
    ? ''
    : (env.VITE_AI_SERVICE_URL !== undefined
        ? env.VITE_AI_SERVICE_URL
        : 'https://agripulse-production-b71c44e1.up.railway.app')).replace(/\/+$/, '');

export const API_BASE_URL = env.VITE_SAME_ORIGIN === 'true'
    ? '/api/v1'
    : (rawEnvApi && (!isRawEnvLocal || isLocalHost)
        ? rawEnvApi.replace(/\/+$/, '')
        : `${AI_API_BASE_URL}/api/v1`);

export const WS_BASE_URL = (() => {
    if (env.VITE_SAME_ORIGIN === 'true' && isBrowser) {
        const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        return `${proto}//${window.location.host}`;
    }
    const base = AI_API_BASE_URL || 'https://agripulse-production-b71c44e1.up.railway.app';
    return base.replace(/^https:/i, 'wss:').replace(/^http:/i, 'ws:');
})();

// Clear any legacy localStorage mock override from older builds
try {
    localStorage.removeItem('agripulse_use_mock_data');
} catch (e) {}

export const isMockMode = () => env.VITE_USE_MOCK_DATA === 'true';

export const setMockMode = () => {
    // Live backend-only mode enforced
};

/**
 * Executes live API call directly and surfaces clean errors or empty states instead of fake mock data.
 */
export const withMockFallback = async (realApiCall, emptyOrSafeFallback = null, _opName = 'API') => {
    try {
        return await realApiCall();
    } catch (error) {
        if (typeof emptyOrSafeFallback === 'function') {
            return await emptyOrSafeFallback(error);
        }
        throw error;
    }
};

export default {
    API_BASE_URL,
    AI_API_BASE_URL,
    WS_BASE_URL,
    isMockMode,
    setMockMode,
    withMockFallback,
};
