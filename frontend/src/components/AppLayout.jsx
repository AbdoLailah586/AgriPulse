import React, { useState } from 'react';
import { Link, Outlet } from 'react-router-dom';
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

    const legal = customizations?.customConfig?.legalInfo || {};

    return (
        <div className="min-h-screen bg-[#F6F5EF] flex flex-col md:flex-row relative">
            <a href="#main-content" className="sr-only sr-only-focusable">
                Skip to main content
            </a>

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

                <main id="main-content" className="flex-1 p-4 sm:p-6 md:p-8 pb-24 md:pb-8 overflow-y-auto">
                    <Outlet
                        context={{
                            selectedSector,
                            onSelectSector: setSelectedSector,
                            onInvestigateAlert: (id) => setInvestigationAlertId(id),
                            onOpenOnboarding: () => setIsOnboardingOpen(true),
                        }}
                    />

                    {/* Legal, Compliance & 48h Breach Box Footer */}
                    <footer className="mt-10 pt-4 border-t border-[#E6E5DC] text-[0.7rem] text-[#858A80] flex flex-wrap items-center justify-between gap-3">
                        <div className="flex flex-wrap items-center gap-3">
                            <span>{customizations?.footerText || 'AgriPulse Smart Irrigation Platform'}</span>
                            {legal.commercialRegister && <span>CR: {legal.commercialRegister}</span>}
                            {legal.taxId && <span>Tax ID: {legal.taxId}</span>}
                        </div>
                        <div className="flex items-center gap-3 font-semibold text-[#173F35]">
                            <Link to="/privacy" className="hover:underline">Privacy & 48h Security Report</Link>
                            <Link to="/terms" className="hover:underline">Terms</Link>
                            <Link to="/settings" className="hover:underline">DSAR / My Data</Link>
                        </div>
                    </footer>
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
