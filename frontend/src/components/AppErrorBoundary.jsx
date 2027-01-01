import React from 'react';
import { isStaleChunkLoadError, reportBoundaryCrash, tryReloadForStaleChunk } from '../utils/clientWatchdog';

export class AppErrorBoundary extends React.Component {
    constructor(props) {
        super(props);
        this.state = { failed: false, reloading: false };
    }

    static getDerivedStateFromError(error) {
        return {
            failed: true,
            reloading: isStaleChunkLoadError(error?.message || ''),
        };
    }

    componentDidCatch(error, info) {
        if (isStaleChunkLoadError(error?.message || '') && tryReloadForStaleChunk()) {
            this.setState({ reloading: true });
            return;
        }
        this.setState({ reloading: false });
        reportBoundaryCrash(error, info?.componentStack || '');
    }

    render() {
        if (!this.state.failed) return this.props.children;

        const isAr =
            typeof document !== 'undefined' &&
            (document.documentElement?.lang === 'ar' || document.documentElement?.dir === 'rtl');

        if (this.state.reloading) {
            return (
                <main dir={isAr ? 'rtl' : 'ltr'} className="min-h-screen flex items-center justify-center bg-[#F6F5EF] text-[#173F35] px-6">
                    <div role="status" className="max-w-md text-center space-y-3 bg-white border border-[#D8D7CD] rounded-2xl p-8 shadow-sm">
                        <h1 className="text-lg font-extrabold">{isAr ? 'جاري تحديث المنصة...' : 'Updating AgriPulse...'}</h1>
                        <p className="text-xs text-[#858A80]">
                            {isAr ? 'يتم تحميل أحدث نسخة متاحة من الواجهة تلقائياً.' : 'Loading the latest release build automatically.'}
                        </p>
                    </div>
                </main>
            );
        }

        return (
            <main dir={isAr ? 'rtl' : 'ltr'} className="min-h-screen flex items-center justify-center bg-[#F6F5EF] text-[#173F35] px-6">
                <div role="alert" className="max-w-md text-center space-y-4 bg-white border border-[#D8D7CD] rounded-2xl p-8 shadow-sm">
                    <h1 className="text-xl font-extrabold text-[#173F35]">
                        {isAr ? 'حدث خطأ غير متوقع في الواجهة' : 'Unable to Render View'}
                    </h1>
                    <p className="text-xs text-[#858A80] leading-relaxed">
                        {isAr
                            ? 'تم تسجيل الملاحظة وإشعار النظام تلقائياً. يمكنك إعادة تحميل الصفحة الآن.'
                            : 'This issue has been logged automatically to the monitoring system. Reload to restore live telemetry.'}
                    </p>
                    <button
                        type="button"
                        onClick={() => window.location.reload()}
                        className="px-5 py-2.5 rounded-xl bg-[#173F35] text-[#C7F36B] font-extrabold text-xs hover:bg-[#113129]"
                    >
                        {isAr ? 'إعادة تحميل الصفحة' : 'Reload Platform'}
                    </button>
                </div>
            </main>
        );
    }
}

export default AppErrorBoundary;
