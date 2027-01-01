/**
 * AgriPulse Real Neon PostgreSQL Authentication, Google OAuth, 2FA (TOTP), DSAR & RBAC Service
 */

import apiClient from './apiClient';
import { ENDPOINTS } from './endpoints';

const FULL_ADMIN_ROLES = new Set(['SUPER_ADMIN', 'OPERATIONS_ADMIN', 'ADMIN']);

export const ALL_ADMIN_SECTIONS = [
    'overview',
    'visitors',
    'users',
    'billing',
    'security',
    'whatsapp',
    'customize',
    'legal',
    'hardware',
];

function saveAuthSession(data) {
    if (data?.token) {
        localStorage.setItem('token', data.token);
    }
    if (data?.user) {
        localStorage.setItem('user', JSON.stringify(data.user));
    }
}

export const authService = {
    login: async (email, password) => {
        const response = await apiClient.post(ENDPOINTS.AUTH.LOGIN, { email, password });
        if (response.data?.token) {
            saveAuthSession(response.data);
        }
        return response.data;
    },

    loginWithGoogle: async (credential) => {
        const response = await apiClient.post(ENDPOINTS.AUTH.GOOGLE, { credential });
        if (response.data?.token) {
            saveAuthSession(response.data);
        }
        return response.data;
    },

    verifyTotpLogin: async (code, challengeToken) => {
        const response = await apiClient.post(ENDPOINTS.AUTH.TOTP_VERIFY_LOGIN, { code, challengeToken });
        if (response.data?.token) {
            saveAuthSession(response.data);
        }
        return response.data;
    },

    register: async (name, email, password, consents = {}) => {
        const response = await apiClient.post(ENDPOINTS.AUTH.REGISTER, { name, email, password, ...consents });
        if (response.data?.token) {
            saveAuthSession(response.data);
        }
        return response.data;
    },

    requestPasswordReset: async (email) => {
        const response = await apiClient.post(ENDPOINTS.AUTH.PWD_RESET_REQUEST, { email });
        return response.data;
    },

    confirmPasswordReset: async (token, newPassword) => {
        const response = await apiClient.post(ENDPOINTS.AUTH.PWD_RESET_CONFIRM, { token, newPassword });
        return response.data;
    },

    setupTotp: async () => {
        const response = await apiClient.post(ENDPOINTS.AUTH.TOTP_SETUP);
        return response.data;
    },

    confirmTotp: async (code) => {
        const response = await apiClient.post(ENDPOINTS.AUTH.TOTP_CONFIRM, { code });
        return response.data;
    },

    disableTotp: async (code) => {
        const response = await apiClient.post(ENDPOINTS.AUTH.TOTP_DISABLE, { code });
        return response.data;
    },

    logoutAllDevices: async () => {
        const response = await apiClient.post(ENDPOINTS.AUTH.LOGOUT_ALL);
        return response.data;
    },

    exportMyData: async () => {
        const response = await apiClient.get(ENDPOINTS.AUTH.MY_DATA);
        return response.data;
    },

    updateConsents: async (consents) => {
        const response = await apiClient.put(ENDPOINTS.AUTH.CONSENTS, consents);
        if (response.data?.user) {
            localStorage.setItem('user', JSON.stringify(response.data.user));
        }
        return response.data;
    },

    deleteMyAccount: async () => {
        const response = await apiClient.delete(ENDPOINTS.AUTH.MY_DATA);
        try {
            localStorage.removeItem('token');
            localStorage.removeItem('user');
        } catch {}
        return response.data;
    },

    refreshProfile: async () => {
        const token = localStorage.getItem('token');
        if (!token) return null;
        try {
            const response = await apiClient.get(ENDPOINTS.AUTH.PROFILE);
            if (response.data?.user) {
                localStorage.setItem('user', JSON.stringify(response.data.user));
                return response.data.user;
            }
        } catch (err) {
            if (err.response?.status === 401 || err.response?.status === 403) {
                localStorage.removeItem('token');
                localStorage.removeItem('user');
            }
        }
        return null;
    },

    logout: () => {
        try {
            localStorage.removeItem('token');
            localStorage.removeItem('user');
        } catch {}
        if (typeof window !== 'undefined') {
            window.location.href = '/login';
        }
    },

    getCurrentUser: () => {
        try {
            const token = localStorage.getItem('token');
            const raw = localStorage.getItem('user');
            if (!token || !raw) return null;
            return JSON.parse(raw);
        } catch {
            return null;
        }
    },

    isFullAdmin: (user = null) => {
        const u = user || authService.getCurrentUser();
        if (!u) return false;
        return FULL_ADMIN_ROLES.has(String(u.role || '').toUpperCase());
    },

    permittedAdminSections: (user = null) => {
        const u = user || authService.getCurrentUser();
        if (!u) return [];
        if (authService.isFullAdmin(u)) return [...ALL_ADMIN_SECTIONS];
        const raw = u.permissions?.adminSections;
        if (!Array.isArray(raw)) return [];
        return ALL_ADMIN_SECTIONS.filter((k) => raw.includes(k));
    },

    isAdmin: (user = null) => {
        const u = user || authService.getCurrentUser();
        if (!u) return false;
        return authService.isFullAdmin(u) || Boolean(u.permissions?.canAccessAdmin) || authService.permittedAdminSections(u).length > 0;
    },

    updateProfile: async (profileData) => {
        const response = await apiClient.put(ENDPOINTS.AUTH.PROFILE, profileData);
        if (response.data?.user) {
            localStorage.setItem('user', JSON.stringify(response.data.user));
        }
        return response.data;
    },
};

export default authService;
