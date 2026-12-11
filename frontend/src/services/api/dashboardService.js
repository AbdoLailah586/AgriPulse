/**
 * AgriPulse Live Dashboard & Sectors API Service (Zero Fake Data)
 */

import apiClient from './apiClient';
import { ENDPOINTS } from './endpoints';

export const dashboardService = {
    getDashboardOverview: async () => {
        try {
            const response = await apiClient.get(ENDPOINTS.DASHBOARD.OVERVIEW);
            return response.data;
        } catch (error) {
            console.warn('[dashboardService] Overview unreachable:', error?.message);
            return {
                success: false,
                data: {
                    fleetSummary: {
                        totalPumps: 0,
                        criticalCount: 0,
                        warningCount: 0,
                        healthyCount: 0,
                        healthyPercent: 0,
                        warningPercent: 0,
                        criticalPercent: 0,
                        avgHealthScore: 0,
                        totalFlowRateLpm: 0,
                        totalPowerKw: 0,
                        onlinePumpsCount: 0,
                        activeSectorsCount: 0,
                        totalHectaresCovered: 0,
                    },
                    sectors: [],
                },
            };
        }
    },

    getSectors: async () => {
        try {
            const response = await apiClient.get(ENDPOINTS.DASHBOARD.SECTORS);
            return response.data;
        } catch (error) {
            return { success: false, data: [] };
        }
    },
};

export default dashboardService;
