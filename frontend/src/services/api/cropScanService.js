/**
 * AgriPulse Field Vision & Crop Scanning API Service (Live ONNX CV + Neon History Only)
 */

import apiClient from './apiClient';
import { ENDPOINTS } from './endpoints';
import { AI_API_BASE_URL } from './config';

export const cropScanService = {
    analyzeCropImage: async (fileOrFormData, options = {}) => {
        let body = fileOrFormData;
        const headers = {};

        if (fileOrFormData instanceof File || fileOrFormData instanceof Blob) {
            const formData = new FormData();
            formData.append('file', fileOrFormData);
            if (options.task) formData.append('task', options.task);
            if (options.pumpId) formData.append('pump_id', options.pumpId);
            if (options.sectorId) formData.append('sector_id', options.sectorId);
            if (options.soilMoisture != null) formData.append('soil_moisture_pct', String(options.soilMoisture));
            if (options.airTemp != null) formData.append('air_temp_c', String(options.airTemp));
            if (options.airHumidity != null) formData.append('air_humidity_pct', String(options.airHumidity));
            if (options.isRaining != null) formData.append('is_raining', String(options.isRaining));
            body = formData;
            headers['Content-Type'] = 'multipart/form-data';
        }

        try {
            const response = await apiClient.post(ENDPOINTS.CROP_SCAN.ANALYZE, body, { headers });
            return response.data;
        } catch (_localErr) {
            const res = await fetch(`${AI_API_BASE_URL}/api/v1${ENDPOINTS.CROP_SCAN.ANALYZE}`, {
                method: 'POST',
                body,
            });
            if (!res.ok) throw new Error(`CV API HTTP ${res.status}`);
            return await res.json();
        }
    },

    getHistory: async (limit = 15) => {
        try {
            const response = await apiClient.get(ENDPOINTS.CROP_SCAN.HISTORY, { params: { limit } });
            return response.data;
        } catch (error) {
            return { success: false, data: [] };
        }
    },

    getSampleBenchmarks: async () => {
        try {
            const response = await apiClient.get(ENDPOINTS.CROP_SCAN.BENCHMARKS);
            return response.data;
        } catch (error) {
            return { success: false, data: null };
        }
    },
};

export default cropScanService;
