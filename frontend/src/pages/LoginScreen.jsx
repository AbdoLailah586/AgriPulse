import React, { useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import authService from '../services/api/authService';
import analyticsService from '../services/api/analyticsService';
import { useSiteConfig } from '../context/SiteConfigContext';
import AgriPulseBrandMark from '../components/AgriPulseBrandMark';
import { Lock, Mail, User, ArrowRight, ShieldCheck, Eye, KeyRound } from 'lucide-react';

const LoginScreen = () => {
    const { customizations } = useSiteConfig();
    const allowRegistration = customizations?.allowPublicSignup !== false;
    const requireLogin = Boolean(customizations?.customConfig?.requireLogin);
    const googleClientId = String(
        import.meta.env.VITE_GOOGLE_CLIENT_ID || customizations?.googleClientId || ''
    ).trim();

    const [mode, setMode] = useState('signin'); // 'signin' | 'signup' | 'totp' | 'reset'
    const [name, setName] = useState('');
    const [email, setEmail] = useState('');
    const [password, setPassword] = useState('');
    const [totpCode, setTotpCode] = useState('');
    const [challengeToken, setChallengeToken] = useState('');
    const [resetToken, setResetToken] = useState('');
    const [newPassword, setNewPassword] = useState('');
    const [resetSent, setResetSent] = useState(false);

    // Privacy & Explicit Opt-In consent states (never pre-checked for tracking/marketing!)
    const [birthConfirmed, setBirthConfirmed] = useState(true);
    const [consentAnalytics, setConsentAnalytics] = useState(false);
    const [consentMarketing, setConsentMarketing] = useState(false);

    const [error, setError] = useState('');
    const [infoMsg, setInfoMsg] = useState('');
    const [loading, setLoading] = useState(false);
    const [googleReady, setGoogleReady] = useState(false);
    const googleBtnRef = useRef(null);

    const navigate = useNavigate();

    const finishLoginNavigation = (res) => {
        if (authService.isAdmin(res?.user)) {
            navigate('/admin');
        } else {
            navigate('/');
        }
    };

    const handleGoogleCredentialResponse = async (response) => {
        if (!response?.credential) return;
        setError('');
        setLoading(true);
        try {
            const res = await authService.loginWithGoogle(response.credential);
            if (res?.requiresTotp) {
                setChallengeToken(res.challengeToken || '');
                setMode('totp');
                return;
            }
            analyticsService.trackAction('user_google_login', '/login', {});
            finishLoginNavigation(res);
        } catch (err) {
            const detail = err?.response?.data?.detail || err?.userMessage;
            setError(detail || 'Google Sign-In verification failed.');
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        if (!googleClientId || (mode !== 'signin' && mode !== 'signup')) return;
        let cancelled = false;

        const initGsi = () => {
            if (cancelled || !window.google?.accounts?.id || !googleBtnRef.current) return;
            try {
                window.google.accounts.id.initialize({
                    client_id: googleClientId,
                    callback: handleGoogleCredentialResponse,
                });
                googleBtnRef.current.replaceChildren();
                window.google.accounts.id.renderButton(googleBtnRef.current, {
                    theme: 'outline',
                    size: 'large',
                    width: '100%',
                    text: 'continue_with',
                    shape: 'pill',
                });
                setGoogleReady(true);
            } catch {
                setGoogleReady(false);
            }
        };

        if (window.google?.accounts?.id) {
            initGsi();
        } else {
            let script = document.getElementById('agripulse-gsi-sdk');
            if (!script) {
                script = document.createElement('script');
                script.id = 'agripulse-gsi-sdk';
                script.src = 'https://accounts.google.com/gsi/client';
                script.async = true;
                script.defer = true;
                document.head.appendChild(script);
            }
            script.addEventListener('load', initGsi);
            return () => {
                cancelled = true;
                script?.removeEventListener('load', initGsi);
            };
        }
        return () => {
            cancelled = true;
        };
    }, [googleClientId, mode]);

    const handleSubmit = async (e) => {
        e.preventDefault();
        setError('');
        setInfoMsg('');
        setLoading(true);

        try {
            if (mode === 'totp') {
                const res = await authService.verifyTotpLogin(totpCode, challengeToken);
                analyticsService.trackAction('user_2fa_verified', '/login', {});
                finishLoginNavigation(res);
                return;
            }

            if (mode === 'reset') {
                if (!resetSent) {
                    const r = await authService.requestPasswordReset(email);
                    setResetSent(true);
                    setInfoMsg(r?.message || 'Reset instruction logged.');
                } else {
                    const r = await authService.confirmPasswordReset(resetToken, newPassword);
                    setInfoMsg(r?.message || 'Password updated. Sign in cleanly.');
                    setMode('signin');
                    setResetSent(false);
                }
                return;
            }

            if (mode === 'signup' && allowRegistration) {
                const res = await authService.register(name, email, password, {
                    consentAnalytics,
                    consentMarketing,
                    consentAiTraining: false,
                    birthConfirmed,
                });
                if (consentAnalytics) {
                    analyticsService.setCookieConsent('ACCEPTED');
                }
                analyticsService.trackAction('user_register', '/login', {});
                finishLoginNavigation(res);
            } else {
                const res = await authService.login(email, password);
                if (res?.requiresTotp) {
                    setChallengeToken(res.challengeToken || '');
                    setMode('totp');
                    return;
                }
                analyticsService.trackAction('user_login', '/login', {});
                finishLoginNavigation(res);
            }
        } catch (err) {
            const detail = err?.response?.data?.detail || err?.response?.data?.message || err?.userMessage;
            setError(detail || 'Authentication failed or rate limit reached.');
        } finally {
            setLoading(false);
        }
    };

    return (
        <main className="min-h-screen bg-[#F6F5EF] flex items-center justify-center p-4 selection:bg-[#C7F36B] selection:text-[#173F35]">
            <div className="w-full max-w-md bg-white border border-[#D8D7CD] rounded-3xl shadow-xl overflow-hidden flex flex-col">
                <div className="bg-[#102D27] p-8 text-center text-white border-b border-[#1C4B40] relative overflow-hidden">
                    <div className="absolute top-0 right-0 w-36 h-36 bg-[#C7F36B]/10 rounded-full blur-2xl pointer-events-none" />
                    <div className="flex justify-center mb-3">
                        <AgriPulseBrandMark size={48} showText={false} />
                    </div>
                    <h1 className="text-2xl font-extrabold tracking-tight text-white">
                        {customizations?.siteTitle || 'AgriPulse'}
                    </h1>
                    <p className="text-xs text-[#A0ABA4] mt-1 font-mono tracking-wider uppercase">
                        {customizations?.siteTagline || 'Living Intelligence for Smart Irrigation'}
                    </p>
                </div>

                <div className="p-6 sm:p-8 space-y-4">
                    {(mode === 'signin' || mode === 'signup') && allowRegistration && (
                        <div className="flex rounded-xl bg-[#FAF9F5] p-1 border border-[#E6E5DC]">
                            <button
                                type="button"
                                onClick={() => { setMode('signin'); setError(''); setInfoMsg(''); }}
                                className={`flex-1 py-2 text-xs font-bold rounded-lg transition-all ${
                                    mode === 'signin' ? 'bg-[#173F35] text-white shadow-xs' : 'text-[#858A80] hover:text-[#252B28]'
                                }`}
                            >
                                Sign In
                            </button>
                            <button
                                type="button"
                                onClick={() => { setMode('signup'); setError(''); setInfoMsg(''); }}
                                className={`flex-1 py-2 text-xs font-bold rounded-lg transition-all ${
                                    mode === 'signup' ? 'bg-[#173F35] text-white shadow-xs' : 'text-[#858A80] hover:text-[#252B28]'
                                }`}
                            >
                                Create Account
                            </button>
                        </div>
                    )}

                    {error && (
                        <div role="alert" className="p-3 bg-[#FDECEC] border border-[#F8B4B1] rounded-xl text-xs text-[#9E1F1A] font-semibold">
                            {error}
                        </div>
                    )}
                    {infoMsg && (
                        <div role="status" className="p-3 bg-[#DCE7D8] border border-[#B5CDB0] rounded-xl text-xs text-[#173F35] font-semibold">
                            {infoMsg}
                        </div>
                    )}

                    {/* Continue with Google (Google Identity Services) */}
                    {(mode === 'signin' || mode === 'signup') && (
                        <div className="space-y-2">
                            {googleClientId ? (
                                <div ref={googleBtnRef} className="w-full min-h-[40px] flex justify-center" />
                            ) : null}
                            {!googleReady && (
                                <button
                                    type="button"
                                    onClick={() =>
                                        setInfoMsg(
                                            googleClientId
                                                ? 'Loading Google Sign-In...'
                                                : 'تسجيل الدخول بحساب جوجل جاهز برمجياً: أضف VITE_GOOGLE_CLIENT_ID في Vercel و GOOGLE_CLIENT_ID في Railway لتفعيله فورياً.'
                                        )
                                    }
                                    className="w-full py-2.5 px-4 rounded-xl border border-[#D8D7CD] bg-white hover:bg-[#FAF9F5] text-[#252B28] text-xs font-bold flex items-center justify-center gap-2 transition-colors"
                                >
                                    <svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true">
                                        <path fill="#EA4335" d="M12 10.2v3.9h5.4c-.2 1.3-1.6 3.9-5.4 3.9-3.3 0-6-2.7-6-6s2.7-6 6-6c1.9 0 3.1.8 3.8 1.5l2.6-2.5C16.7 3.4 14.6 2.5 12 2.5 6.8 2.5 2.5 6.8 2.5 12S6.8 21.5 12 21.5c6.9 0 9.1-4.8 9.1-7.3 0-.5-.1-.9-.1-1.3H12z" />
                                    </svg>
                                    <span>Continue with Google / الدخول بحساب جوجل</span>
                                </button>
                            )}
                            <div className="relative flex items-center py-1">
                                <div className="flex-grow border-t border-[#E6E5DC]" />
                                <span className="shrink mx-3 text-[0.65rem] uppercase font-mono text-[#858A80]">or email</span>
                                <div className="flex-grow border-t border-[#E6E5DC]" />
                            </div>
                        </div>
                    )}

                    <form onSubmit={handleSubmit} className="space-y-3.5 text-xs">
                        {mode === 'totp' && (
                            <div className="space-y-3">
                                <div className="flex items-center gap-2 text-[#173F35] font-bold">
                                    <KeyRound size={16} />
                                    <span>Two-Factor Authentication (2FA Required)</span>
                                </div>
                                <input
                                    type="text"
                                    required
                                    pattern="\d{6}"
                                    maxLength={6}
                                    value={totpCode}
                                    onChange={(e) => setTotpCode(e.target.value)}
                                    placeholder="6-digit authenticator code"
                                    className="w-full p-3 rounded-xl border border-[#D8D7CD] font-mono text-center text-base tracking-widest"
                                />
                                <button
                                    type="button"
                                    onClick={() => { setMode('signin'); setTotpCode(''); setChallengeToken(''); }}
                                    className="text-[#858A80] underline text-xs"
                                >
                                    Back to password login
                                </button>
                            </div>
                        )}

                        {mode === 'reset' && (
                            <div className="space-y-3">
                                <div>
                                    <label className="block font-bold text-[#252B28] mb-1">Account Email</label>
                                    <input
                                        type="email"
                                        required
                                        value={email}
                                        onChange={(e) => setEmail(e.target.value)}
                                        placeholder="name@company.com"
                                        className="w-full p-2.5 rounded-xl border border-[#D8D7CD]"
                                    />
                                </div>
                                {resetSent && (
                                    <>
                                        <input
                                            type="text"
                                            required
                                            value={resetToken}
                                            onChange={(e) => setResetToken(e.target.value)}
                                            placeholder="Reset token"
                                            className="w-full p-2.5 rounded-xl border border-[#D8D7CD] font-mono"
                                        />
                                        <input
                                            type="password"
                                            required
                                            minLength={8}
                                            value={newPassword}
                                            onChange={(e) => setNewPassword(e.target.value)}
                                            placeholder="New password (min 8 chars + number)"
                                            className="w-full p-2.5 rounded-xl border border-[#D8D7CD]"
                                        />
                                    </>
                                )}
                                <button
                                    type="button"
                                    onClick={() => { setMode('signin'); setResetSent(false); setError(''); }}
                                    className="text-[#858A80] underline text-xs"
                                >
                                    Back to Sign In
                                </button>
                            </div>
                        )}

                        {(mode === 'signin' || mode === 'signup') && (
                            <>
                                {mode === 'signup' && allowRegistration && (
                                    <div>
                                        <label className="block font-bold text-[#252B28] mb-1">Full Name</label>
                                        <div className="relative">
                                            <User size={15} className="absolute left-3 top-3 text-[#858A80]" />
                                            <input
                                                type="text"
                                                value={name}
                                                onChange={(e) => setName(e.target.value)}
                                                placeholder="Your full name"
                                                required
                                                className="w-full pl-9 pr-3 py-2.5 rounded-xl border border-[#D8D7CD] focus:outline-none focus:border-[#173F35]"
                                            />
                                        </div>
                                    </div>
                                )}

                                <div>
                                    <label className="block font-bold text-[#252B28] mb-1">Email Address</label>
                                    <div className="relative">
                                        <Mail size={15} className="absolute left-3 top-3 text-[#858A80]" />
                                        <input
                                            type="email"
                                            value={email}
                                            onChange={(e) => setEmail(e.target.value)}
                                            placeholder="name@company.com"
                                            required
                                            className="w-full pl-9 pr-3 py-2.5 rounded-xl border border-[#D8D7CD] focus:outline-none focus:border-[#173F35]"
                                        />
                                    </div>
                                </div>

                                <div>
                                    <div className="flex justify-between mb-1">
                                        <label className="font-bold text-[#252B28]">Password</label>
                                        {mode === 'signin' && (
                                            <button
                                                type="button"
                                                onClick={() => { setMode('reset'); setError(''); setInfoMsg(''); }}
                                                className="text-[0.68rem] text-[#173F35] hover:underline font-semibold"
                                            >
                                                Forgot Password?
                                            </button>
                                        )}
                                    </div>
                                    <div className="relative">
                                        <Lock size={15} className="absolute left-3 top-3 text-[#858A80]" />
                                        <input
                                            type="password"
                                            value={password}
                                            onChange={(e) => setPassword(e.target.value)}
                                            placeholder={mode === 'signup' ? 'Min 8 chars with letter & number' : '••••••••••••'}
                                            required
                                            minLength={mode === 'signup' ? 8 : 6}
                                            className="w-full pl-9 pr-3 py-2.5 rounded-xl border border-[#D8D7CD] focus:outline-none focus:border-[#173F35]"
                                        />
                                    </div>
                                </div>

                                {mode === 'signup' && (
                                    <div className="space-y-1.5 pt-1 text-[0.7rem] text-[#4A524D]">
                                        <label className="flex items-start gap-2 cursor-pointer">
                                            <input type="checkbox" required checked={birthConfirmed} onChange={(e) => setBirthConfirmed(e.target.checked)} className="mt-0.5 accent-[#173F35]" />
                                            <span>I confirm I am 18+ or authorized by an agricultural operator.</span>
                                        </label>
                                        <label className="flex items-start gap-2 cursor-pointer">
                                            <input type="checkbox" checked={consentAnalytics} onChange={(e) => setConsentAnalytics(e.target.checked)} className="mt-0.5 accent-[#173F35]" />
                                            <span>Optional: Enable telemetry analytics cookies (can revoke anytime).</span>
                                        </label>
                                        <label className="flex items-start gap-2 cursor-pointer">
                                            <input type="checkbox" checked={consentMarketing} onChange={(e) => setConsentMarketing(e.target.checked)} className="mt-0.5 accent-[#173F35]" />
                                            <span>Optional: Receive product & alert updates by email.</span>
                                        </label>
                                    </div>
                                )}
                            </>
                        )}

                        <button
                            type="submit"
                            disabled={loading}
                            className="w-full py-3 rounded-xl bg-[#173F35] text-white font-extrabold text-xs hover:bg-[#113129] flex items-center justify-center gap-2 shadow-xs transition-all active:scale-[0.99] mt-2"
                        >
                            <span>
                                {loading
                                    ? 'Processing...'
                                    : mode === 'totp'
                                        ? 'Verify 2FA Code'
                                        : mode === 'reset'
                                            ? (resetSent ? 'Confirm New Password' : 'Request Password Reset')
                                            : mode === 'signup'
                                                ? 'Create Account'
                                                : 'Sign In'}
                            </span>
                            <ArrowRight size={14} />
                        </button>
                    </form>

                    {!requireLogin && mode !== 'totp' && (
                        <button
                            type="button"
                            onClick={() => navigate('/')}
                            className="w-full py-2.5 px-4 rounded-xl bg-[#EFEFE7] hover:bg-[#E6E5DC] text-[#173F35] font-bold text-xs flex items-center justify-center gap-2 transition-colors"
                        >
                            <Eye size={14} />
                            <span>View Public Telemetry Dashboard (Guest)</span>
                        </button>
                    )}

                    <div className="pt-2 flex flex-col items-center gap-1.5 text-center">
                        <div className="inline-flex items-center gap-1.5 text-[0.68rem] text-[#858A80] font-mono">
                            <ShieldCheck size={12} className="text-[#173F35]" />
                            <span>Neon PostgreSQL HMAC + TOTP + Google Auth</span>
                        </div>
                        <div className="flex items-center gap-3 text-[0.68rem] text-[#858A80]">
                            <Link to="/privacy" className="hover:underline">Privacy Policy & 48h Report</Link>
                            <span>•</span>
                            <Link to="/terms" className="hover:underline">Terms</Link>
                        </div>
                    </div>
                </div>
            </div>
        </main>
    );
};

export default LoginScreen;
