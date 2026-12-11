import React, { useState, useEffect, useRef } from 'react';
import {
    Sparkles, Send, Bot, AlertTriangle,
    ShieldAlert, Copy, Check, RefreshCw, BookOpen, Terminal
} from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { assistantService, pumpService } from '../services/api';

const SUGGESTED_DIAGNOSTIC_QUESTIONS = [
    {
        title: 'ISO 10816 Zone Limits',
        prompt: 'What are the ISO 10816-3 Class II vibration thresholds for warning and mandatory emergency shutdown?',
    },
    {
        title: 'Cavitation Root Causes',
        prompt: 'How do low suction pressure and discharge throttling cause pump cavitation, and what sensor signature confirms it?',
    },
    {
        title: 'LOTO Safety Checklist',
        prompt: 'Provide the step-by-step Lockout/Tagout (LOTO) checklist before inspecting a motor coupling or mechanical seal.',
    },
];

const AIDiagnosticsPage = () => {
    const [pumps, setPumps] = useState([]);
    const [selectedPumpId, setSelectedPumpId] = useState('');
    const [ragDocs, setRagDocs] = useState([]);
    const [messages, setMessages] = useState([
        {
            id: 'msg-welcome',
            role: 'assistant',
            text: 'Welcome to **AgriPulse Technical AI Diagnostics**. Ask any question grounded in live Neon DB telemetry, ISO 10816 standards, and indexed OEM technical manuals.',
            timestamp: 'RAG Ready',
        },
    ]);
    const [inputQuery, setInputQuery] = useState('');
    const [isLoading, setIsLoading] = useState(false);
    const [aiGatewayError, setAiGatewayError] = useState(null);
    const [isCopied, setIsCopied] = useState(false);

    const chatEndRef = useRef(null);

    useEffect(() => {
        pumpService.getPumps().then((res) => {
            const list = Array.isArray(res?.data) ? res.data : [];
            setPumps(list);
            if (list.length > 0) setSelectedPumpId(list[0].id);
        }).catch(() => {});

        assistantService.getTechnicalDocuments().then((res) => {
            if (Array.isArray(res?.data)) setRagDocs(res.data);
        }).catch(() => {});
    }, []);

    useEffect(() => {
        chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    }, [messages, isLoading]);

    const selectedPump = pumps.find((p) => p.id === selectedPumpId) || null;

    const handleSendMessage = async (queryText) => {
        const textToSend = (queryText || inputQuery).trim();
        if (!textToSend || isLoading) return;

        setMessages((prev) => [
            ...prev,
            {
                id: `usr-${Date.now()}`,
                role: 'user',
                text: textToSend,
                timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
            },
        ]);
        setInputQuery('');
        setIsLoading(true);
        setAiGatewayError(null);

        try {
            const data = await assistantService.sendChatMessage({
                question: textToSend,
                pumpId: selectedPump?.id || 'GENERAL',
                context: selectedPump
                    ? { model: selectedPump.model, metrics: selectedPump.metrics, status: selectedPump.status, failureMode: selectedPump.failureMode }
                    : {},
            });

            const aiText = data.text || data.response || data.answer || JSON.stringify(data);
            setMessages((prev) => [
                ...prev,
                {
                    id: `ai-${Date.now()}`,
                    role: 'assistant',
                    text: aiText,
                    timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
                    dataProvenance: data.dataProvenance || data.model || 'LIVE_RAG_GATEWAY',
                },
            ]);
        } catch (err) {
            setAiGatewayError(err?.userMessage || err?.message || 'AI Gateway Service Error');
            setMessages((prev) => [
                ...prev,
                {
                    id: `err-${Date.now()}`,
                    role: 'system',
                    isError: true,
                    text: `Diagnostic Gateway Notice: ${err?.message || 'Could not reach LLM service'}.`,
                    timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
                },
            ]);
        } finally {
            setIsLoading(false);
        }
    };

    const copyReport = () => {
        const summary = selectedPump
            ? `Target: ${selectedPump.name}\nStatus: ${selectedPump.status}\nVibration: ${selectedPump.metrics?.vibrationRms ?? 0} mm/s\nTemp: ${selectedPump.metrics?.casingTemp ?? 0} C`
            : 'No pump telemetry active.';
        navigator.clipboard.writeText(summary);
        setIsCopied(true);
        setTimeout(() => setIsCopied(false), 2000);
    };

    return (
        <div className="max-w-7xl mx-auto space-y-6">
            <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 border-b border-[#E6E5DC] pb-4">
                <div>
                    <div className="flex items-center gap-2 mb-1">
                        <span className="text-[0.68rem] font-mono tracking-widest uppercase font-extrabold px-2 py-0.5 rounded bg-[#173F35] text-[#C7F36B]">
                            RAG TECHNICAL DIAGNOSTIC WORKSPACE
                        </span>
                        <span className="text-[0.68rem] font-mono px-2 py-0.5 rounded bg-[#DCE7D8] text-[#173F35] font-bold">
                            {ragDocs.length} INDEXED MANUALS
                        </span>
                    </div>
                    <h1 className="text-3xl font-extrabold text-[#173F35] tracking-tight">
                        AI Diagnostics & Root Cause Analysis
                    </h1>
                    <p className="text-sm text-[#858A80] mt-0.5">
                        Grounded in ChromaDB OEM manuals + live Neon PostgreSQL telemetry.
                    </p>
                </div>

                <div className="flex items-center gap-2">
                    <span className="text-xs font-semibold text-[#858A80]">Target Pump:</span>
                    <select
                        value={selectedPumpId}
                        onChange={(e) => setSelectedPumpId(e.target.value)}
                        className="px-3 py-1.5 rounded-md bg-white border border-[#D8D7CD] font-mono text-xs font-bold text-[#173F35]"
                    >
                        {pumps.length === 0 ? (
                            <option value="">No pumps online (General RAG)</option>
                        ) : (
                            pumps.map((p) => (
                                <option key={p.id} value={p.id}>
                                    {p.id} — {p.name} ({p.status})
                                </option>
                            ))
                        )}
                    </select>
                </div>
            </div>

            {aiGatewayError && (
                <div className="bg-[#FDECEC] border border-[#F8B4B1] rounded-md p-3 text-xs text-[#9E1F1A] flex items-center gap-2">
                    <AlertTriangle size={15} />
                    <span>{aiGatewayError}</span>
                </div>
            )}

            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
                {/* Chat Pane */}
                <div className="lg:col-span-7 bg-[#102D27] text-white rounded-lg border border-[#1C4B40] shadow-xl flex flex-col h-[700px] overflow-hidden">
                    <div className="px-5 py-3.5 border-b border-[#1C4B40] flex items-center justify-between bg-[#0B231E]">
                        <div className="flex items-center gap-2">
                            <Bot size={17} className="text-[#C7F36B]" />
                            <span className="font-bold text-xs tracking-wide">AgriPulse Cognitive RAG Assistant</span>
                        </div>
                        <span className="text-[0.65rem] font-mono text-[#A0ABA4]">Groq / Gemini / ChromaDB</span>
                    </div>

                    <div className="flex-1 p-5 overflow-y-auto space-y-4">
                        {messages.map((msg) => (
                            <div key={msg.id} className={`flex flex-col ${msg.role === 'user' ? 'items-end' : 'items-start'}`}>
                                <div className={`max-w-[88%] rounded-xl px-4 py-3 text-xs leading-relaxed ${
                                    msg.role === 'user'
                                        ? 'bg-[#C7F36B] text-[#102D27] font-semibold'
                                        : msg.isError
                                            ? 'bg-[#3B1717] text-[#F8B4B1] border border-[#9E1F1A]'
                                            : 'bg-[#173F35] text-[#F6F5EF] border border-[#23584B]'
                                }`}>
                                    <ReactMarkdown remarkPlugins={[remarkGfm]}>{msg.text}</ReactMarkdown>
                                </div>
                                <span className="text-[0.62rem] font-mono text-[#A0ABA4] mt-1 px-1">
                                    {msg.timestamp} {msg.dataProvenance ? `• ${msg.dataProvenance}` : ''}
                                </span>
                            </div>
                        ))}
                        {isLoading && (
                            <div className="flex items-center gap-2 text-xs text-[#C7F36B] font-mono py-2">
                                <RefreshCw size={14} className="animate-spin" />
                                <span>Querying ChromaDB knowledge base & live pump state...</span>
                            </div>
                        )}
                        <div ref={chatEndRef} />
                    </div>

                    <div className="px-5 py-2.5 bg-[#0B231E]/80 border-t border-[#1C4B40] overflow-x-auto flex gap-2">
                        {SUGGESTED_DIAGNOSTIC_QUESTIONS.map((sug, idx) => (
                            <button
                                key={idx}
                                onClick={() => handleSendMessage(sug.prompt)}
                                className="whitespace-nowrap px-2.5 py-1 rounded bg-[#173F35] hover:bg-[#1C4B41] text-[0.7rem] text-[#DCE7D8] border border-[#2D6B5D] flex items-center gap-1.5"
                            >
                                <Sparkles size={11} className="text-[#C7F36B]" />
                                <span>{sug.title}</span>
                            </button>
                        ))}
                    </div>

                    <div className="p-3 bg-[#0B231E] border-t border-[#1C4B40]">
                        <form onSubmit={(e) => { e.preventDefault(); handleSendMessage(); }} className="flex items-center gap-2">
                            <input
                                type="text"
                                value={inputQuery}
                                onChange={(e) => setInputQuery(e.target.value)}
                                placeholder="Ask a mechanical, hydraulic, or LOTO question..."
                                className="flex-1 bg-[#143831] border border-[#1C4B40] rounded-md px-3.5 py-2 text-xs text-white placeholder-[#A0ABA4] focus:outline-none focus:border-[#C7F36B]"
                            />
                            <button
                                type="submit"
                                disabled={isLoading || !inputQuery.trim()}
                                className="px-4 py-2 bg-[#C7F36B] hover:bg-[#B5E655] disabled:opacity-40 text-[#102D27] font-bold text-xs rounded-md flex items-center gap-1"
                            >
                                <Send size={13} /> Query
                            </button>
                        </form>
                    </div>
                </div>

                {/* Live Telemetry & Indexed OEM Manuals Pane */}
                <div className="lg:col-span-5 bg-white border border-[#E6E5DC] rounded-lg p-5 shadow-sm space-y-5 h-[700px] overflow-y-auto">
                    <div className="flex items-center justify-between pb-3 border-b border-[#F0EFEA]">
                        <div>
                            <span className="text-[0.68rem] font-mono text-[#858A80] uppercase font-extrabold">
                                LIVE DIAGNOSTIC CONTEXT
                            </span>
                            <h3 className="text-base font-extrabold text-[#173F35]">
                                {selectedPump ? selectedPump.name : 'General Engineering Knowledge Base'}
                            </h3>
                        </div>
                        <button onClick={copyReport} className="agri-btn agri-btn-outline text-[0.72rem] py-1 px-2.5">
                            {isCopied ? <Check size={13} className="text-[#2E7D32]" /> : <Copy size={13} />}
                            <span>{isCopied ? 'Copied' : 'Copy'}</span>
                        </button>
                    </div>

                    <div>
                        <div className="text-xs font-bold text-[#173F35] uppercase tracking-wider mb-2 flex items-center gap-1.5">
                            <Terminal size={14} /> 1. Live Sensor Snapshot
                        </div>
                        {selectedPump ? (
                            <div className="p-3 bg-[#F6F5EF] rounded border border-[#E6E5DC] text-xs font-mono space-y-1">
                                <div className="flex justify-between"><span>Vibration RMS:</span><strong>{selectedPump.metrics?.vibrationRms ?? 0} mm/s</strong></div>
                                <div className="flex justify-between"><span>Temperature:</span><strong>{selectedPump.metrics?.casingTemp ?? 0}°C</strong></div>
                                <div className="flex justify-between"><span>Flow Rate:</span><strong>{selectedPump.metrics?.flowRate ?? 0} L/min</strong></div>
                                <div className="flex justify-between"><span>Motor Current:</span><strong>{selectedPump.metrics?.motorCurrent ?? 0} A</strong></div>
                            </div>
                        ) : (
                            <div className="p-3 bg-[#F6F5EF] rounded border border-[#E6E5DC] text-xs text-[#858A80]">
                                0 pumps currently reporting — AI assistant still answers ISO 10816 & OEM maintenance questions using the indexed manuals below.
                            </div>
                        )}
                    </div>

                    <div>
                        <div className="text-xs font-bold text-[#173F35] uppercase tracking-wider mb-2 flex items-center gap-1.5">
                            <BookOpen size={14} /> 2. Indexed Neon DB Manuals ({ragDocs.length})
                        </div>
                        <div className="space-y-2.5">
                            {ragDocs.map((doc) => (
                                <div key={doc.id} className="p-3 rounded border border-[#E6E5DC] bg-white text-xs">
                                    <div className="flex items-start justify-between">
                                        <div className="font-bold text-[#173F35] text-[0.75rem]">{doc.title}</div>
                                        <span className="font-mono text-[0.65rem] text-[#858A80]">{doc.code}</span>
                                    </div>
                                    <div className="text-[0.68rem] text-[#858A80] mt-0.5 font-semibold">
                                        {doc.section} • {doc.page}
                                    </div>
                                    <p className="mt-1.5 text-[0.72rem] text-[#555A52] italic bg-[#F6F5EF] p-2 rounded leading-relaxed">
                                        "{doc.verifiedExcerpt}"
                                    </p>
                                </div>
                            ))}
                        </div>
                    </div>

                    <div>
                        <div className="text-xs font-bold uppercase tracking-wider mb-2 flex items-center gap-1.5 text-[#D94C45]">
                            <ShieldAlert size={14} /> 3. Standard Lockout/Tagout Safety
                        </div>
                        <div className="p-3 rounded bg-[#FDECEC] border border-[#F8B4B1] text-[#7A1C18] space-y-1 font-mono text-[0.72rem]">
                            <div>1. Isolate electrical feed & lock out main breaker.</div>
                            <div>2. Verify zero-energy state before opening guards.</div>
                            <div>3. Depressurize suction & discharge valves.</div>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    );
};

export default AIDiagnosticsPage;
