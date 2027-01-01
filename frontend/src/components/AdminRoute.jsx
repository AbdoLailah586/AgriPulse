import React, { useEffect, useState } from 'react';
import { Navigate, Outlet } from 'react-router-dom';
import authService from '../services/api/authService';
import PageShellSkeleton from './Skeletons';

/**
 * Strict Admin-Only Route Guard.
 * Always verifies session role & section permissions against Neon server (/auth/profile)
 * rather than trusting cached localStorage values.
 */
export default function AdminRoute() {
    const [checking, setChecking] = useState(true);
    const [verifiedUser, setVerifiedUser] = useState(() => authService.getCurrentUser());

    useEffect(() => {
        let mounted = true;
        const verify = async () => {
            const fresh = await authService.refreshProfile();
            if (mounted) {
                setVerifiedUser(fresh);
                setChecking(false);
            }
        };
        if (localStorage.getItem('token')) {
            verify();
        } else {
            setVerifiedUser(null);
            setChecking(false);
        }

        const onFocus = () => {
            if (localStorage.getItem('token')) verify();
        };
        window.addEventListener('focus', onFocus);
        return () => {
            mounted = false;
            window.removeEventListener('focus', onFocus);
        };
    }, []);

    if (checking) return <PageShellSkeleton />;
    if (!verifiedUser) return <Navigate to="/login" replace />;
    if (!authService.isAdmin(verifiedUser)) return <Navigate to="/" replace />;
    return <Outlet />;
}
