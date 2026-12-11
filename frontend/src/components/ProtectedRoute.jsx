import React from 'react';
import { Navigate, Outlet } from 'react-router-dom';
import authService from '../services/api/authService';
import { useSiteConfig } from '../context/SiteConfigContext';

const ProtectedRoute = ({ allowedRoles = [], forceAuth = false }) => {
    const { customizations, loadingConfig } = useSiteConfig();
    const token = localStorage.getItem('token');
    const user = authService.getCurrentUser();

    const mustAuth = forceAuth || Boolean(customizations?.customConfig?.requireLogin);

    if (loadingConfig && forceAuth && (!token || !user)) {
        return <Navigate to="/login" replace />;
    }

    if (mustAuth && (!token || !user)) {
        if (!token && user) localStorage.removeItem('user');
        if (token && !user) localStorage.removeItem('token');
        return <Navigate to="/login" replace />;
    }

    if (allowedRoles.length > 0 && (!user || !allowedRoles.includes(user.role))) {
        return <Navigate to={user ? '/' : '/login'} replace />;
    }

    return <Outlet />;
};

export default ProtectedRoute;
