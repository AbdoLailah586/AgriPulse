-- =====================================================================
-- AgriPulse Clean Production Seed (ZERO FAKE OPERATIONAL DATA)
-- Initializes only RBAC Roles, SuperAdmin user, Base Sector container,
-- Default ISO 10816 Thresholds, Site Customizations, and Nav Controls.
-- Pumps, Telemetry, Alerts, Work Orders, CV Scans & Visitors start at 0!
-- =====================================================================

-- 1. Roles
INSERT INTO roles (id, name, display_name_ar, display_name_en, description) VALUES
(1, 'SUPER_ADMIN', 'مسؤول النظام الأعلى', 'Super Administrator', 'Full system access, visitor analytics, billing, and server configuration'),
(2, 'OPERATIONS_ADMIN', 'مدير التشغيل والداشبورد', 'Operations Administrator', 'Fleet management, UI customization, and work order assignment'),
(3, 'RELIABILITY_ENGINEER', 'مهندس اعتمادية وميكانيكا', 'Lead Reliability Engineer', 'ISO 10816 vibration analysis, RUL diagnostics, and AI Copilot'),
(4, 'AGRONOMIST', 'مهندس زراعي وشبكات ري', 'Irrigation Agronomist', 'Sector management, hydraulic quotas, and field vision scans'),
(5, 'MAINTENANCE_TECH', 'فني صيانة ميداني', 'Field Maintenance Technician', 'Work order execution and LOTO safety protocols'),
(6, 'VIEWER', 'مراقب / زائر', 'System Viewer', 'Read-only access to dashboards and reports')
ON CONFLICT (id) DO NOTHING;

-- 2. Primary SuperAdmin Account (Password: AgriPulseAdmin!2026 — PBKDF2-SHA256)
INSERT INTO users (
    id, email, password_hash, full_name, role_id, is_active, is_verified,
    plan_tier, billing_status, monthly_price_usd, permissions_json, user_settings_json
) VALUES (
    'a0000000-0000-0000-0000-000000000001',
    'admin@agripulse.ai',
    'pbkdf2_sha256$200000$agripulse_admin_salt_2026$06fe55d1a9a2fdd038c5cec14d5a7ec31c4cc05f3127b3a99db0efca5ce7bf7e',
    'Abdo — Platform SuperAdmin',
    1,
    TRUE,
    TRUE,
    'ENTERPRISE',
    'ACTIVE',
    0.00,
    '{"canControlPumps": true, "canExportData": true, "canUseRAG": true, "canUseVision": true, "canEditThresholds": true, "canAccessAdmin": true, "maxPumps": 999}'::jsonb,
    '{"language": "ar", "notifications": true, "theme": "living_intelligence", "refreshIntervalMs": 3000}'::jsonb
)
ON CONFLICT (email) DO UPDATE SET
    password_hash = EXCLUDED.password_hash,
    role_id = 1,
    is_active = TRUE,
    permissions_json = EXCLUDED.permissions_json;

-- 3. Primary Physical Rig Sector Container (empty until live ESP32 packets arrive)
INSERT INTO irrigation_sectors (id, name, irrigation_type, area_hectares, target_crops, nominal_pressure_bar, nominal_flow_lpm) VALUES
('sector-delta-7', 'Primary Live Rig Sector', 'ESP32 Edge Telemetry Rig', 0.00, 'Live Crop & Pump Rig', 0.00, 0.00)
ON CONFLICT (id) DO NOTHING;

-- 4. Admin Profile & Notification Preferences
INSERT INTO user_profiles (user_id, job_title, assigned_sector_id, preferred_language, theme_mode) VALUES
('a0000000-0000-0000-0000-000000000001', 'Platform Administrator', 'sector-delta-7', 'ar', 'living_intelligence')
ON CONFLICT (user_id) DO NOTHING;

