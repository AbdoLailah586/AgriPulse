/**
 * AgriPulse Admin Control Center API Service (RBAC Protected)
 */

import apiClient from './apiClient';
import { ENDPOINTS } from './endpoints';

export const adminService = {
    getPublicConfig: async () => {
        try {
            const response = await apiClient.get(ENDPOINTS.PUBLIC.CONFIG);
            return response.data;
        } catch {
            return { success: false, data: { customizations: {}, navItems: [] } };
        }
    },

    getOverview: async () => {
        const response = await apiClient.get(ENDPOINTS.ADMIN.OVERVIEW);
        return response.data;
    },

    getVisitorTimeline: async (sessionId) => {
        const response = await apiClient.get(ENDPOINTS.ADMIN.VISITOR_DETAIL(sessionId));
        return response.data;
    },

    listVisitorsPaginated: async (params = {}) => {
        const response = await apiClient.get(ENDPOINTS.ADMIN.VISITORS_PAGINATED, { params });
        return response.data;
    },

    listUsers: async () => {
        const response = await apiClient.get(ENDPOINTS.ADMIN.USERS);
        return response.data;
    },

    listUsersPaginated: async (params = {}) => {
        const response = await apiClient.get(ENDPOINTS.ADMIN.USERS_PAGINATED, { params });
        return response.data;
    },

    createUser: async (payload) => {
        const response = await apiClient.post(ENDPOINTS.ADMIN.USERS, payload);
        return response.data;
    },

    updateUser: async (userId, payload) => {
        const response = await apiClient.put(ENDPOINTS.ADMIN.USER_DETAIL(userId), payload);
        return response.data;
    },

    deleteUser: async (userId) => {
        const response = await apiClient.delete(ENDPOINTS.ADMIN.USER_DETAIL(userId));
        return response.data;
    },

    getBilling: async () => {
        const response = await apiClient.get(ENDPOINTS.ADMIN.BILLING);
        return response.data;
    },

    recordPayment: async (payload) => {
        const response = await apiClient.post(ENDPOINTS.ADMIN.BILLING, payload);
        return response.data;
    },

    getCustomizations: async () => {
        const response = await apiClient.get(ENDPOINTS.ADMIN.CUSTOMIZATIONS);
        return response.data;
    },

    updateCustomizations: async (payload) => {
        const response = await apiClient.put(ENDPOINTS.ADMIN.CUSTOMIZATIONS, payload);
        return response.data;
    },

    updateNavItem: async (itemId, payload) => {
        const response = await apiClient.put(ENDPOINTS.ADMIN.NAV_ITEM(itemId), payload);
        return response.data;
    },

    getHardware: async () => {
        const response = await apiClient.get(ENDPOINTS.ADMIN.HARDWARE);
        return response.data;
    },

    getAuditLogs: async () => {
        const response = await apiClient.get(ENDPOINTS.ADMIN.AUDIT_LOGS);
        return response.data;
    },

    getSecurityOverview: async () => {
        const response = await apiClient.get(ENDPOINTS.ADMIN.SECURITY_OVERVIEW);
        return response.data;
    },

    resolveSecurityAlert: async (alertId) => {
        const response = await apiClient.patch(ENDPOINTS.ADMIN.SECURITY_RESOLVE(alertId));
        return response.data;
    },

    updateBreachStatus: async (reportId, payload) => {
        const response = await apiClient.patch(ENDPOINTS.ADMIN.SECURITY_BREACH(reportId), payload);
        return response.data;
    },

    getWhatsAppOverview: async () => {
        const response = await apiClient.get(ENDPOINTS.ADMIN.WHATSAPP_OVERVIEW);
        return response.data;
    },

    saveWhatsAppConfig: async (payload) => {
        const response = await apiClient.put(ENDPOINTS.ADMIN.WHATSAPP_CONFIG, payload);
        return response.data;
    },

    testWhatsAppAlert: async (payload = {}) => {
        const response = await apiClient.post(ENDPOINTS.ADMIN.WHATSAPP_TEST, payload);
        return response.data;
    },

    purgeData: async (scope) => {
        const response = await apiClient.post(ENDPOINTS.ADMIN.PURGE, { scope });
        return response.data;
    },
};

export default adminService;
