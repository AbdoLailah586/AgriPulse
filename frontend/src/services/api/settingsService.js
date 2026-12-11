/**
 * AgriPulse System Settings & Calibration API Service
 */

import apiClient from './apiClient';
import { ENDPOINTS } from './endpoints';

export const settingsService = {
    getSettings: async () => {
        try {
            const response = await apiClient.get(ENDPOINTS.SETTINGS.GET);
            return response.data;
        } catch (error) {
            return {
                success: false,
                data: {
                    vibrationWarning: 4.5,
                    vibrationCritical: 7.1,
                    tempWarning: 75.0,
                    tempCritical: 88.0,
                    samplingRateMs: 5000,
                    alertEmail: '',
                    webhookUrl: '',
                },
            };
        }
    },

    updateSettings: async (settingsData) => {
        const response = await apiClient.put(ENDPOINTS.SETTINGS.UPDATE, settingsData);
        return response.data;
    },
};

export default settingsService;
