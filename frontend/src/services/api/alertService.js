/**
 * AgriPulse Alerts & Notifications API Service (Live Neon PostgreSQL Only)
 */

import apiClient from './apiClient';
import { ENDPOINTS } from './endpoints';

export const alertService = {
    getAlerts: async (params = {}) => {
        try {
            const response = await apiClient.get(ENDPOINTS.ALERTS.LIST, { params });
            return response.data;
        } catch (error) {
            return { success: false, total: 0, unreadCount: 0, data: [] };
        }
    },

    markAsRead: async (id) => {
        const response = await apiClient.patch(ENDPOINTS.ALERTS.MARK_READ(id));
        return response.data;
    },

    markAllAsRead: async () => {
        const response = await apiClient.patch(ENDPOINTS.ALERTS.MARK_ALL_READ);
        return response.data;
    },

    dismissAlert: async (id) => {
        const response = await apiClient.delete(ENDPOINTS.ALERTS.DISMISS(id));
        return response.data;
    },

    triggerScan: async (data = {}) => {
        const response = await apiClient.post(ENDPOINTS.ALERTS.TRIGGER_CHECK, data);
        return response.data;
    },
};

export default alertService;
