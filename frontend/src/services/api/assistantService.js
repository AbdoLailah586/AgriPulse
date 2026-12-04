/**
 * AgriPulse AI Diagnostic Assistant API Service
 * 
 * Handles RAG queries for pump diagnostics, ISO 10816 evaluation,
 * and technical OEM manual cross-referencing.
 */

import apiClient, { aiApiClient } from './apiClient';
import { ENDPOINTS } from './endpoints';
import { withMockFallback } from './config';
import { mockAssistantHandler } from '../../mocks/mockHandlers';
import { RAG_TECHNICAL_DOCUMENTS } from '../../mocks/mockData';

export const assistantService = {
    /**
     * Send diagnostic prompt with contextual pump telemetry to the AI backend.
     * Connects directly to the live Railway AI Service (/ai/chat) with graceful fallback.
     * @param {Object} payload - { question: string, pumpId: string, context?: Object }
     */
    sendChatMessage: async ({ question, pumpId, context }) => {
        return withMockFallback(
            async () => {
                // 1. Attempt Unified Local Gateway (/assistant/chat with ChromaDB + FMEA + Neon DB)
                try {
                    const response = await apiClient.post(ENDPOINTS.ASSISTANT.CHAT, {
                        question,
                        user_query: question,
                        pumpId: pumpId || 'P-04',
                        pump_id: pumpId || 'P-04',
                        context: context || {},
                        sensor_diagnostics: context || {}
                    });
                    if (response.data && (response.data.response || response.data.text)) {
                        return response.data;
                    }
                } catch (localErr) {
                    console.warn('[assistantService] Local gateway /assistant/chat unreachable, trying Railway AI:', localErr?.message);
                }

                // 2. Fallback to Railway AI microservice (/ai/chat)
                const railwayRes = await aiApiClient.post('/ai/chat', {
                    user_query: question,
                    pump_id: pumpId || 'PUMP_001',
                    sensor_diagnostics: context || {}
                });
                return {
                    success: true,
                    text: railwayRes.data.response || railwayRes.data.text,
                    response: railwayRes.data.response || railwayRes.data.text,
                    model: railwayRes.data.model || 'llama-3.3-70b-versatile',
                    timestamp: railwayRes.data.timestamp || new Date().toISOString(),
                    dataProvenance: `LIVE_RAILWAY_${railwayRes.data.model || 'LLM'}`
                };
            },
            async () => {
                return await mockAssistantHandler.sendChatMessage({ question, pumpId, context });
            },
            'sendChatMessage',
            true
        );
    },

    /**
     * Fetch OEM reference technical documents available for RAG grounding
     */
    getTechnicalDocuments: async () => {
        return withMockFallback(
            async () => {
                const response = await apiClient.get(ENDPOINTS.ASSISTANT.DOCUMENTS);
                return response.data;
            },
            async () => {
                return {
                    success: true,
                    data: RAG_TECHNICAL_DOCUMENTS
                };
            },
            'getTechnicalDocuments'
        );
    }
};

export default assistantService;