INSERT INTO user_notification_preferences (user_id, email_critical_alerts, email_warning_alerts, sms_emergency_alerts, push_notifications) VALUES
('a0000000-0000-0000-0000-000000000001', TRUE, TRUE, TRUE, TRUE)
ON CONFLICT (user_id) DO NOTHING;

-- 5. System Thresholds (ISO 10816-3 Hardware Defaults)
INSERT INTO system_thresholds (
    id, vibration_warning_mm_s, vibration_critical_mm_s,
    temp_warning_c, temp_critical_c, suction_pressure_min_bar,
    sampling_rate_ms, alert_email, webhook_url, auto_create_work_orders
) VALUES (
    1, 4.50, 7.10, 75.00, 90.00, 0.50, 5000,
    'admin@agripulse.ai', '', TRUE
) ON CONFLICT (id) DO NOTHING;

-- 6. Default Site Customizations (Controlled from /admin)
INSERT INTO site_customizations (
    id, site_title, site_tagline, primary_color, accent_color,
    banner_enabled, banner_text, banner_type, maintenance_mode,
    allow_public_signup, show_demo_login, enable_cookie_tracker, cookie_banner_enabled,
    enable_ai_copilot, enable_field_vision, enable_work_orders, enable_live_controls,
    default_language, support_email, footer_text
) VALUES (
    1, 'AgriPulse', 'Living Intelligence for Smart Irrigation', '#173F35', '#C7F36B',
    FALSE, '', 'INFO', FALSE,
    TRUE, FALSE, TRUE, TRUE,
    TRUE, TRUE, TRUE, TRUE,
    'en', 'admin@agripulse.ai', 'AgriPulse Cyber-Physical Platform — Live Telemetry'
) ON CONFLICT (id) DO NOTHING;

-- 7. UI Navigation Items (Dynamic Sidebar Controls)
INSERT INTO ui_navigation_items (id, title_ar, title_en, route_path, icon_name, sort_order, is_visible, required_role) VALUES
('nav_overview', 'نظرة عامة على الأسطول', 'Overview', '/', 'LayoutDashboard', 1, TRUE, 'VIEWER'),
('nav_operations', 'العمليات والمضخات الحية', 'Live Operations', '/operations', 'Activity', 2, TRUE, 'VIEWER'),
('nav_predictive', 'الذكاء التنبؤي وعمر المضخة', 'Predictive Intelligence', '/predictive', 'BrainCircuit', 3, TRUE, 'VIEWER'),
('nav_diagnostics', 'المساعد الذكي والتشخيص RAG', 'AI Diagnostics', '/diagnostics', 'Sparkles', 4, TRUE, 'VIEWER'),
('nav_field_vision', 'رؤية الحاسوب وصحة المحاصيل', 'Field Vision', '/field-vision', 'ScanEye', 5, TRUE, 'VIEWER'),
('nav_assets', 'سجل أصول المضخات', 'Pump Assets', '/assets', 'Layers', 6, TRUE, 'VIEWER'),
('nav_maintenance', 'تذاكر الصيانة وإجراءات السلامة', 'Maintenance', '/maintenance', 'Wrench', 7, TRUE, 'VIEWER'),
('nav_analytics', 'الرسوم البيانية والتحليلات', 'Analytics', '/analytics', 'BarChart3', 8, TRUE, 'VIEWER'),
('nav_settings', 'إعدادات المنصة ومعايرة ISO', 'Settings', '/settings', 'Settings', 9, TRUE, 'OPERATIONS_ADMIN'),
('nav_admin', 'لوحة تحكم الأدمن والتحليلات', 'Admin Dashboard', '/admin', 'Shield', 10, TRUE, 'SUPER_ADMIN')
ON CONFLICT (id) DO NOTHING;

-- 8. Fleet KPI Targets
INSERT INTO fleet_kpi_targets (id, target_monthly_power_kwh, target_monthly_water_m3, max_allowed_downtime_hours, target_fleet_health_score) VALUES
(1, 450000.00, 1200000.00, 12.00, 85)
ON CONFLICT (id) DO NOTHING;
