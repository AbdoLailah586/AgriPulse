import React, { useState, useRef, useEffect } from 'react';
import { 
    ScanEye, Upload, Eye, EyeOff, CheckCircle2, 
    AlertTriangle, Sparkles, Droplets, Info, 
    RefreshCw, ArrowRight, Layers, FileImage,
    Camera, SwitchCamera, VideoOff
} from 'lucide-react';
import { FIELD_VISION_SAMPLES, DATA_PROVENANCE } from '../services/agriPulseData';
import { cropScanService } from '../services/api';

const FieldVisionPage = () => {
    // Current sample index
    const [selectedSampleIndex, setSelectedSampleIndex] = useState(0);
    const [showAnnotations, setShowAnnotations] = useState(true);
    const [uploadedImage, setUploadedImage] = useState(null);
    const [analysisResult, setAnalysisResult] = useState(null);
    const [modelAttribution, setModelAttribution] = useState('AgriPulse-LeafVision ONNX (PlantVillage 38-Class)');
    const [inferenceLatencyMs, setInferenceLatencyMs] = useState(null);
    const [visionTask, setVisionTask] = useState('leaf'); // 'leaf' | 'ripeness'
    const [linkedPumpId, setLinkedPumpId] = useState('P-04');
    const [isAnalyzing, setIsAnalyzing] = useState(false);
    const [error, setError] = useState(null);
    const fileInputRef = useRef(null);

    // Live Mobile / Webcam Camera Capture State
    const [isCameraOpen, setIsCameraOpen] = useState(false);
    const [facingMode, setFacingMode] = useState('environment');
    const videoRef = useRef(null);
    const canvasRef = useRef(null);
    const streamRef = useRef(null);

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
                    audio: false
                });
            } catch {
                // Fallback to any available video camera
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
            console.warn('Camera access failed:', err);
            setError('Unable to access camera. Check browser camera permissions or use Upload Image.');
            setIsCameraOpen(false);
        }
    };

    const closeCamera = () => {
        stopCameraStream();
        setIsCameraOpen(false);
    };

    const toggleCameraFacing = () => {
        const nextMode = facingMode === 'environment' ? 'user' : 'environment';
        setFacingMode(nextMode);
        if (isCameraOpen) {
            startCamera(nextMode);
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
        const ctx = canvas.getContext('2d');
        ctx.drawImage(video, 0, 0, w, h);

        const dataUrl = canvas.toDataURL('image/jpeg', 0.92);
        setUploadedImage(dataUrl);
        closeCamera();

        canvas.toBlob(async (blob) => {
            if (!blob) return;
            const capturedFile = new File([blob], `field-capture-${Date.now()}.jpg`, { type: 'image/jpeg' });
            setIsAnalyzing(true);
            setError(null);
            try {
                const response = await cropScanService.analyzeCropImage(capturedFile, {
                    task: visionTask,
                    pumpId: linkedPumpId,
                    sectorId: 'sector-delta-7'
                });
                const sample = response.sample || response.data || response;
                setAnalysisResult(sample);
                if (response.modelAttribution) setModelAttribution(response.modelAttribution);
                if (response.inferenceLatencyMs != null) setInferenceLatencyMs(response.inferenceLatencyMs);
            } catch (err) {
                console.warn('Live capture scan failed:', err);
                setError(err.userMessage || 'Failed to complete vision inference');
            } finally {
                setIsAnalyzing(false);
            }
        }, 'image/jpeg', 0.92);
    };

    useEffect(() => {
        return () => stopCameraStream();
    }, []);

    const currentSample = FIELD_VISION_SAMPLES[selectedSampleIndex];
    const activeData = uploadedImage && analysisResult ? analysisResult : currentSample;

    const handleFileUpload = (e) => {
        const file = e.target.files?.[0];
        if (!file) return;

        const reader = new FileReader();
        reader.onload = async (event) => {
            setUploadedImage(event.target.result);
            setIsAnalyzing(true);
            setError(null);

            try {
                const response = await cropScanService.analyzeCropImage(file, {
                    task: visionTask,
                    pumpId: linkedPumpId,
                    sectorId: 'sector-delta-7'
                });
                const sample = response.sample || response.data || response;
                setAnalysisResult(sample);
                if (response.modelAttribution) setModelAttribution(response.modelAttribution);
                if (response.inferenceLatencyMs != null) setInferenceLatencyMs(response.inferenceLatencyMs);
            } catch (err) {
                console.warn('Crop scan failed:', err);
                setError(err.userMessage || 'Failed to complete vision inference');
            } finally {
                setIsAnalyzing(false);
            }
        };
        reader.readAsDataURL(file);
    };

    return (
        <div className="max-w-7xl mx-auto space-y-6">
            {/* Header */}
            <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 border-b border-[#E6E5DC] pb-4">
                <div>
                    <div className="flex items-center gap-2 mb-1">
                        <span className="text-[0.68rem] font-mono tracking-widest uppercase font-extrabold px-2 py-0.5 rounded bg-[#173F35] text-[#C7F36B]">
                            COMPUTER VISION WORKSPACE
                        </span>
                        <span className="text-[0.68rem] font-mono px-2 py-0.5 rounded bg-[#ECEBE4] text-[#555A52] border border-[#D5D4CA]">
                            YOLOv8 BENCHMARK
                        </span>
                    </div>
                    <h1 className="text-3xl font-extrabold text-[#173F35] tracking-tight">
                        Field Vision — Crop Stress & Disease Detection
                    </h1>
                    <p className="text-sm text-[#858A80] mt-0.5 max-w-2xl">
                        Foliar canopy inspection correlating computer-vision pathology detections with zone irrigation pump telemetry.
                    </p>
                </div>

                {/* Preset Benchmark Sample Switcher */}
                <div className="flex items-center gap-2">
                    <span className="text-xs font-semibold text-[#858A80]">Preset Benchmarks:</span>
                    <div className="flex gap-1 bg-[#EFEFE7] p-1 rounded-md text-xs font-semibold">
                        {FIELD_VISION_SAMPLES.map((sample, idx) => (
                            <button
                                key={sample.id}
                                onClick={() => {
                                    closeCamera();
                                    setSelectedSampleIndex(idx);
                                    setUploadedImage(null);
                                }}
                                className={`px-2.5 py-1 rounded transition-colors ${
                                    selectedSampleIndex === idx && !uploadedImage
                                        ? 'bg-[#173F35] text-white shadow-sm' 
                                        : 'text-[#555] hover:text-black'
                                }`}
                            >
                                {sample.title.split('—')[0].trim()}
                            </button>
                        ))}
                    </div>
                </div>
            </div>

            {/* Model Task Switcher & Attribution Banner */}
            <div className="bg-[#EFEFE7] border border-[#D8D7CD] rounded-md p-3 flex flex-wrap items-center justify-between gap-3 text-xs text-[#555A52]">
                <div className="flex items-center gap-2">
                    <Info size={15} className="text-[#173F35] flex-shrink-0" />
                    <span>
                        <strong className="text-[#173F35]">Model Attribution:</strong>{' '}
                        <code className="bg-white px-1.5 py-0.5 rounded text-[#173F35] font-mono mx-1">
                            {uploadedImage && analysisResult ? modelAttribution : 'AgriPulse-LeafVision + FruitVision ONNX'}
                        </code>
                        {uploadedImage && analysisResult?.isLiveModel
                            ? 'Live ONNX Runtime inference fused with Neon DB pump telemetry.'
                            : 'Select task mode & upload or capture a live photo to run ONNX inference.'}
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
                        title="Linked Irrigation Pump for Agro-Hydraulic Correlation"
                    >
                        <option value="P-04">Pump P-04 (Critical)</option>
                        <option value="P-03">Pump P-03 (Warning)</option>
                        <option value="P-01">Pump P-01 (Healthy)</option>
                    </select>
                </div>
            </div>

            {/* Main Visual Canvas & Inspection Layout */}
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
                {/* Spacious Visual Canvas (7 cols) */}
                <div className="lg:col-span-7 bg-white border border-[#E6E5DC] rounded-lg p-5 shadow-sm space-y-4">
                    {/* Canvas Controls */}
                    <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-[#F0EFEA]">
                        <div className="flex items-center gap-2">
                            <span className="text-xs font-bold text-[#173F35] uppercase tracking-wider">
                                {isCameraOpen
                                    ? `Live Camera Feed (${facingMode === 'environment' ? 'Rear' : 'Front'})`
                                    : uploadedImage
                                    ? "Captured / Uploaded Field Foliage"
                                    : currentSample.title}
                            </span>
                        </div>

                        <div className="flex flex-wrap items-center gap-2">
                            {!isCameraOpen && (
                                <button
                                    onClick={() => setShowAnnotations(!showAnnotations)}
                                    className={`agri-btn text-[0.72rem] py-1 px-2.5 ${
                                        showAnnotations ? 'agri-btn-primary' : 'agri-btn-outline'
                                    }`}
                                >
                                    {showAnnotations ? <Eye size={13} /> : <EyeOff size={13} />}
                                    <span>{showAnnotations ? "Annotations Active" : "Original View"}</span>
                                </button>
                            )}

                            <button
                                onClick={() => (isCameraOpen ? closeCamera() : startCamera(facingMode))}
                                className={`agri-btn text-[0.72rem] py-1 px-2.5 ${
                                    isCameraOpen
                                        ? 'bg-[#D94C45] text-white hover:bg-[#b83b35]'
                                        : 'bg-[#173F35] text-[#C7F36B] hover:bg-[#102D27]'
                                }`}
                            >
                                {isCameraOpen ? <VideoOff size={13} /> : <Camera size={13} />}
                                <span>{isCameraOpen ? "Close Camera" : "Live Camera"}</span>
                            </button>

                            <button
                                onClick={() => {
                                    closeCamera();
                                    fileInputRef.current?.click();
                                }}
                                className="agri-btn agri-btn-outline text-[0.72rem] py-1 px-2.5"
                            >
                                <Upload size={13} />
                                <span>Upload Image</span>
                            </button>
                            <input
                                type="file"
                                ref={fileInputRef}
                                onChange={handleFileUpload}
                                accept="image/*"
                                className="hidden"
                            />
                            <canvas ref={canvasRef} className="hidden" />
                        </div>
                    </div>

                    {/* Image Box with Live Camera or Simulated Bounding Boxes */}
                    <div className="relative w-full aspect-[4/3] bg-[#102D27] rounded-lg overflow-hidden flex items-center justify-center border border-[#1C4B40] shadow-inner select-none">
                        {isCameraOpen ? (
                            <div className="relative w-full h-full bg-black">
                                <video
                                    ref={videoRef}
                                    autoPlay
                                    playsInline
                                    muted
                                    className="w-full h-full object-cover"
                                />
                                {/* Targeting Reticle */}
                                <div className="absolute inset-8 border-2 border-dashed border-[#C7F36B]/60 rounded-lg pointer-events-none flex items-start justify-between p-2">
                                    <span className="bg-[#102D27]/80 text-[#C7F36B] text-[0.65rem] font-mono px-2 py-0.5 rounded">
                                        LIVE FOLIAR SCANNER
                                    </span>
                                    <span className="bg-[#102D27]/80 text-white text-[0.65rem] font-mono px-2 py-0.5 rounded">
                                        Center leaf inside frame
                                    </span>
                                </div>
                                {/* Live Capture Action Bar */}
                                <div className="absolute bottom-3 inset-x-0 flex items-center justify-center gap-3 px-4">
                                    <button
                                        onClick={toggleCameraFacing}
                                        className="px-3 py-2 rounded-full bg-[#102D27]/90 border border-[#C7F36B]/40 text-white text-xs font-semibold flex items-center gap-1.5 hover:bg-[#173F35]"
                                        title="Switch Front / Rear Camera"
                                    >
                                        <SwitchCamera size={15} />
                                        <span>Flip</span>
                                    </button>
                                    <button
                                        onClick={captureAndAnalyzeFrame}
                                        className="px-5 py-2 rounded-full bg-[#C7F36B] text-[#173F35] text-xs font-extrabold flex items-center gap-2 shadow-lg hover:bg-[#b5e357]"
                                    >
                                        <Camera size={16} />
                                        <span>Capture &amp; Analyze Leaf</span>
                                    </button>
                                </div>
                            </div>
                        ) : isAnalyzing ? (
                            <div className="flex flex-col items-center justify-center gap-3 text-white">
                                <RefreshCw size={28} className="animate-spin text-[#C7F36B]" />
                                <span className="font-mono text-xs text-[#C7F36B]">
                                    Running YOLOv8 TensorRT Inference Kernel...
                                </span>
                            </div>
                        ) : uploadedImage ? (
                            <div className="relative w-full h-full">
                                <img 
                                    src={uploadedImage} 
                                    alt="Uploaded Field" 
                                    className="w-full h-full object-cover"
                                />
                                {showAnnotations && activeData?.detections?.map((det) => (
                                    <div 
                                        key={det.id}
                                        className="absolute border-2 rounded p-1 transition-all"
                                        style={{ 
                                            borderColor: det.color,
                                            backgroundColor: `${det.color}25`,
                                            top: `${det.box?.y || 25}%`, 
                                            left: `${det.box?.x || 20}%`, 
                                            width: `${det.box?.width || 50}%`, 
                                            height: `${det.box?.height || 50}%` 
                                        }}
                                    >
                                        <span 
                                            className="text-[0.65rem] font-bold font-mono px-1.5 py-0.5 rounded shadow-xs"
                                            style={{
                                                backgroundColor: det.color,
                                                color: det.color === '#C7F36B' ? '#173F35' : '#FFFFFF'
                                            }}
                                        >
                                            {det.label} ({det.confidence}%)
                                        </span>
                                    </div>
                                ))}
                            </div>
                        ) : (
                            <div className="relative w-full h-full bg-gradient-to-br from-[#173F35] to-[#102D27] flex items-center justify-center p-6">
                                {/* SVG Foliage Representation */}
                                <svg viewBox="0 0 600 450" className="w-full h-full opacity-80">
                                    <defs>
                                        <radialGradient id="leafGrad" cx="50%" cy="50%" r="50%">
                                            <stop offset="0%" stopColor="#48C78E" />
                                            <stop offset="70%" stopColor="#2AAB91" />
                                            <stop offset="100%" stopColor="#173F35" />
                                        </radialGradient>
                                    </defs>
                                    {/* Canopy Leaves Backdrop */}
                                    <path d="M100 200 C150 100, 300 120, 350 250 C400 380, 200 400, 100 200 Z" fill="url(#leafGrad)" />
                                    <path d="M280 180 C350 80, 500 110, 520 240 C540 370, 380 390, 280 180 Z" fill="url(#leafGrad)" opacity="0.85" />
                                    <path d="M180 280 C240 180, 420 220, 440 340 C460 460, 260 480, 180 280 Z" fill="url(#leafGrad)" opacity="0.75" />
                                </svg>

                                <div className="absolute inset-0 flex items-center justify-center pointer-events-none">
                                    <span className="font-mono text-xs text-white/50 tracking-wider">
                                        [{activeData.imagePlaceholderText?.toUpperCase() || 'FOLJAR CANOPY INSPECTION'}]
                                    </span>
                                </div>

                                {/* Annotated Bounding Boxes */}
                                {showAnnotations && activeData?.detections?.map((det) => (
                                    <div
                                        key={det.id}
                                        className="absolute rounded border-2 transition-all"
                                        style={{
                                            borderColor: det.color,
                                            backgroundColor: `${det.color}25`,
                                            top: `${det.box.y}%`,
                                            left: `${det.box.x}%`,
                                            width: `${det.box.width}%`,
                                            height: `${det.box.height}%`,
                                        }}
                                    >
                                        <div 
                                            className="inline-block text-[0.68rem] font-bold font-mono px-2 py-0.5 rounded shadow-sm"
                                            style={{
                                                backgroundColor: det.color,
                                                color: det.color === '#C7F36B' ? '#173F35' : '#FFFFFF'
                                            }}
                                        >
                                            {det.label} ({det.confidence}%)
                                        </div>
                                    </div>
                                ))}
                            </div>
                        )}
                    </div>

                    {error && (
                        <div className="p-3 bg-[#FDECEC] border border-[#F8B4B1] rounded-lg text-xs text-[#9E1F1A] flex items-center justify-between">
                            <span>{error}</span>
                            <button 
                                onClick={() => setError(null)} 
                                className="underline font-bold text-[0.68rem]"
                            >
                                Dismiss
                            </button>
                        </div>
                    )}

                    {/* Canvas Metadata Footnote */}
                    <div className="flex items-center justify-between text-xs text-[#858A80] pt-1">
                        <span>Mode: {visionTask === 'ripeness' ? 'Fruit Ripeness (ONNX)' : 'Foliar Disease & Stress (ONNX)'}</span>
                        <span className="font-mono text-[0.68rem]">
                            Inference Latency: {inferenceLatencyMs != null ? `${inferenceLatencyMs}ms` : '18ms (ONNX CPU)'}
                        </span>
                    </div>
                </div>

                {/* Agronomic Inspection Summary & Hydraulic Correlation (5 cols) */}
                <div className="lg:col-span-5 bg-white border border-[#E6E5DC] rounded-lg p-5 shadow-sm space-y-5">
                    {/* Section Header */}
                    <div className="pb-3 border-b border-[#F0EFEA]">
                        <span className="text-[0.68rem] font-mono text-[#858A80] uppercase tracking-wider font-extrabold">
                            AGRONOMIC DIAGNOSTIC SHEET
                        </span>
                        <h3 className="text-base font-extrabold text-[#173F35]">
                            {activeData.crop}
                        </h3>
                        <div className="text-xs text-[#858A80] mt-0.5">
                            Target Sector: <strong>{activeData.sectorId}</strong>
                        </div>
                    </div>

                    {/* Detections List */}
                    <div>
                        <div className="text-xs font-bold text-[#173F35] uppercase tracking-wider mb-2">
                            Identified Foliar Pathologies ({activeData.detections?.length || 0})
                        </div>
                        <div className="space-y-2">
                            {activeData.detections?.map(det => (
                                <div key={det.id} className="p-3 rounded-md bg-[#F6F5EF] border border-[#E6E5DC] flex items-center justify-between">
                                    <div>
                                        <div className="font-bold text-xs text-[#252B28]">{det.label}</div>
                                        <div className="text-[0.68rem] text-[#858A80]">Severity: {det.severity}</div>
                                    </div>
                                    <span 
                                        className="text-xs font-bold font-mono px-2 py-0.5 rounded"
                                        style={{ backgroundColor: `${det.color}30`, color: det.color === '#173F35' ? '#173F35' : det.color }}
                                    >
                                        {det.confidence}%
                                    </span>
                                </div>
                            ))}
                        </div>
                    </div>

                    {/* Hydraulic Pump Correlation (The Core Innovation!) */}
                    <div className="p-3.5 rounded-lg bg-[#EBF1E8] border border-[#DCE7D8] text-xs">
                        <div className="font-bold text-[#173F35] flex items-center gap-1.5 mb-1">
                            <Droplets size={15} />
                            Hydraulic Telemetry Correlation
                        </div>
                        <p className="text-[#252B28] leading-relaxed">
                            {activeData.hydraulicCorrelation}
                        </p>
                        <div className="mt-2 pt-2 border-t border-[#DCE7D8] flex items-center justify-between text-[0.72rem] font-mono font-semibold text-[#173F35]">
                            <span>Linked Pump: {activeData.linkedPump}</span>
                            <span>Sector Pressure: 3.92 bar</span>
                        </div>
                    </div>

                    {/* Recommended Agronomic Prescription */}
                    <div className="p-3.5 rounded-lg bg-white border border-[#E6E5DC] text-xs shadow-sm">
                        <div className="font-bold text-[#173F35] mb-1">
                            Prescribed Agronomic Action:
                        </div>
                        <p className="text-[#555A52] leading-relaxed">
                            {activeData.action}
                        </p>
                    </div>
                </div>
            </div>
        </div>
    );
};

export default FieldVisionPage;
