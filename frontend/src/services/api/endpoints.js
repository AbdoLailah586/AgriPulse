/**
 * AgriPulse Centralized API Endpoints
 */

export const ENDPOINTS = {
    AUTH: {
        LOGIN: '/auth/login',
        GOOGLE: '/auth/google',
        REGISTER: '/auth/register',
        LOGOUT: '/auth/logout',
        LOGOUT_ALL: '/auth/logout-all',
        PROFILE: '/auth/profile',
        REFRESH: '/auth/refresh',
        PWD_RESET_REQUEST: '/auth/password-reset/request',
        PWD_RESET_CONFIRM: '/auth/password-reset/confirm',
        TOTP_SETUP: '/auth/totp/setup',
        TOTP_CONFIRM: '/auth/totp/confirm',
        TOTP_VERIFY_LOGIN: '/auth/totp/verify-login',
        TOTP_DISABLE: '/auth/totp/disable',
        MY_DATA: '/auth/my-data',
        CONSENTS: '/auth/consents',
    },
    SECURITY: {
        CLIENT_ERROR: '/security/client-error',
        BREACH_REPORT: '/security/breach-report',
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
        VISITORS_PAGINATED: '/admin/visitors-paginated',
        USERS: '/admin/users',
        USERS_PAGINATED: '/admin/users-paginated',
        USER_DETAIL: (id) => `/admin/users/${id}`,
        BILLING: '/admin/billing',
        CUSTOMIZATIONS: '/admin/customizations',
        NAV_ITEM: (id) => `/admin/nav-items/${id}`,
        HARDWARE: '/admin/hardware',
        AUDIT_LOGS: '/admin/audit-logs',
        SECURITY_OVERVIEW: '/admin/security/overview',
        SECURITY_RESOLVE: (id) => `/admin/security/alerts/${id}/resolve`,
        SECURITY_BREACH: (id) => `/admin/security/breaches/${id}`,
        WHATSAPP_OVERVIEW: '/admin/whatsapp/overview',
        WHATSAPP_CONFIG: '/admin/whatsapp/config',
        WHATSAPP_TEST: '/admin/whatsapp/test',
        PURGE: '/admin/purge',
    },
};

export default ENDPOINTS;
