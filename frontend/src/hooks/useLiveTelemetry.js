import { useEffect, useRef, useState } from 'react';
import { WS_BASE_URL } from '../services/api/config';

/**
 * Live WebSocket subscriber for ESP32 / ML telemetry and real-time critical alerts.
 */
export function useLiveTelemetry({ onTelemetry, onAlert } = {}) {
    const [wsStatus, setWsStatus] = useState('connecting'); // connecting | live | reconnecting
    const [lastPacket, setLastPacket] = useState(null);
    const [latestFieldEnv, setLatestFieldEnv] = useState(null);
    const [livePacketsCount, setLivePacketsCount] = useState(0);

    const onTelemetryRef = useRef(onTelemetry);
    const onAlertRef = useRef(onAlert);
    onTelemetryRef.current = onTelemetry;
    onAlertRef.current = onAlert;

    useEffect(() => {
        let telemetryWs = null;
        let alertsWs = null;
        let closed = false;
        let retryTimer = null;

        const connect = () => {
            if (closed) return;
            try {
                telemetryWs = new WebSocket(`${WS_BASE_URL}/ws/telemetry`);
                telemetryWs.onopen = () => {
                    if (!closed) setWsStatus('live');
                };
                telemetryWs.onmessage = (ev) => {
                    try {
                        const msg = JSON.parse(ev.data);
                        if (msg?.type === 'TELEMETRY_UPDATE') {
                            setLastPacket(msg);
                            setLivePacketsCount((c) => c + 1);
                            if (msg.fieldEnvironment) {
                                setLatestFieldEnv(msg.fieldEnvironment);
                            }
                            if (onTelemetryRef.current) onTelemetryRef.current(msg);
                        }
                    } catch (e) {}
                };
                telemetryWs.onerror = () => {
                    if (!closed) setWsStatus('reconnecting');
                };
                telemetryWs.onclose = () => {
                    if (!closed) {
                        setWsStatus('reconnecting');
                        retryTimer = setTimeout(connect, 4000);
                    }
                };

                alertsWs = new WebSocket(`${WS_BASE_URL}/ws/alerts`);
                alertsWs.onmessage = (ev) => {
                    try {
                        const msg = JSON.parse(ev.data);
                        if (onAlertRef.current) onAlertRef.current(msg);
                    } catch (e) {}
                };
            } catch (e) {
                setWsStatus('reconnecting');
                retryTimer = setTimeout(connect, 5000);
            }
        };

        connect();

        return () => {
            closed = true;
            if (retryTimer) clearTimeout(retryTimer);
            try { telemetryWs?.close(); } catch (e) {}
            try { alertsWs?.close(); } catch (e) {}
        };
    }, []);

    return {
        wsStatus,
        lastPacket,
        latestFieldEnv,
        livePacketsCount,
    };
}

export default useLiveTelemetry;
