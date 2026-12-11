/**
 * AgriPulse Real Neon PostgreSQL Authentication & RBAC Service
 */

import apiClient from './apiClient';
import { ENDPOINTS } from './endpoints';

const ADMIN_ROLES = new Set(['SUPER_ADMIN', 'OPERATIONS_ADMIN', 'ADMIN']);

export const authService = {
    login: async (email, password) => {
        const response = await apiClient.post(ENDPOINTS.AUTH.LOGIN, { email, password });
        if (response.data?.token) {
            localStorage.setItem('token', response.data.token);
            localStorage.setItem('user', JSON.stringify(response.data.user));
        }
        return response.data;
    },

    register: async (name, email, password) => {
        const response = await apiClient.post(ENDPOINTS.AUTH.REGISTER, { name, email, password });
        if (response.data?.token) {
            localStorage.setItem('token', response.data.token);
            localStorage.setItem('user', JSON.stringify(response.data.user));
        }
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
        } catch (e) {}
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
        } catch (e) {
            return null;
        }
    },

    isAdmin: (user = null) => {
        const u = user || authService.getCurrentUser();
        if (!u) return false;
        const role = String(u.role || '').toUpperCase();
        return ADMIN_ROLES.has(role) || Boolean(u.permissions?.canAccessAdmin);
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
