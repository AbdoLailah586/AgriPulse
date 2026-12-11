/**
 * AgriPulse Live Pump & Telemetry API Service (Zero Fake Data)
 */

import apiClient, { aiApiClient } from './apiClient';
import { ENDPOINTS } from './endpoints';

export const pumpService = {
    predictPumpHealth: async (sensorReadings = {}, options = {}) => {
        const payload = {
            pump_id: sensorReadings.pump_id || 'P-04',
            timestamp: sensorReadings.timestamp || new Date().toISOString(),
            mode: sensorReadings.mode || 'prototype',
            sensor_00: Number(sensorReadings.sensor_00 ?? 0),
            sensor_04: Number(sensorReadings.sensor_04 ?? 2500.0),
            sensor_05: Number(sensorReadings.sensor_05 ?? 0),
            sensor_11: Number(sensorReadings.sensor_11 ?? sensorReadings.sensor_05 ?? 0),
            sensor_13: Number(sensorReadings.sensor_13 ?? 0),
            sensor_28: Number(sensorReadings.sensor_28 ?? 0),
            sensor_40: Number(sensorReadings.sensor_40 ?? 0),
            sensor_48: sensorReadings.sensor_48 != null ? Number(sensorReadings.sensor_48) : null,
        };
        const hydrateParam = options.hydrate === false ? 'false' : 'true';
        try {
            const res = await apiClient.post(`/predict?hydrate_if_cold=${hydrateParam}`, payload);
            return { success: true, data: res.data, isLiveModel: true, provider: 'UNIFIED_GATEWAY' };
        } catch (_localErr) {
            const res = await aiApiClient.post(`/predict?hydrate_if_cold=${hydrateParam}`, payload);
            return { success: true, data: res.data, isLiveModel: true, provider: 'RAILWAY_AI_SERVICE' };
        }
    },

    getAIModelConfig: async () => {
        try {
            const res = await apiClient.get('/config');
            return { success: true, data: res.data, isLive: true };
        } catch {
            try {
                const res = await aiApiClient.get('/config');
                return { success: true, data: res.data, isLive: true };
            } catch (err) {
                return { success: false, data: null, isLive: false, error: err?.message };
            }
        }
    },

    getAIServiceHealth: async () => {
        try {
            const response = await aiApiClient.get('/health');
            return { success: true, data: response.data, isLive: true };
        } catch (e) {
            return { success: false, error: e.message, isLive: false };
        }
    },

    getPumps: async (params = {}) => {
        try {
            const response = await apiClient.get(ENDPOINTS.PUMPS.LIST, { params });
            return response.data;
        } catch (error) {
            return { success: false, data: [], total: 0, error: error?.message };
        }
    },

    getPumpById: async (id) => {
        const response = await apiClient.get(ENDPOINTS.PUMPS.DETAIL(id));
        return response.data;
    },

    getPumpTelemetry: async (id) => {
        try {
            const response = await apiClient.get(ENDPOINTS.PUMPS.TELEMETRY(id));
            return response.data;
        } catch (error) {
            return { success: false, data: { pumpId: id, timeseries: [], thresholds: {} } };
        }
    },

    getSystemCoupling: async (pumpId = 'P-04') => {
        try {
            const response = await apiClient.get(ENDPOINTS.PUMPS.COUPLING, { params: { pump_id: pumpId } });
            return response.data;
        } catch (error) {
            return { success: false, coupling_graph: null };
        }
    },

    predictPumpRul: async (sensorReadings = {}, options = {}) => {
        const payload = {
            pump_id: sensorReadings.pump_id || 'P-04',
            timestamp: sensorReadings.timestamp || new Date().toISOString(),
            mode: sensorReadings.mode || 'prototype',
            sensor_00: Number(sensorReadings.sensor_00 ?? 0),
            sensor_04: Number(sensorReadings.sensor_04 ?? 2500.0),
            sensor_05: Number(sensorReadings.sensor_05 ?? 0),
            sensor_11: Number(sensorReadings.sensor_11 ?? sensorReadings.sensor_05 ?? 0),
            sensor_13: Number(sensorReadings.sensor_13 ?? 0),
            sensor_28: Number(sensorReadings.sensor_28 ?? 0),
            sensor_40: Number(sensorReadings.sensor_40 ?? 0),
            sensor_48: sensorReadings.sensor_48 != null ? Number(sensorReadings.sensor_48) : null,
        };
        const dailyHours = Number(options.dailyHours ?? 8.0);
        const hydrateParam = options.hydrate === false ? 'false' : 'true';
        const query = `daily_hours=${dailyHours}&hydrate_if_cold=${hydrateParam}`;
        try {
            const localRes = await apiClient.post(`${ENDPOINTS.PUMPS.PREDICT_RUL}?${query}`, payload);
            return { success: true, data: localRes.data, isLiveModel: true, provider: 'UNIFIED_GATEWAY' };
        } catch (_err) {
            const response = await aiApiClient.post(`${ENDPOINTS.PUMPS.PREDICT_RUL}?${query}`, payload);
            return { success: true, data: response.data, isLiveModel: true, provider: 'RAILWAY_AI_SERVICE' };
        }
    },

    getPumpRul: async (id) => {
        try {
            const response = await apiClient.get(ENDPOINTS.PUMPS.RUL(id));
            return response.data;
        } catch (error) {
            return { success: false, data: null, error: error?.message };
        }
    },

    controlPump: async (id, actionData) => {
        const response = await apiClient.post(ENDPOINTS.PUMPS.CONTROL(id), actionData);
        return response.data;
    },
};

export default pumpService;
