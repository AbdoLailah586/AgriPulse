import { lazy, Suspense } from 'react';
import { Routes, Route, Navigate } from 'react-router-dom';
import ProtectedRoute from './components/ProtectedRoute';
import AdminRoute from './components/AdminRoute';
import ManagerLayout from './components/ManagerLayout';
import VisitorTracker from './components/VisitorTracker';
import { SiteConfigProvider } from './context/SiteConfigContext';
import LoginScreen from './pages/LoginScreen';
import AgriPulseBrandMark from './components/AgriPulseBrandMark';

const HomePage = lazy(() => import('./pages/HomePage'));
const LiveOperationsPage = lazy(() => import('./pages/LiveOperationsPage'));
const PredictiveIntelligencePage = lazy(() => import('./pages/PredictiveIntelligencePage'));
const AIDiagnosticsPage = lazy(() => import('./pages/AIDiagnosticsPage'));
const FieldVisionPage = lazy(() => import('./pages/FieldVisionPage'));
const PumpAssetsPage = lazy(() => import('./pages/PumpAssetsPage'));
const MaintenancePage = lazy(() => import('./pages/MaintenancePage'));
const AnalyticsPage = lazy(() => import('./pages/AnalyticsPage'));
const SettingsPage = lazy(() => import('./pages/SettingsPage'));
const AdminDashboardPage = lazy(() => import('./pages/AdminDashboardPage'));

const DocumentsLibrary = lazy(() => import('./pages/DocumentsLibrary'));
const DocsPage = lazy(() => import('./pages/DocsPage'));
const DocsViewer = lazy(() => import('./pages/DocsViewer'));

const LoadingFallback = () => (
    <div className="min-h-screen flex items-center justify-center bg-[#F6F5EF] text-[#173F35]">
        <div className="text-center flex flex-col items-center">
            <div className="relative mb-4 animate-pulse">
                <AgriPulseBrandMark size={56} showText={false} />
            </div>
            <div className="text-sm font-extrabold tracking-tight text-[#173F35]">AgriPulse</div>
            <div className="text-[0.68rem] tracking-widest uppercase font-mono text-[#858A80] mt-1">
                Synchronizing Live Telemetry...
            </div>
        </div>
    </div>
);

function App() {
    return (
        <SiteConfigProvider>
            <VisitorTracker />
            <Suspense fallback={<LoadingFallback />}>
                <Routes>
                    <Route path="/login" element={<LoginScreen />} />

                    <Route element={<ProtectedRoute />}>
                        <Route element={<ManagerLayout />}>
                            <Route path="/" element={<HomePage />} />
                            <Route path="/overview" element={<HomePage />} />

                            <Route path="/operations" element={<LiveOperationsPage />} />
                            <Route path="/transactions" element={<LiveOperationsPage />} />

                            <Route path="/predictive" element={<PredictiveIntelligencePage />} />
                            <Route path="/predictive-intelligence" element={<PredictiveIntelligencePage />} />

                            <Route path="/diagnostics" element={<AIDiagnosticsPage />} />
                            <Route path="/copilots" element={<AIDiagnosticsPage />} />
                            <Route path="/copilot" element={<AIDiagnosticsPage />} />

                            <Route path="/field-vision" element={<FieldVisionPage />} />

                            <Route path="/assets" element={<PumpAssetsPage />} />
                            <Route path="/pumps" element={<PumpAssetsPage />} />

                            <Route path="/maintenance" element={<MaintenancePage />} />
                            <Route path="/budgets-goals" element={<MaintenancePage />} />

                            <Route path="/analytics" element={<AnalyticsPage />} />
                            <Route path="/analytics/dashboards" element={<AnalyticsPage />} />

                            <Route path="/settings" element={<SettingsPage />} />

                            <Route path="/documents" element={<DocumentsLibrary />} />
                            <Route path="/docs" element={<DocsPage />} />
                            <Route path="/docs/:slug" element={<DocsViewer />} />

                            {/* Strict Admin-Only Route */}
                            <Route element={<AdminRoute />}>
                                <Route path="/admin" element={<AdminDashboardPage />} />
                            </Route>
                        </Route>
                    </Route>

                    <Route path="*" element={<Navigate to="/" replace />} />
                </Routes>
            </Suspense>
        </SiteConfigProvider>
    );
}

export default App;
