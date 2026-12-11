/**
 * AgriPulse Maintenance & Work Orders API Service (Live Neon DB Only)
 */

import apiClient, { aiApiClient } from './apiClient';
import { ENDPOINTS } from './endpoints';

export const workOrderService = {
    generateAIWorkOrder: async ({ pumpId, sensorDiagnostics } = {}) => {
        const body = {
            pump_id: pumpId || 'P-04',
            sensor_diagnostics: sensorDiagnostics || { pump_id: pumpId || 'P-04' },
        };
        try {
            const localRes = await apiClient.post('/ai/work-order', body);
            return { success: true, data: localRes.data, isLiveAI: true };
        } catch (_err) {
            const response = await aiApiClient.post('/ai/work-order', body);
            return { success: true, data: response.data, isLiveAI: true };
        }
    },

    getWorkOrders: async (params = {}) => {
        try {
            const response = await apiClient.get(ENDPOINTS.WORK_ORDERS.LIST, { params });
            return response.data;
        } catch (error) {
            return { success: false, total: 0, data: [], error: error?.message };
        }
    },

    getWorkOrderById: async (id) => {
        const response = await apiClient.get(ENDPOINTS.WORK_ORDERS.DETAIL(id));
        return response.data;
    },

    createWorkOrder: async (orderData) => {
        const response = await apiClient.post(ENDPOINTS.WORK_ORDERS.CREATE, orderData);
        return response.data;
    },

    updateWorkOrder: async (id, updates) => {
        const response = await apiClient.put(ENDPOINTS.WORK_ORDERS.UPDATE(id), updates);
        return response.data;
    },

    deleteWorkOrder: async (id) => {
        const response = await apiClient.delete(ENDPOINTS.WORK_ORDERS.DELETE(id));
        return response.data;
    },
};

export default workOrderService;
