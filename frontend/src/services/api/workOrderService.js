/**
 * AgriPulse Maintenance & Work Orders API Service
 * 
 * Handles field dispatch, technician assignment, spare parts requisitions,
 * and Lockout/Tagout (LOTO) safety checklists.
 */

import apiClient, { aiApiClient } from './apiClient';
import { ENDPOINTS } from './endpoints';
import { withMockFallback } from './config';
import { mockWorkOrderHandler } from '../../mocks/mockHandlers';

export const workOrderService = {
    /**
     * Generate formal AI Work Order via Railway RAG & FMEA service (/ai/work-order)
     */
    generateAIWorkOrder: async ({ pumpId, sensorDiagnostics } = {}) => {
        return withMockFallback(
            async () => {
                const body = {
                    pump_id: pumpId || 'P-04',
                    sensor_diagnostics: sensorDiagnostics || {
                        pump_id: pumpId || 'P-04',
                        status: 'CRITICAL',
                        attributed_sensor: 'sensor_13',
                        health_index_pct: 42.0,
                        risk_score: 0.412,
                        attribution_summary: {
                            attributed_sensor: 'sensor_13',
                            fault_category: 'MECHANICAL_COUPLING_ALIGNMENT',
                            hypothesis_title: 'Coupling Angular/Parallel Misalignment or Bearing Cavitation',
                            fmea_reference_file: 'fmea_coupling_misalignment_and_wear.md',
                            recommended_primary_action: 'Inspect coupling runout and suction strainer immediately.'
                        }
                    }
                };
                try {
                    const localRes = await apiClient.post('/ai/work-order', body);
                    return { success: true, data: localRes.data, isLiveAI: true };
                } catch (localErr) {
                    console.warn('[workOrderService] Local /ai/work-order unreachable, trying Railway:', localErr?.message);
                }
                const response = await aiApiClient.post('/ai/work-order', body);
                return {
                    success: true,
                    data: response.data,
                    isLiveAI: true
                };
            },
            async () => {
                return {
                    success: true,
                    data: {
                        work_order_id: `WO-${pumpId || 'P-04'}-AUTO`,
                        pump_id: pumpId || 'P-04',
                        generated_at: new Date().toISOString(),
                        urgency: 'CRITICAL — Immediate Inspection within 30m',
                        failure_diagnosis: 'Mechanical Anomaly - Coupling Misalignment & Bearing Degradation',
                        standards_reference: 'ISO 10816-3 Class II & ANSI/HI 9.6',
                        immediate_mitigation: [
                            'Trip and isolate pump from power grid immediately.',
                            'Notify operations to switch to backup secondary irrigation feed.'
                        ],
                        loto_safety_steps: [
                            'Perform Lockout/Tagout (LOTO) on primary 480V MCC breaker.',
                            'Verify zero energy state with calibrated multimeter.'
                        ],
                        inspection_checklist: [
                            'Inspect pump shaft alignment and coupling elastomeric insert.',
                            'Check bearings for excessive play, vibration, or thermal discoloration.',
                            'Examine impeller vanes for cavitation pitting.'
                        ],
                        required_parts_and_tools: [
                            'Replacement mechanical seal kit',
                            'Precision laser alignment tool',
                            'Digital vibration analyzer'
                        ],
                        estimated_downtime_hours: 4.0,
                        llm_generated: false
                    },
                    isLiveAI: false
                };
            },
            'generateAIWorkOrder',
            true
        );
    },
    /**
     * Fetch work orders list with optional status or pump filters
     */
    getWorkOrders: async (params = {}) => {
        return withMockFallback(
            async () => {
                const response = await apiClient.get(ENDPOINTS.WORK_ORDERS.LIST, { params });
                return response.data;
            },
            async () => {
                return await mockWorkOrderHandler.getWorkOrders(params);
            },
            'getWorkOrders'
        );
    },

    /**
     * Fetch work order details by ID
     */
    getWorkOrderById: async (id) => {
        return withMockFallback(
            async () => {
                const response = await apiClient.get(ENDPOINTS.WORK_ORDERS.DETAIL(id));
                return response.data;
            },
            async () => {
                const res = await mockWorkOrderHandler.getWorkOrders();
                const item = res.data?.find(o => o.id === id);
                if (!item) throw new Error(`Work order ${id} not found`);
                return { success: true, data: item };
            },
            `getWorkOrderById(${id})`
        );
    },

    /**
     * Create / Dispatch a new maintenance work order
     */
    createWorkOrder: async (orderData) => {
        return withMockFallback(
            async () => {
                const response = await apiClient.post(ENDPOINTS.WORK_ORDERS.CREATE, orderData);
                return response.data;
            },
            async () => {
                return await mockWorkOrderHandler.createWorkOrder(orderData);
            },
            'createWorkOrder'
        );
    },

    /**
     * Update an existing work order (status, technician, safety notes)
     */
    updateWorkOrder: async (id, updates) => {
        return withMockFallback(
            async () => {
                const response = await apiClient.put(ENDPOINTS.WORK_ORDERS.UPDATE(id), updates);
                return response.data;
            },
            async () => {
                return await mockWorkOrderHandler.updateWorkOrder(id, updates);
            },
            `updateWorkOrder(${id})`
        );
    },

    /**
     * Delete / Cancel a work order
     */
    deleteWorkOrder: async (id) => {
        return withMockFallback(
            async () => {
                const response = await apiClient.delete(ENDPOINTS.WORK_ORDERS.DELETE(id));
                return response.data;
            },
            async () => {
                return { success: true, message: `Work order ${id} cancelled successfully` };
            },
            `deleteWorkOrder(${id})`
        );
    }
};

export default workOrderService;
