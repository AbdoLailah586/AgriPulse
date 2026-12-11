/**
 * AgriPulse Centralized API Endpoints
 */

export const ENDPOINTS = {
    AUTH: {
        LOGIN: '/auth/login',
        REGISTER: '/auth/register',
        LOGOUT: '/auth/logout',
        PROFILE: '/auth/profile',
        REFRESH: '/auth/refresh',
    },
    DASHBOARD: {
        OVERVIEW: '/dashboard/overview',
        STATS: '/dashboard/stats',
        SECTORS: '/sectors',
    },
    PUMPS: {
        LIST: '/pumps',
        DETAIL: (id) => `/pumps/${id}`,
        TELEMETRY: (id) => `/pumps/${id}/telemetry`,
        RUL: (id) => `/pumps/${id}/rul`,
        CONTROL: (id) => `/pumps/${id}/control`,
        PREDICT_RUL: '/rul',
        COUPLING: '/system/coupling',
    },
    ALERTS: {
        LIST: '/alerts',
        DETAIL: (id) => `/alerts/${id}`,
        MARK_READ: (id) => `/alerts/${id}/read`,
        MARK_ALL_READ: '/alerts/read-all',
        DISMISS: (id) => `/alerts/${id}`,
        TRIGGER_CHECK: '/alerts/check',
    },
    WORK_ORDERS: {
        LIST: '/work-orders',
        CREATE: '/work-orders',
        DETAIL: (id) => `/work-orders/${id}`,
        UPDATE: (id) => `/work-orders/${id}`,
        DELETE: (id) => `/work-orders/${id}`,
    },
    ASSISTANT: {
        CHAT: '/assistant/chat',
        DOCUMENTS: '/assistant/documents',
    },
    CROP_SCAN: {
        ANALYZE: '/crop-scan',
        BENCHMARKS: '/crop-scan/benchmarks',
        HISTORY: '/crop-scan/history',
    },
    SETTINGS: {
        GET: '/settings',
        UPDATE: '/settings',
    },
    SYSTEM: {
        HEALTH: '/health',
    },
    ANALYTICS: {
        TRACK: '/analytics/track',
    },
    PUBLIC: {
        CONFIG: '/public/config',
    },
    ADMIN: {
        OVERVIEW: '/admin/overview',
        VISITOR_DETAIL: (sessionId) => `/admin/visitors/${sessionId}`,
        USERS: '/admin/users',
        USER_DETAIL: (id) => `/admin/users/${id}`,
        BILLING: '/admin/billing',
        CUSTOMIZATIONS: '/admin/customizations',
        NAV_ITEM: (id) => `/admin/nav-items/${id}`,
        HARDWARE: '/admin/hardware',
        AUDIT_LOGS: '/admin/audit-logs',
        PURGE: '/admin/purge',
    },
};

export default ENDPOINTS;
