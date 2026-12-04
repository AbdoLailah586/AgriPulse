/**
 * AgriPulse Field Vision & Crop Scanning API Service
 * 
 * Handles uploading aerial/field canopy images for YOLOv8 pathology inference,
 * returning bounding box detections and hydraulic pump correlations.
 */

import apiClient from './apiClient';
import { ENDPOINTS } from './endpoints';
import { withMockFallback } from './config';
import { mockCropScanHandler } from '../../mocks/mockHandlers';

export const cropScanService = {
    /**
     * Submit an image file for computer vision inference
     * @param {File | FormData} fileOrFormData 
     */
    analyzeCropImage: async (fileOrFormData, options = {}) => {
        return withMockFallback(
            async () => {
                let body = fileOrFormData;
                let headers = {};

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

                const response = await apiClient.post(ENDPOINTS.CROP_SCAN.ANALYZE, body, { headers });
                return response.data;
            },
            async () => {
                return await mockCropScanHandler.analyzeImage(fileOrFormData);
            },
            'analyzeCropImage'
        );
    },

    /**
     * Fetch benchmark preset samples for demonstration
     */
    getSampleBenchmarks: async () => {
        return withMockFallback(
            async () => {
                const response = await apiClient.get(ENDPOINTS.CROP_SCAN.BENCHMARKS);
                return response.data;
            },
            async () => {
                return await mockCropScanHandler.getSampleBenchmarks();
            },
            'getSampleBenchmarks'
        );
    }
};

export default cropScanService;
