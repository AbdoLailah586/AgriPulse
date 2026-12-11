import React from 'react';
import { Navigate, Outlet } from 'react-router-dom';
import authService from '../services/api/authService';

/**
 * Strict Admin-Only Route Guard.
 * Rejects unauthenticated users -> /login and non-admin roles -> /.
 */
export default function AdminRoute() {
    const user = authService.getCurrentUser();
    if (!user) {
        return <Navigate to="/login" replace />;
    }
    if (!authService.isAdmin(user)) {
        return <Navigate to="/" replace />;
    }
    return <Outlet />;
}
