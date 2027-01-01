import React from 'react';

export function DashboardCardSkeleton() {
    return (
        <div aria-hidden="true" className="agri-card space-y-3 overflow-hidden">
            <div className="flex items-center justify-between gap-2">
                <span className="h-3 w-24 rounded-full agri-skeleton-block" />
                <span className="h-5 w-14 rounded-full agri-skeleton-block" />
            </div>
            <span className="block h-7 w-32 rounded-lg agri-skeleton-block" />
            <span className="block h-3 w-3/4 rounded-md agri-skeleton-block" />
        </div>
    );
}

export function CardGridSkeleton({ count = 4 }) {
    return (
        <div role="status" aria-label="Loading cards" className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
            <span className="sr-only">Loading telemetry overview...</span>
            {Array.from({ length: count }).map((_, idx) => (
                <DashboardCardSkeleton key={idx} />
            ))}
        </div>
    );
}

export function TableSkeleton({ rows = 5 }) {
    return (
        <div role="status" aria-label="Loading table rows" className="agri-card space-y-3">
            <span className="sr-only">Loading records...</span>
            <div className="h-5 w-48 rounded-md agri-skeleton-block mb-3" />
            {Array.from({ length: rows }).map((_, i) => (
                <div key={i} className="grid grid-cols-4 gap-3 py-2 border-b border-[#F0EFEA]">
                    <span className="h-4 rounded agri-skeleton-block" />
                    <span className="h-4 rounded agri-skeleton-block" />
                    <span className="h-4 rounded agri-skeleton-block" />
                    <span className="h-4 rounded agri-skeleton-block" />
                </div>
            ))}
        </div>
    );
}

export function PageShellSkeleton() {
    return (
        <div role="status" aria-label="Loading AgriPulse view" className="max-w-7xl mx-auto space-y-6 p-4 md:p-6">
            <span className="sr-only">Loading AgriPulse view...</span>
            <div className="space-y-2 border-b border-[#E6E5DC] pb-4">
                <div className="h-4 w-36 rounded-full agri-skeleton-block" />
                <div className="h-8 w-72 rounded-xl agri-skeleton-block" />
            </div>
            <CardGridSkeleton count={4} />
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                <div className="lg:col-span-2 h-72 rounded-2xl agri-skeleton-block" />
                <div className="h-72 rounded-2xl agri-skeleton-block" />
            </div>
        </div>
    );
}

export default PageShellSkeleton;
