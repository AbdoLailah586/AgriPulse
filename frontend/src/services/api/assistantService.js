/**
 * AgriPulse AI Diagnostic Assistant API Service (Live RAG Only)
 */

import apiClient, { aiApiClient } from './apiClient';
import { ENDPOINTS } from './endpoints';

export const assistantService = {
    sendChatMessage: async ({ question, pumpId, context }) => {
        try {
            const response = await apiClient.post(ENDPOINTS.ASSISTANT.CHAT, {
                question,
                user_query: question,
                pumpId: pumpId || 'P-04',
                pump_id: pumpId || 'P-04',
                context: context || {},
                sensor_diagnostics: context || {},
            });
            if (response.data && (response.data.response || response.data.text)) {
                return response.data;
            }
        } catch (_localErr) {
            // Fall through to aiApiClient
        }
        const railwayRes = await aiApiClient.post('/ai/chat', {
            user_query: question,
            pump_id: pumpId || 'P-04',
            sensor_diagnostics: context || {},
        });
        return {
            success: true,
            text: railwayRes.data.response || railwayRes.data.text,
            response: railwayRes.data.response || railwayRes.data.text,
            model: railwayRes.data.model || 'llama-3.3-70b-versatile',
            timestamp: railwayRes.data.timestamp || new Date().toISOString(),
            dataProvenance: `LIVE_RAILWAY_${railwayRes.data.model || 'LLM'}`,
        };
    },

    getTechnicalDocuments: async () => {
        try {
            const response = await apiClient.get(ENDPOINTS.ASSISTANT.DOCUMENTS);
            return response.data;
        } catch (error) {
            return { success: false, data: [] };
        }
    },
};

export default assistantService;
