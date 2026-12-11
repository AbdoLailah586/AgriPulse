import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import authService from '../services/api/authService';
import analyticsService from '../services/api/analyticsService';
import { useSiteConfig } from '../context/SiteConfigContext';
import AgriPulseBrandMark from '../components/AgriPulseBrandMark';
import { Lock, Mail, User, ArrowRight, ShieldCheck, Eye } from 'lucide-react';

const LoginScreen = () => {
    const { customizations } = useSiteConfig();
    const allowRegistration = customizations?.allowPublicSignup !== false;
    const requireLogin = Boolean(customizations?.customConfig?.requireLogin);

    const [isSignUp, setIsSignUp] = useState(false);
    const [name, setName] = useState('');
    const [email, setEmail] = useState('');
    const [password, setPassword] = useState('');
    const [error, setError] = useState('');
    const [loading, setLoading] = useState(false);

    const navigate = useNavigate();

    const handleSubmit = async (e) => {
        e.preventDefault();
        setError('');
        setLoading(true);

        try {
            let res;
            if (isSignUp && allowRegistration) {
                res = await authService.register(name, email, password);
                analyticsService.trackAction('user_register', '/login', { email });
            } else {
                res = await authService.login(email, password);
                analyticsService.trackAction('user_login', '/login', { email });
            }
            if (authService.isAdmin(res?.user)) {
                navigate('/admin');
            } else {
                navigate('/');
            }
        } catch (err) {
            const detail = err?.response?.data?.detail || err?.response?.data?.message || err?.userMessage;
            setError(detail || 'Invalid email or password, or authentication server unreachable.');
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="min-h-screen bg-[#F6F5EF] flex items-center justify-center p-4 selection:bg-[#C7F36B] selection:text-[#173F35]">
            <div className="w-full max-w-md bg-white border border-[#D8D7CD] rounded-3xl shadow-xl overflow-hidden flex flex-col">
                <div className="bg-[#102D27] p-8 text-center text-white border-b border-[#1C4B40] relative overflow-hidden">
                    <div className="absolute top-0 right-0 w-36 h-36 bg-[#C7F36B]/10 rounded-full blur-2xl pointer-events-none" />
                    <div className="flex justify-center mb-3">
                        <AgriPulseBrandMark size={48} showText={false} />
                    </div>
                    <h2 className="text-2xl font-extrabold tracking-tight text-white">
                        {customizations?.siteTitle || 'AgriPulse'}
                    </h2>
                    <p className="text-xs text-[#A0ABA4] mt-1 font-mono tracking-wider uppercase">
                        {customizations?.siteTagline || 'Living Intelligence for Smart Irrigation'}
                    </p>
                </div>

                <div className="p-6 sm:p-8 space-y-5">
                    {allowRegistration && (
                        <div className="flex rounded-xl bg-[#FAF9F5] p-1 border border-[#E6E5DC]">
                            <button
                                type="button"
                                onClick={() => { setIsSignUp(false); setError(''); }}
                                className={`flex-1 py-2 text-xs font-bold rounded-lg transition-all ${
                                    !isSignUp ? 'bg-[#173F35] text-white shadow-xs' : 'text-[#858A80] hover:text-[#252B28]'
                                }`}
                            >
                                Sign In
                            </button>
                            <button
                                type="button"
                                onClick={() => { setIsSignUp(true); setError(''); }}
                                className={`flex-1 py-2 text-xs font-bold rounded-lg transition-all ${
                                    isSignUp ? 'bg-[#173F35] text-white shadow-xs' : 'text-[#858A80] hover:text-[#252B28]'
                                }`}
                            >
                                Create Account
                            </button>
                        </div>
                    )}

                    {error && (
                        <div className="p-3 bg-[#FDECEC] border border-[#F8B4B1] rounded-xl text-xs text-[#9E1F1A]">
                            {error}
                        </div>
                    )}

                    <form onSubmit={handleSubmit} className="space-y-3.5 text-xs">
                        {isSignUp && allowRegistration && (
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
                                        className="w-full pl-9 pr-3 py-2.5 rounded-xl border border-[#D8D7CD] focus:outline-none focus:border-[#173F35] transition-colors"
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
                                    className="w-full pl-9 pr-3 py-2.5 rounded-xl border border-[#D8D7CD] focus:outline-none focus:border-[#173F35] transition-colors"
                                />
                            </div>
                        </div>

                        <div>
                            <label className="block font-bold text-[#252B28] mb-1">Password</label>
                            <div className="relative">
                                <Lock size={15} className="absolute left-3 top-3 text-[#858A80]" />
                                <input
                                    type="password"
                                    value={password}
                                    onChange={(e) => setPassword(e.target.value)}
                                    placeholder="••••••••••••"
                                    required
                                    minLength={6}
                                    className="w-full pl-9 pr-3 py-2.5 rounded-xl border border-[#D8D7CD] focus:outline-none focus:border-[#173F35] transition-colors"
                                />
                            </div>
                        </div>

                        <button
                            type="submit"
                            disabled={loading}
                            className="w-full py-3 rounded-xl bg-[#173F35] text-white font-extrabold text-xs hover:bg-[#113129] flex items-center justify-center gap-2 shadow-xs transition-all active:scale-[0.99] mt-2"
                        >
                            <span>{loading ? 'Authenticating...' : isSignUp ? 'Create Account' : 'Sign In'}</span>
                            <ArrowRight size={14} />
                        </button>
                    </form>

                    {!requireLogin && (
                        <button
                            type="button"
                            onClick={() => navigate('/')}
                            className="w-full py-2.5 px-4 rounded-xl bg-[#EFEFE7] hover:bg-[#E6E5DC] text-[#173F35] font-bold text-xs flex items-center justify-center gap-2 transition-colors"
                        >
                            <Eye size={14} />
                            <span>View Public Telemetry Dashboard (Guest)</span>
                        </button>
                    )}

                    <div className="pt-2 text-center">
                        <div className="inline-flex items-center gap-1.5 text-[0.68rem] text-[#858A80] font-mono">
                            <ShieldCheck size={12} className="text-[#173F35]" />
                            <span>Neon PostgreSQL HMAC Authentication</span>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    );
};

export default LoginScreen;
