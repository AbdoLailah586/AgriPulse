/**
 * AgriPulse Pump & Telemetry API Service
 * 
 * Handles pump registry, real-time sensor metrics, ISO 10816 vibration baselines,
 * and Weibull Remaining Useful Life (RUL) projections.
 */

import apiClient, { aiApiClient } from './apiClient';
import { ENDPOINTS } from './endpoints';
import { withMockFallback } from './config';
import { mockPumpHandler } from '../../mocks/mockHandlers';

export const pumpService = {
    /**
     * Run real-time causal ML prediction against Railway / Local Unified ExtraTrees inference engine (/predict)
     * plus live Model 3 Hybrid Physics-Informed RUL (/rul) enrichment when available.
     */
    predictPumpHealth: async (sensorReadings = {}, options = {}) => {
        return withMockFallback(
            async () => {
                const payload = {
                    pump_id: sensorReadings.pump_id || 'P-04',
                    timestamp: sensorReadings.timestamp || new Date().toISOString(),
                    mode: sensorReadings.mode || 'industrial',
                    sensor_00: Number(sensorReadings.sensor_00 ?? 1.82),
                    sensor_04: Number(sensorReadings.sensor_04 ?? 634.0),
                    sensor_05: Number(sensorReadings.sensor_05 ?? 76.0),
                    sensor_11: Number(sensorReadings.sensor_11 ?? 48.0),
                    sensor_13: Number(sensorReadings.sensor_13 ?? 2.15),
                    sensor_28: Number(sensorReadings.sensor_28 ?? 1055.0),
                    sensor_40: Number(sensorReadings.sensor_40 ?? 55.0),
                    sensor_48: sensorReadings.sensor_48 != null ? Number(sensorReadings.sensor_48) : 4.5
                };
                const hydrateParam = options.hydrate === false ? 'false' : 'true';
                try {
                    const localRes = await apiClient.post(`/predict?hydrate_if_cold=${hydrateParam}`, payload);
                    return {
                        success: true,
                        data: localRes.data,
                        isLiveModel: true,
                        provider: 'LOCAL_UNIFIED_GATEWAY'
                    };
                } catch (localErr) {
                    console.warn('[pumpService] Local /predict unreachable, falling back to Railway AI:', localErr?.message);
                }
                const response = await aiApiClient.post(`/predict?hydrate_if_cold=${hydrateParam}`, payload);
                return {
                    success: true,
                    data: response.data,
                    isLiveModel: true,
                    provider: 'RAILWAY_AI_SERVICE'
                };
            },
            async () => {
                return {
                    success: true,
                    data: {
                        pump_id: sensorReadings.pump_id || 'PUMP_001',
                        timestamp: new Date().toISOString(),
                        mode: 'industrial',
                        status: 'NORMAL',
                        health_index_pct: 94.5,
                        risk_score: 0.142,
                        smooth_risk_score: 0.128,
                        model_used: true,
                        buffer_ready: true,
                        buffer_fill_pct: 100.0,
                        persistence_active_mins: 0,
                        attributed_sensor: null,
                        attribution_summary: null
                    },
                    isLiveModel: false
                };
            },
            'predictPumpHealth',
            true
        );
    },

    /**
     * Fetch active model configuration and calibrated thresholds from Railway (/config)
     */
    getAIModelConfig: async () => {
        return withMockFallback(
            async () => {
                try {
                    const localRes = await apiClient.get('/config');
                    return { success: true, data: localRes.data, isLive: true };
                } catch {
                    const response = await aiApiClient.get('/config');
                    return { success: true, data: response.data, isLive: true };
                }
            },
            async () => {
                return {
                    success: true,
                    data: {
                        model_metadata: {
                            model_architecture: 'ExtraTreesClassifier',
                            n_estimators: 150,
                            max_depth: 12
                        },
                        calibrated_thresholds: {
                            warning_threshold: 0.3017,
                            critical_threshold: 0.3691
                        }
                    },
                    isLive: false
                };
            },
            'getAIModelConfig',
            true
        );
    },

    /**
     * Check Railway AI service health (/health)
     */
    getAIServiceHealth: async () => {
        try {
            const response = await aiApiClient.get('/health');
            return { success: true, data: response.data, isLive: true };
        } catch (e) {
            return { success: false, error: e.message, isLive: false };
        }
    },
    /**
     * Fetch list of pumps with optional sector, status, or search filters
     */
    getPumps: async (params = {}) => {
        return withMockFallback(
            async () => {
                const response = await apiClient.get(ENDPOINTS.PUMPS.LIST, { params });
                return response.data;
            },
            async () => {
                return await mockPumpHandler.getPumps(params);
            },
            'getPumps'
        );
    },

    /**
     * Fetch specific pump details by ID
     */
    getPumpById: async (id) => {
        return withMockFallback(
            async () => {
                const response = await apiClient.get(ENDPOINTS.PUMPS.DETAIL(id));
                return response.data;
            },
            async () => {
                return await mockPumpHandler.getPumpById(id);
            },
            `getPumpById(${id})`
        );
    },

    /**
     * Fetch real-time sensor timeseries and threshold limits for a pump
     */
    getPumpTelemetry: async (id) => {
        return withMockFallback(
            async () => {
                const response = await apiClient.get(ENDPOINTS.PUMPS.TELEMETRY(id));
                return response.data;
            },
            async () => {
                return await mockPumpHandler.getPumpTelemetry(id);
            },
            `getPumpTelemetry(${id})`
        );
    },

    /**
     * Run Model 3 Hybrid Physics-Informed RUL endpoint (POST /rul)
     */
    predictPumpRul: async (sensorReadings = {}, options = {}) => {
        return withMockFallback(
            async () => {
                const payload = {
                    pump_id: sensorReadings.pump_id || 'P-04',
                    timestamp: sensorReadings.timestamp || new Date().toISOString(),
                    mode: sensorReadings.mode || 'industrial',
                    sensor_00: Number(sensorReadings.sensor_00 ?? 1.82),
                    sensor_04: Number(sensorReadings.sensor_04 ?? 634.0),
                    sensor_05: Number(sensorReadings.sensor_05 ?? 76.0),
                    sensor_11: Number(sensorReadings.sensor_11 ?? 48.0),
                    sensor_13: Number(sensorReadings.sensor_13 ?? 2.15),
                    sensor_28: Number(sensorReadings.sensor_28 ?? 1055.0),
                    sensor_40: Number(sensorReadings.sensor_40 ?? 55.0),
                    sensor_48: sensorReadings.sensor_48 != null ? Number(sensorReadings.sensor_48) : 4.5
                };
                const dailyHours = Number(options.dailyHours ?? 8.0);
                const hydrateParam = options.hydrate === false ? 'false' : 'true';
                const query = `daily_hours=${dailyHours}&hydrate_if_cold=${hydrateParam}`;
                try {
                    const localRes = await apiClient.post(`${ENDPOINTS.PUMPS.PREDICT_RUL}?${query}`, payload);
                    return { success: true, data: localRes.data, isLiveModel: true, provider: 'LOCAL_UNIFIED_GATEWAY' };
                } catch (_err) {
                    const response = await aiApiClient.post(`${ENDPOINTS.PUMPS.PREDICT_RUL}?${query}`, payload);
                    return { success: true, data: response.data, isLiveModel: true, provider: 'RAILWAY_AI_SERVICE' };
                }
            },
            async () => await mockPumpHandler.getPumpRul(sensorReadings.pump_id || 'P-04'),
            'predictPumpRul',
            true
        );
    },

    /**
     * Fetch Remaining Useful Life (RUL) Weibull projection curve
     */
    getPumpRul: async (id) => {
        return withMockFallback(
            async () => {
                try {
                    const response = await apiClient.get(ENDPOINTS.PUMPS.RUL(id));
                    return response.data;
                } catch (_err) {
                    const railwayRes = await aiApiClient.get(`/api/v1${ENDPOINTS.PUMPS.RUL(id)}`);
                    return railwayRes.data;
                }
            },
            async () => {
                return await mockPumpHandler.getPumpRul(id);
            },
            `getPumpRul(${id})`
        );
    },

    /**
     * Send simulated / actual equipment command (e.g. VFD throttle or emergency stop)
     */
    controlPump: async (id, actionData) => {
        return withMockFallback(
            async () => {
                const response = await apiClient.post(ENDPOINTS.PUMPS.CONTROL(id), actionData);
                return response.data;
            },
            async () => {
                return {
                    success: true,
                    message: `Simulated control action '${actionData.action}' dispatched to pump ${id}`,
                    timestamp: new Date().toISOString()
                };
            },
            `controlPump(${id})`
        );
    }
};

export default pumpService;
