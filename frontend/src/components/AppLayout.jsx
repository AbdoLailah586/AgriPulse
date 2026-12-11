import React, { useState } from 'react';
import { Outlet } from 'react-router-dom';
import Sidebar from './Sidebar';
import TopNavbar from './TopNavbar';
import MobileBottomNav from './MobileBottomNav';
import MobileMoreDrawer from './MobileMoreDrawer';
import OnboardingModal from './OnboardingModal';
import RadarInvestigationModal from './radar/RadarInvestigationModal';
import { useSiteConfig } from '../context/SiteConfigContext';
import { AlertTriangle, Megaphone } from 'lucide-react';

const AppLayout = () => {
    const { customizations } = useSiteConfig();
    const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
    const [selectedSector, setSelectedSector] = useState(null);
    const [investigationAlertId, setInvestigationAlertId] = useState(null);
    const [isMoreOpen, setIsMoreOpen] = useState(false);
    const [isOnboardingOpen, setIsOnboardingOpen] = useState(false);

    return (
        <div className="min-h-screen bg-[#F6F5EF] flex flex-col md:flex-row relative">
            <Sidebar
                isCollapsed={isSidebarCollapsed}
                onToggleCollapse={() => setIsSidebarCollapsed(!isSidebarCollapsed)}
            />

            <div
                className="flex-1 flex flex-col min-w-0 transition-all duration-200"
                style={{
                    marginLeft:
                        typeof window !== 'undefined' && window.innerWidth >= 768
                            ? isSidebarCollapsed
                                ? '68px'
                                : '240px'
                            : 0,
                }}
            >
                {customizations?.bannerEnabled && customizations?.bannerText && (
                    <div className="bg-[#173F35] text-[#C7F36B] px-4 py-1.5 text-xs font-semibold flex items-center justify-center gap-2 text-center">
                        <Megaphone size={13} className="shrink-0" />
                        <span>{customizations.bannerText}</span>
                    </div>
                )}

                {customizations?.maintenanceMode && (
                    <div className="bg-[#FDF4E6] border-b border-[#F5D8A3] text-[#925805] px-4 py-1.5 text-xs font-bold flex items-center justify-center gap-2 text-center">
                        <AlertTriangle size={13} className="shrink-0" />
                        <span>Scheduled Platform Maintenance Active — Some non-essential operations may be restricted.</span>
                    </div>
                )}

                <TopNavbar
                    selectedSector={selectedSector}
                    onSelectSector={setSelectedSector}
                    onInvestigateAlert={(id) => setInvestigationAlertId(id)}
                    onOpenOnboarding={() => setIsOnboardingOpen(true)}
                />

                <main className="flex-1 p-4 sm:p-6 md:p-8 pb-24 md:pb-8 overflow-y-auto">
                    <Outlet
                        context={{
                            selectedSector,
                            onSelectSector: setSelectedSector,
                            onInvestigateAlert: (id) => setInvestigationAlertId(id),
                            onOpenOnboarding: () => setIsOnboardingOpen(true),
                        }}
                    />
                </main>
            </div>

            <MobileBottomNav onOpenMore={() => setIsMoreOpen(true)} isMoreOpen={isMoreOpen} />

            <MobileMoreDrawer
                isOpen={isMoreOpen}
                onClose={() => setIsMoreOpen(false)}
                onOpenOnboarding={() => setIsOnboardingOpen(true)}
            />

            <OnboardingModal isOpen={isOnboardingOpen} onClose={() => setIsOnboardingOpen(false)} />

            {investigationAlertId && (
                <RadarInvestigationModal
                    alertId={investigationAlertId}
                    onClose={() => setInvestigationAlertId(null)}
                />
            )}
        </div>
    );
};

export default AppLayout;
