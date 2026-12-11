import alertService from './api/alertService';

const radarService = {
    getAlerts: async (params = {}) => alertService.getAlerts(params),

    getInvestigation: async (id) => {
        const res = await alertService.getAlerts({ id });
        const list = res?.alerts || res?.data || [];
        const found = list.find((a) => String(a.id) === String(id)) || list[0] || null;
        return {
            success: true,
            alert: found,
            investigation: found
                ? {
                      category: { name: found.pumpId || 'Live Rig' },
                      summary: {
                          percentageIncrease: 0,
                          difference: 0,
                          currentPeriod: 'Live Reading',
                          previousPeriod: 'Baseline',
                      },
                      details: found.message || found.summary || '',
                  }
                : null,
        };
    },

    markAsRead: async (id) => alertService.markAsRead(id),
    markAllAsRead: async () => alertService.markAllAsRead(),
    dismissAlert: async (id) => alertService.dismissAlert(id),
    triggerScan: async () => alertService.triggerScan(),
};

export default radarService;
