import React, { useState, useRef, useEffect } from 'react';
import {
    ScanEye, Upload, Eye, EyeOff,
    Droplets, Info, RefreshCw, Camera, SwitchCamera, VideoOff, History
} from 'lucide-react';
import { cropScanService, pumpService } from '../services/api';

const FieldVisionPage = () => {
    const [showAnnotations, setShowAnnotations] = useState(true);
    const [uploadedImage, setUploadedImage] = useState(null);
    const [analysisResult, setAnalysisResult] = useState(null);
    const [historyScans, setHistoryScans] = useState([]);
    const [pumps, setPumps] = useState([]);
    const [modelAttribution, setModelAttribution] = useState('AgriPulse ONNX Leaf Pathology & Fruit Ripeness');
    const [inferenceLatencyMs, setInferenceLatencyMs] = useState(null);
    const [visionTask, setVisionTask] = useState('leaf');
    const [linkedPumpId, setLinkedPumpId] = useState('P-04');
    const [isAnalyzing, setIsAnalyzing] = useState(false);
    const [error, setError] = useState(null);
    const fileInputRef = useRef(null);

    const [isCameraOpen, setIsCameraOpen] = useState(false);
    const [facingMode, setFacingMode] = useState('environment');
    const videoRef = useRef(null);
    const canvasRef = useRef(null);
    const streamRef = useRef(null);

    const loadInitial = async () => {
        try {
            const [histRes, pumpRes] = await Promise.all([
                cropScanService.getHistory(10),
                pumpService.getPumps(),
            ]);
            const scans = Array.isArray(histRes?.data) ? histRes.data : [];
            setHistoryScans(scans);
            const pList = Array.isArray(pumpRes?.data) ? pumpRes.data : [];
            setPumps(pList);
            if (pList.length > 0) setLinkedPumpId(pList[0].id);
        } catch (e) {}
    };

    useEffect(() => {
        loadInitial();
        return () => stopCameraStream();
    }, []);

    const stopCameraStream = () => {
        if (streamRef.current) {
            streamRef.current.getTracks().forEach((track) => track.stop());
            streamRef.current = null;
        }
        if (videoRef.current) {
            videoRef.current.srcObject = null;
        }
    };

    const startCamera = async (requestedFacing = facingMode) => {
        setError(null);
        if (!navigator?.mediaDevices?.getUserMedia) {
            setError('Camera API unavailable. Please access via HTTPS or upload an image file.');
            return;
        }
        stopCameraStream();
        try {
            let stream;
            try {
                stream = await navigator.mediaDevices.getUserMedia({
                    video: { facingMode: { ideal: requestedFacing }, width: { ideal: 1280 }, height: { ideal: 960 } },
                    audio: false,
                });
            } catch {
                stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
            }
            streamRef.current = stream;
            setIsCameraOpen(true);
            setUploadedImage(null);
            setTimeout(() => {
                if (videoRef.current && streamRef.current) {
                    videoRef.current.srcObject = streamRef.current;
                    videoRef.current.play().catch(() => {});
                }
            }, 50);
        } catch (err) {
            setError('Unable to access camera. Check browser camera permissions or use Upload Image.');
            setIsCameraOpen(false);
        }
    };

    const closeCamera = () => {
        stopCameraStream();
        setIsCameraOpen(false);
    };

    const runVisionAnalysis = async (fileObj) => {
        setIsAnalyzing(true);
        setError(null);
        try {
            const response = await cropScanService.analyzeCropImage(fileObj, {
                task: visionTask,
                pumpId: linkedPumpId,
                sectorId: 'sector-delta-7',
            });
            const sample = response.sample || response.data || response;
            setAnalysisResult(sample);
            if (response.modelAttribution) setModelAttribution(response.modelAttribution);
            if (response.inferenceLatencyMs != null) setInferenceLatencyMs(response.inferenceLatencyMs);
            loadInitial();
        } catch (err) {
            setError(err?.message || 'Failed to complete ONNX vision inference');
        } finally {
            setIsAnalyzing(false);
        }
    };

    const captureAndAnalyzeFrame = () => {
        const video = videoRef.current;
        const canvas = canvasRef.current;
        if (!video || !canvas) return;
        const w = video.videoWidth || 1280;
        const h = video.videoHeight || 720;
        canvas.width = w;
        canvas.height = h;
        canvas.getContext('2d').drawImage(video, 0, 0, w, h);
        setUploadedImage(canvas.toDataURL('image/jpeg', 0.92));
        closeCamera();
        canvas.toBlob(async (blob) => {
            if (!blob) return;
            await runVisionAnalysis(new File([blob], `field-capture-${Date.now()}.jpg`, { type: 'image/jpeg' }));
        }, 'image/jpeg', 0.92);
    };

    const handleFileUpload = (e) => {
        const file = e.target.files?.[0];
        if (!file) return;
        const reader = new FileReader();
        reader.onload = (event) => {
            setUploadedImage(event.target.result);
            runVisionAnalysis(file);
        };
        reader.readAsDataURL(file);
    };

    return (
        <div className="max-w-7xl mx-auto space-y-6">
            <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 border-b border-[#E6E5DC] pb-4">
                <div>
                    <div className="flex items-center gap-2 mb-1">
                        <span className="text-[0.68rem] font-mono tracking-widest uppercase font-extrabold px-2 py-0.5 rounded bg-[#173F35] text-[#C7F36B]">
                            COMPUTER VISION WORKSPACE
                        </span>
                        <span className="text-[0.68rem] font-mono px-2 py-0.5 rounded bg-[#DCE7D8] text-[#173F35] font-bold">
                            LIVE ONNX + AGRO-HYDRAULIC CORRELATOR
                        </span>
                    </div>
                    <h1 className="text-3xl font-extrabold text-[#173F35] tracking-tight">
                        Field Vision — Leaf Pathology & Fruit Ripeness
                    </h1>
                    <p className="text-sm text-[#858A80] mt-0.5 max-w-2xl">
                        Upload or capture real crop photos to fuse Computer Vision predictions with live ESP32 Soil/DHT22/Pump telemetry.
                    </p>
                </div>
            </div>

            <div className="bg-[#EFEFE7] border border-[#D8D7CD] rounded-md p-3 flex flex-wrap items-center justify-between gap-3 text-xs text-[#555A52]">
                <div className="flex items-center gap-2">
                    <Info size={15} className="text-[#173F35]" />
                    <span>
                        <strong className="text-[#173F35]">Model:</strong>{' '}
                        <code className="bg-white px-1.5 py-0.5 rounded text-[#173F35] font-mono">{modelAttribution}</code>
                    </span>
                </div>
                <div className="flex items-center gap-2">
                    <div className="flex bg-white border border-[#D8D7CD] rounded p-0.5 text-[0.7rem] font-bold">
                        <button
                            type="button"
                            onClick={() => setVisionTask('leaf')}
                            className={`px-2 py-0.5 rounded ${visionTask === 'leaf' ? 'bg-[#173F35] text-[#C7F36B]' : 'text-[#555]'}`}
                        >
                            Leaf Pathology
                        </button>
                        <button
                            type="button"
                            onClick={() => setVisionTask('ripeness')}
                            className={`px-2 py-0.5 rounded ${visionTask === 'ripeness' ? 'bg-[#173F35] text-[#C7F36B]' : 'text-[#555]'}`}
                        >
                            Fruit Ripeness
                        </button>
                    </div>
                    <select
                        value={linkedPumpId}
                        onChange={(e) => setLinkedPumpId(e.target.value)}
                        className="px-2 py-1 rounded border border-[#D8D7CD] bg-white font-mono text-[0.7rem] font-bold text-[#173F35]"
                    >
                        {pumps.length === 0 ? (
                            <option value="P-04">Link Pump: P-04 (Default Rig)</option>
                        ) : (
                            pumps.map((p) => (
                                <option key={p.id} value={p.id}>{p.id} ({p.status})</option>
                            ))
                        )}
                    </select>
                </div>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
                <div className="lg:col-span-7 bg-white border border-[#E6E5DC] rounded-lg p-5 shadow-sm space-y-4">
                    <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-[#F0EFEA]">
                        <span className="text-xs font-bold text-[#173F35] uppercase tracking-wider">
                            {isCameraOpen ? `Live Camera (${facingMode})` : uploadedImage ? 'Analyzed Crop Image' : 'Ready for Real Image Input'}
                        </span>
                        <div className="flex flex-wrap items-center gap-2">
                            {!isCameraOpen && analysisResult && (
                                <button
                                    onClick={() => setShowAnnotations(!showAnnotations)}
                                    className={`agri-btn text-[0.72rem] py-1 px-2.5 ${showAnnotations ? 'agri-btn-primary' : 'agri-btn-outline'}`}
                                >
                                    {showAnnotations ? <Eye size={13} /> : <EyeOff size={13} />}
                                    <span>{showAnnotations ? 'Annotations On' : 'Original'}</span>
                                </button>
                            )}
                            <button
                                onClick={() => (isCameraOpen ? closeCamera() : startCamera(facingMode))}
                                className={`agri-btn text-[0.72rem] py-1 px-2.5 ${
                                    isCameraOpen ? 'bg-[#D94C45] text-white' : 'bg-[#173F35] text-[#C7F36B]'
                                }`}
                            >
                                {isCameraOpen ? <VideoOff size={13} /> : <Camera size={13} />}
                                <span>{isCameraOpen ? 'Close Camera' : 'Live Camera'}</span>
                            </button>
                            <button
                                onClick={() => { closeCamera(); fileInputRef.current?.click(); }}
                                className="agri-btn agri-btn-outline text-[0.72rem] py-1 px-2.5"
                            >
                                <Upload size={13} />
                                <span>Upload Photo</span>
                            </button>
                            <input type="file" ref={fileInputRef} onChange={handleFileUpload} accept="image/*" className="hidden" />
                            <canvas ref={canvasRef} className="hidden" />
                        </div>
                    </div>

                    <div className="relative w-full aspect-[4/3] bg-[#102D27] rounded-lg overflow-hidden flex items-center justify-center border border-[#1C4B40]">
                        {isCameraOpen ? (
                            <div className="relative w-full h-full bg-black">
                                <video ref={videoRef} autoPlay playsInline muted className="w-full h-full object-cover" />
                                <div className="absolute bottom-3 inset-x-0 flex items-center justify-center gap-3">
                                    <button
                                        onClick={() => {
                                            const nextMode = facingMode === 'environment' ? 'user' : 'environment';
                                            setFacingMode(nextMode);
                                            startCamera(nextMode);
                                        }}
                                        className="px-3 py-2 rounded-full bg-[#102D27]/90 text-white text-xs font-semibold flex items-center gap-1.5"
                                    >
                                        <SwitchCamera size={15} /> Flip
                                    </button>
                                    <button
                                        onClick={captureAndAnalyzeFrame}
                                        className="px-5 py-2 rounded-full bg-[#C7F36B] text-[#173F35] text-xs font-extrabold flex items-center gap-2 shadow-lg"
                                    >
                                        <Camera size={16} /> Capture &amp; Analyze
                                    </button>
                                </div>
                            </div>
                        ) : isAnalyzing ? (
                            <div className="flex flex-col items-center gap-3 text-white">
                                <RefreshCw size={28} className="animate-spin text-[#C7F36B]" />
                                <span className="font-mono text-xs text-[#C7F36B]">Running ONNX Vision Inference...</span>
                            </div>
                        ) : uploadedImage ? (
                            <div className="relative w-full h-full">
                                <img src={uploadedImage} alt="Uploaded Crop" className="w-full h-full object-cover" />
                                {showAnnotations && analysisResult?.detections?.map((det) => (
                                    <div
                                        key={det.id}
                                        className="absolute border-2 rounded p-1"
                                        style={{
                                            borderColor: det.color || '#C7F36B',
                                            backgroundColor: `${det.color || '#C7F36B'}25`,
                                            top: `${det.box?.y || 20}%`,
                                            left: `${det.box?.x || 20}%`,
                                            width: `${det.box?.width || 50}%`,
                                            height: `${det.box?.height || 50}%`,
                                        }}
                                    >
                                        <span className="text-[0.65rem] font-bold font-mono px-1.5 py-0.5 rounded bg-[#102D27] text-[#C7F36B]">
                                            {det.label} ({det.confidence}%)
                                        </span>
                                    </div>
                                ))}
                            </div>
                        ) : (
                            <div className="text-center text-white space-y-3 p-6">
                                <ScanEye size={36} className="mx-auto text-[#C7F36B]" />
                                <div className="text-sm font-bold">Zero Simulated Sample Images</div>
                                <p className="text-xs text-[#A0ABA4] max-w-sm">
                                    Upload a leaf or fruit image (or open your camera) to run live ONNX classification & save to Neon PostgreSQL.
                                </p>
                            </div>
                        )}
                    </div>

                    {error && (
                        <div className="p-3 bg-[#FDECEC] border border-[#F8B4B1] rounded-lg text-xs text-[#9E1F1A] flex justify-between">
                            <span>{error}</span>
                            <button onClick={() => setError(null)} className="underline font-bold">Dismiss</button>
                        </div>
                    )}

                    <div className="flex items-center justify-between text-xs text-[#858A80]">
                        <span>Task: {visionTask === 'ripeness' ? 'Fruit Ripeness ONNX' : 'Leaf Pathology ONNX'}</span>
                        <span className="font-mono text-[0.68rem]">
                            Latency: {inferenceLatencyMs != null ? `${inferenceLatencyMs}ms` : '--'}
                        </span>
                    </div>
                </div>

                {/* Right Pane: Results + Historical Scans */}
                <div className="lg:col-span-5 space-y-5">
                    <div className="bg-white border border-[#E6E5DC] rounded-lg p-5 shadow-sm space-y-4">
                        <div className="pb-3 border-b border-[#F0EFEA]">
                            <span className="text-[0.68rem] font-mono text-[#858A80] uppercase font-extrabold">LIVE INSPECTION OUTPUT</span>
                            <h3 className="text-base font-extrabold text-[#173F35]">
                                {analysisResult ? analysisResult.crop || analysisResult.title : 'No Active Scan'}
                            </h3>
                        </div>

                        {analysisResult ? (
                            <>
                                <div className="space-y-2">
                                    {analysisResult.detections?.map((det) => (
                                        <div key={det.id} className="p-3 rounded-md bg-[#F6F5EF] border border-[#E6E5DC] flex items-center justify-between text-xs">
                                            <div>
                                                <div className="font-bold text-[#252B28]">{det.label}</div>
                                                <div className="text-[0.68rem] text-[#858A80]">Severity: {det.severity}</div>
                                            </div>
                                            <span className="font-mono font-bold text-[#173F35]">{det.confidence}%</span>
                                        </div>
                                    ))}
                                </div>

                                <div className="p-3.5 rounded-lg bg-[#EBF1E8] border border-[#DCE7D8] text-xs space-y-1">
                                    <div className="font-bold text-[#173F35] flex items-center gap-1.5">
                                        <Droplets size={15} /> Agro-Hydraulic Correlation
                                    </div>
                                    <p className="text-[#252B28]">{analysisResult.hydraulicCorrelation}</p>
                                </div>

                                <div className="p-3.5 rounded-lg bg-white border border-[#E6E5DC] text-xs">
                                    <div className="font-bold text-[#173F35] mb-1">Recommended Action</div>
                                    <p className="text-[#555A52]">{analysisResult.action}</p>
                                </div>
                            </>
                        ) : (
                            <div className="py-6 text-center text-xs text-[#858A80]">
                                Upload or capture an image to view real pathology classification, confidence scores, and pump correlation.
                            </div>
                        )}
                    </div>

                    <div className="bg-white border border-[#E6E5DC] rounded-lg p-5 shadow-sm space-y-3">
                        <div className="flex items-center justify-between pb-2 border-b border-[#F0EFEA]">
                            <h4 className="text-xs font-extrabold uppercase tracking-wider text-[#173F35] flex items-center gap-1.5">
                                <History size={14} /> Recent Scans in Neon DB ({historyScans.length})
                            </h4>
                        </div>
                        {historyScans.length === 0 ? (
                            <div className="text-xs text-[#858A80] text-center py-4">0 crop scans saved yet.</div>
                        ) : (
                            <div className="space-y-2 max-h-56 overflow-y-auto text-xs">
                                {historyScans.map((sc) => (
                                    <div key={sc.id} className="p-2.5 rounded bg-[#FAF9F5] border border-[#E6E5DC] flex justify-between items-center">
                                        <div>
                                            <div className="font-bold text-[#173F35]">{sc.topLabel || sc.crop}</div>
                                            <div className="text-[0.68rem] text-[#858A80] font-mono">Pump: {sc.pumpId}</div>
                                        </div>
                                        <span className="font-mono font-bold text-[#173F35]">{sc.confidence}%</span>
                                    </div>
                                ))}
                            </div>
                        )}
                    </div>
                </div>
            </div>
        </div>
    );
};

export default FieldVisionPage;
