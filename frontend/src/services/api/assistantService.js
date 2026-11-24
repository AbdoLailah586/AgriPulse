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
                // 1. Attempt live Railway AI microservice (/ai/chat)
                try {
                    const response = await aiApiClient.post('/ai/chat', {
                        user_query: question,
                        pump_id: pumpId || 'PUMP_001',
                        sensor_diagnostics: context || {}
                    });
                    if (response.data && (response.data.response || response.data.text)) {
                        return {
                            success: true,
                            text: response.data.response || response.data.text,
                            response: response.data.response || response.data.text,
                            model: response.data.model || 'llama-3.3-70b-versatile',
                            timestamp: response.data.timestamp || new Date().toISOString(),
                            dataProvenance: `LIVE_RAILWAY_${response.data.model || 'LLM'}`
                        };
                    }
                } catch (railwayErr) {
                    console.warn('[assistantService] Railway /ai/chat call failed, trying standard API Gateway:', railwayErr?.message);
                }

                // 2. Fallback to API Gateway (/assistant/chat)
                const fallbackResponse = await apiClient.post(ENDPOINTS.ASSISTANT.CHAT, {
                    question,
                    pumpId,
                    context
                });
                return fallbackResponse.data;
            },
            async () => {
                return await mockAssistantHandler.sendChatMessage({ question, pumpId, context });
            },
            'sendChatMessage',
            true // Force attempt real AI before mock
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
