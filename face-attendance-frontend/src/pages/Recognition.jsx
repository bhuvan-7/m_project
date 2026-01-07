// src/pages/Recognition.jsx
import React, { useState, useEffect, useRef } from "react";

const Recognition = () => {
  // --- Core States ---
  const [period, setPeriod] = useState("");
  const [isRunning, setIsRunning] = useState(false);
  const [timeLeft, setTimeLeft] = useState(15 * 60);
  const [recognized, setRecognized] = useState([]);
  const [facesMeta, setFacesMeta] = useState([]);

  // --- Refs for Video, Canvas, etc. ---
  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const captureCanvasRef = useRef(null);
  const drawCanvasRef = useRef(null);
  const captureIntervalRef = useRef(null);
  const busyRef = useRef(false);
  const frameSizeRef = useRef({ w: 320, h: 240 });

  // ---------------- TIMER LOGIC ----------------
  useEffect(() => {
    let timer;
    if (isRunning && timeLeft > 0) {
      timer = setInterval(() => setTimeLeft((t) => t - 1), 1000);
    } else if (timeLeft === 0 && isRunning) {
      stopAttendance();
    }
    return () => clearInterval(timer);
  }, [isRunning, timeLeft]);

  // ---------------- SETUP CANVAS DIMENSIONS ----------------
  useEffect(() => {
    const video = videoRef.current;
    if (!video) return;

    function handleMeta() {
      const w = video.videoWidth || 640;
      const h = video.videoHeight || 480;
      const capture = captureCanvasRef.current;
      const draw = drawCanvasRef.current;

      if (capture) {
        capture.width = w;
        capture.height = h;
      }
      if (draw) {
        draw.width = w;
        draw.height = h;
        draw.style.width = `${video.clientWidth}px`;
        draw.style.height = `${video.clientHeight}px`;
      }
    }

    video.addEventListener("loadedmetadata", handleMeta);
    return () => video.removeEventListener("loadedmetadata", handleMeta);
  }, []);

  // ---------------- DRAW FACES ----------------
  useEffect(() => {
    const draw = drawCanvasRef.current;
    const video = videoRef.current;
    if (!draw || !video) return;

    const ctx = draw.getContext("2d");
    ctx.clearRect(0, 0, draw.width, draw.height);

    const frame_w = frameSizeRef.current.w || draw.width;
    const frame_h = frameSizeRef.current.h || draw.height;
    const scaleX = draw.width / frame_w;
    const scaleY = draw.height / frame_h;

    facesMeta.forEach((f) => {
      const x = Math.round(f.x * scaleX);
      const y = Math.round(f.y * scaleY);
      const w = Math.round(f.w * scaleX);
      const h = Math.round(f.h * scaleY);
      const color = f.usn && f.usn !== "unknown" ? "#22c55e" : "#ef4444"; // green or red

      ctx.strokeStyle = color;
      ctx.lineWidth = 2;
      ctx.strokeRect(x, y, w, h);

      ctx.fillStyle = color;
      ctx.font = "14px Poppins";
      const label =
        f.usn && f.usn !== "unknown" ? `${f.name} (${f.usn})` : "Unknown";
      const textY = y - 6 < 6 ? y + 14 : y - 6;
      ctx.fillText(label, x, textY);
    });
  }, [facesMeta, recognized]);

  // ---------------- REFRESH OVERLAY (20 FPS) ----------------
  useEffect(() => {
    if (!isRunning) return;
    const drawLoop = setInterval(() => {
      const draw = drawCanvasRef.current;
      const video = videoRef.current;
      if (!draw || !video) return;
      const ctx = draw.getContext("2d");
      ctx.clearRect(0, 0, draw.width, draw.height);

      const frame_w = frameSizeRef.current.w || draw.width;
      const frame_h = frameSizeRef.current.h || draw.height;
      const scaleX = draw.width / frame_w;
      const scaleY = draw.height / frame_h;

      facesMeta.forEach((f) => {
        const x = Math.round(f.x * scaleX);
        const y = Math.round(f.y * scaleY);
        const w = Math.round(f.w * scaleX);
        const h = Math.round(f.h * scaleY);
        const color = f.usn && f.usn !== "unknown" ? "#22c55e" : "#ef4444";

        ctx.strokeStyle = color;
        ctx.lineWidth = 2;
        ctx.strokeRect(x, y, w, h);

        ctx.fillStyle = color;
        ctx.font = "14px Poppins";
        const label =
          f.usn && f.usn !== "unknown" ? `${f.name} (${f.usn})` : "Unknown";
        const textY = y - 6 < 6 ? y + 14 : y - 6;
        ctx.fillText(label, x, textY);
      });
    }, 50);
    return () => clearInterval(drawLoop);
  }, [isRunning, facesMeta]);

  // ---------------- RECOGNITION CORE ----------------
  const getToken = () => localStorage.getItem("access_token");

  const captureAndRecognize = async () => {
    const video = videoRef.current;
    const capture = captureCanvasRef.current;
    if (!video || !capture) return;

    // Avoid sending a new frame while previous request is still processing
    if (busyRef.current) return;
    busyRef.current = true;

    // Use configured frame size to reduce payload and processing cost
    const frame_w = frameSizeRef.current.w || 320;
    const frame_h = frameSizeRef.current.h || 240;
    capture.width = frame_w;
    capture.height = frame_h;

    const ctx = capture.getContext("2d");
    // draw scaled frame to capture canvas
    try {
      ctx.drawImage(video, 0, 0, frame_w, frame_h);
    } catch (e) {
      // fallback to full-size draw
      const w = video.videoWidth || 640;
      const h = video.videoHeight || 480;
      capture.width = w;
      capture.height = h;
      ctx.drawImage(video, 0, 0, w, h);
    }
    const dataUrl = capture.toDataURL("image/jpeg");
    const base64Image = dataUrl.split(",")[1];

    try {
      const token = getToken();
      if (!token) {
        console.error("No token found");
        return;
      }

      const res = await fetch("http://127.0.0.1:8000/api/recognize/", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ image: base64Image, period }),
      });

      if (!res.ok) {
        console.error("recognize API failed", res.status);
        return;
      }

      const data = await res.json();

      if (data.frame_w && data.frame_h) {
        frameSizeRef.current = { w: data.frame_w, h: data.frame_h };
      }

      if (Array.isArray(data.faces)) setFacesMeta(data.faces);
      else setFacesMeta([]);

      if (Array.isArray(data.students)) {
        setRecognized((prev) => {
          const existing = new Set(prev.map((p) => p.usn));
          const newOnes = data.students.filter((s) => !existing.has(s.usn));
          return [...prev, ...newOnes];
        });
      }
    } catch (err) {
      console.error("captureAndRecognize error:", err);
    }
    finally {
      busyRef.current = false;
    }
  };

  // ---------------- START / STOP ----------------
  const startAttendance = async () => {
    if (!period) {
      alert("Select a period");
      return;
    }

    setIsRunning(true);
    setTimeLeft(15 * 60);
    setRecognized([]);
    setFacesMeta([]);
    frameSizeRef.current = { w: 320, h: 240 };

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { width: 640, height: 480 },
      });
      videoRef.current.srcObject = stream;
      streamRef.current = stream;

      await new Promise((resolve) => {
        if (videoRef.current.readyState >= 1) resolve();
        else {
          const handler = () => {
            resolve();
            videoRef.current.removeEventListener("loadedmetadata", handler);
          };
          videoRef.current.addEventListener("loadedmetadata", handler);
        }
      });

      // Capture at ~0.8-1.2s intervals; keep slightly conservative to avoid backlog
      captureIntervalRef.current = setInterval(() => {
        captureAndRecognize().catch((err) =>
          console.error("Frame loop error:", err)
        );
      }, 1200);
    } catch (err) {
      console.error("camera error:", err);
      alert("Cannot access webcam — check permissions or other apps using camera.");
      stopAttendance();
    }
  };

  const stopAttendance = () => {
    if (captureIntervalRef.current) {
      clearInterval(captureIntervalRef.current);
      captureIntervalRef.current = null;
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    if (videoRef.current) videoRef.current.srcObject = null;
    setIsRunning(false);
    console.log("Attendance stopped");
  };

  const formatTime = (s) => {
    const m = Math.floor(s / 60);
    const sec = s % 60;
    return `${m}:${sec < 10 ? "0" : ""}${sec}`;
  };

  // ---------------- UI ----------------
  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-950 via-blue-950 to-slate-950 relative">
      {/* Animated Background */}
      <div className="absolute inset-0 overflow-hidden pointer-events-none">
        <div className="absolute -top-40 -right-40 w-80 h-80 bg-blue-500/10 rounded-full blur-3xl animate-pulse"></div>
        <div className="absolute -bottom-40 -left-40 w-96 h-96 bg-purple-500/10 rounded-full blur-3xl animate-pulse" style={{ animationDelay: '1s' }}></div>
      </div>

      {/* Main Container */}
      <div className="w-full flex flex-col relative z-10 p-4 md:p-6 gap-4 min-h-screen">
        {/* Header */}
        <div className="flex-shrink-0 flex items-center justify-between px-4">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-lg bg-gradient-to-br from-blue-500 to-cyan-500 flex items-center justify-center shadow-lg">
              <svg className="w-6 h-6 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z" />
              </svg>
            </div>
            <div>
              <h1 className="text-xl font-bold bg-gradient-to-r from-blue-400 to-cyan-400 bg-clip-text text-transparent">Attendance Recognition</h1>
              <p className="text-xs text-slate-400">Faculty Portal</p>
            </div>
          </div>
          <div className="flex items-center gap-2 px-3 py-1.5 rounded-full bg-slate-800/50 border border-slate-700/50">
            <div className={`w-2 h-2 ${isRunning ? 'bg-green-500' : 'bg-yellow-500'} rounded-full animate-pulse`}></div>
            <span className="text-xs text-slate-300">{isRunning ? 'Active' : 'Ready'}</span>
          </div>
        </div>

        {/* Content Grid */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 flex-1 min-h-0">
          {/* Left: Controls & Camera */}
          <div className="flex flex-col bg-slate-900/40 backdrop-blur-xl rounded-xl border border-slate-700/50 overflow-hidden max-h-[calc(100vh-200px)]">
            <div className="flex-shrink-0 px-4 py-3 border-b border-slate-700/50 bg-slate-800/50">
              <h2 className="text-sm font-semibold text-white flex items-center gap-2">
                <svg className="w-4 h-4 text-cyan-400" fill="currentColor" viewBox="0 0 20 20">
                  <path fillRule="evenodd" d="M4 5a2 2 0 00-2 2v8a2 2 0 002 2h12a2 2 0 002-2V7a2 2 0 00-2-2h-1.586a1 1 0 01-.707-.293l-1.121-1.121A2 2 0 0011.172 3H8.828a2 2 0 00-1.414.586L6.293 4.707A1 1 0 015.586 5H4zm6 9a3 3 0 100-6 3 3 0 000 6z" clipRule="evenodd" />
                </svg>
                Live Recognition
                {isRunning && (
                  <span className="ml-auto text-xs text-cyan-400 font-bold">⏱ {formatTime(timeLeft)}</span>
                )}
              </h2>
            </div>

            <div className="flex-1 overflow-y-auto p-4 min-h-0">
              {/* Period Selection */}
              <div className="space-y-3 mb-4">
                <div>
                  <label className="text-xs font-medium text-slate-400 block mb-1">
                    Select Period
                  </label>
                  <select
                    value={period}
                    onChange={(e) => setPeriod(e.target.value)}
                    disabled={isRunning}
                    className="w-full bg-slate-800/50 border border-slate-600/50 px-3 py-2 rounded-lg text-sm text-white focus:ring-2 focus:ring-blue-500 focus:border-transparent outline-none disabled:opacity-50"
                  >
                    <option value="">-- Choose Period --</option>
                    {[1, 2, 3, 4].map((p) => (
                      <option key={p} value={p}>
                        Period {p}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              {/* Camera View */}
              {isRunning ? (
                <div className="space-y-3">
                  <div className="relative flex justify-center">
                    <div className="relative border-2 border-cyan-400/50 rounded-lg overflow-hidden shadow-lg w-full max-w-lg">
                      <video
                        ref={videoRef}
                        autoPlay
                        playsInline
                        muted
                        className="w-full h-auto rounded-lg"
                        style={{ maxHeight: '400px' }}
                      />
                      <canvas
                        ref={drawCanvasRef}
                        className="absolute top-0 left-0 pointer-events-none w-full h-full"
                      />
                      <canvas ref={captureCanvasRef} className="hidden" />
                      <div className="absolute top-2 right-2 flex items-center gap-1.5 px-2 py-1 bg-red-500/90 rounded-full">
                        <div className="w-1.5 h-1.5 bg-white rounded-full animate-pulse"></div>
                        <span className="text-xs font-semibold text-white">LIVE</span>
                      </div>
                    </div>
                  </div>
                </div>
              ) : (
                <div className="flex flex-col items-center justify-center py-12 text-center bg-slate-800/30 rounded-lg border border-slate-700/30">
                  <div className="w-20 h-20 bg-slate-800/50 rounded-full flex items-center justify-center border border-slate-600/50 mb-3">
                    <svg className="w-10 h-10 text-slate-500" fill="currentColor" viewBox="0 0 20 20">
                      <path fillRule="evenodd" d="M4 5a2 2 0 00-2 2v8a2 2 0 002 2h12a2 2 0 002-2V7a2 2 0 00-2-2h-1.586a1 1 0 01-.707-.293l-1.121-1.121A2 2 0 0011.172 3H8.828a2 2 0 00-1.414.586L6.293 4.707A1 1 0 015.586 5H4zm6 9a3 3 0 100-6 3 3 0 000 6z" clipRule="evenodd" />
                    </svg>
                  </div>
                  <h3 className="text-base font-semibold text-slate-300">Camera Ready</h3>
                  <p className="text-xs text-slate-500 mt-1">Select period and start attendance</p>
                </div>
              )}
            </div>

            {/* Control Buttons */}
            <div className="flex-shrink-0 p-4 border-t border-slate-700/50 bg-slate-800/50 flex gap-3">
              {!isRunning ? (
                <button
                  onClick={startAttendance}
                  className="flex-1 px-4 py-2.5 bg-gradient-to-r from-blue-600 to-cyan-600 hover:from-blue-700 hover:to-cyan-700 rounded-lg text-sm text-white font-semibold shadow-lg transition-all flex items-center justify-center gap-2"
                >
                  <svg className="w-4 h-4" fill="currentColor" viewBox="0 0 20 20">
                    <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM9.555 7.168A1 1 0 008 8v4a1 1 0 001.555.832l3-2a1 1 0 000-1.664l-3-2z" clipRule="evenodd" />
                  </svg>
                  Start Attendance
                </button>
              ) : (
                <button
                  onClick={stopAttendance}
                  className="flex-1 px-4 py-2.5 bg-gradient-to-r from-red-600 to-rose-600 hover:from-red-700 hover:to-rose-700 rounded-lg text-sm text-white font-semibold shadow-lg transition-all flex items-center justify-center gap-2"
                >
                  <svg className="w-4 h-4" fill="currentColor" viewBox="0 0 20 20">
                    <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM8 7a1 1 0 00-1 1v4a1 1 0 001 1h4a1 1 0 001-1V8a1 1 0 00-1-1H8z" clipRule="evenodd" />
                  </svg>
                  Stop Attendance
                </button>
              )}
            </div>
          </div>

          {/* Right: Recognized Students */}
          <div className="flex flex-col bg-slate-900/40 backdrop-blur-xl rounded-xl border border-slate-700/50 overflow-hidden">
            <div className="flex-shrink-0 px-4 py-3 border-b border-slate-700/50 bg-slate-800/50">
              <h2 className="text-sm font-semibold text-white flex items-center gap-2">
                <svg className="w-4 h-4 text-green-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
                </svg>
                Recognized Students
                <span className="ml-auto text-xs text-green-400 font-bold">{recognized.length}</span>
              </h2>
            </div>

            <div className="flex-1 overflow-y-auto p-4">
              {recognized.length === 0 ? (
                <div className="flex flex-col items-center justify-center h-full text-center py-16">
                  <div className="w-16 h-16 bg-slate-800/50 rounded-full flex items-center justify-center border border-slate-700/50 mb-3">
                    <svg className="w-8 h-8 text-slate-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M17 20h5v-2a3 3 0 00-5.356-1.857M17 20H7m10 0v-2c0-.656-.126-1.283-.356-1.857M7 20H2v-2a3 3 0 015.356-1.857M7 20v-2c0-.656.126-1.283.356-1.857m0 0a5.002 5.002 0 019.288 0M15 7a3 3 0 11-6 0 3 3 0 016 0zm6 3a2 2 0 11-4 0 2 2 0 014 0zM7 10a2 2 0 11-4 0 2 2 0 014 0z" />
                    </svg>
                  </div>
                  <h3 className="text-sm font-semibold text-slate-400">No students recognized yet</h3>
                  <p className="text-xs text-slate-500 mt-1">Start attendance to begin recognition</p>
                </div>
              ) : (
                <div className="space-y-2">
                  {recognized.map((s, i) => (
                    <div
                      key={i}
                      className="flex items-center justify-between p-3 bg-slate-800/50 border border-slate-700/50 rounded-lg hover:bg-slate-800/70 transition-all"
                    >
                      <div className="flex items-center gap-3">
                        <div className="w-10 h-10 bg-gradient-to-br from-blue-500 to-cyan-500 rounded-full flex items-center justify-center text-white font-bold text-sm">
                          {s.name?.charAt(0) || '?'}
                        </div>
                        <div>
                          <div className="text-sm font-semibold text-white">
                            {s.name || 'Unknown'}
                          </div>
                          <div className="text-xs text-slate-400">{s.usn || 'N/A'}</div>
                        </div>
                      </div>
                      <div className="px-2 py-1 bg-green-500/20 border border-green-500/50 rounded-full">
                        <span className="text-xs font-semibold text-green-400">
                          {s.status || 'Present'}
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Footer */}
        <div className="flex-shrink-0 px-4 py-2 border-t border-slate-800/50 flex items-center justify-between text-xs text-slate-500">
          <p>© 2025 Faculty Portal</p>
          <div className="flex items-center gap-3">
            <span className="flex items-center gap-1.5">
              <svg className="w-3 h-3 text-green-400" fill="currentColor" viewBox="0 0 20 20">
                <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-9.293a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z" clipRule="evenodd" />
              </svg>
              System Online
            </span>
          </div>
        </div>
      </div>
    </div>
  );
};

export default Recognition;
