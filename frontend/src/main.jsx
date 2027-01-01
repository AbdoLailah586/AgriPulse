import React from 'react';
import ReactDOM from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import './i18n';
import './index.css';
import App from './App';
import AppErrorBoundary from './components/AppErrorBoundary';
import { installClientWatchdog } from './utils/clientWatchdog';

installClientWatchdog();

ReactDOM.createRoot(document.getElementById('root')).render(
    <React.StrictMode>
        <AppErrorBoundary>
            <BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
                <App />
            </BrowserRouter>
        </AppErrorBoundary>
    </React.StrictMode>
);
