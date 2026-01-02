// src/pages/Login.jsx
import React, { useState, useCallback, useEffect } from "react";
import { useNavigate, Link } from "react-router-dom";
import axios from "axios";
import { User, Lock, AlertCircle, Loader2, ArrowLeft, ShieldCheck, GraduationCap, BarChart3, Users, FileText, CalendarCheck, Bot, Cpu, Globe, Wifi, Activity } from "lucide-react";
import Particles from "react-tsparticles";
import { loadFull } from "tsparticles";
import { motion, AnimatePresence } from "framer-motion";

const Login = () => {
  // Existing state
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [currentTime, setCurrentTime] = useState(new Date().toLocaleTimeString());

  // New state for View Management: 'initial', 'faculty', 'student'
  const [view, setView] = useState("initial");

  const navigate = useNavigate();

  // Update time for HUD
  useEffect(() => {
    const timer = setInterval(() => {
      setCurrentTime(new Date().toLocaleTimeString());
    }, 1000);
    return () => clearInterval(timer);
  }, []);

  // Initialize Particles (Wireframe / Robot Network Mesh)
  const particlesInit = useCallback(async (engine) => {
    await loadFull(engine);
  }, []);

  // Login Handler (Preserved Logic)
  // Login Handler (Preserved Logic)
  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError("");

    try {
      const response = await axios.post("http://127.0.0.1:8000/api/token/", {
        username,
        password,
      });

      // Get user info to verify role BEFORE finalizing login state
      const token = response.data.access;
      const userResponse = await axios.get(
        "http://127.0.0.1:8000/api/protected/",
        {
          headers: { Authorization: `Bearer ${token}` },
        }
      );

      const role = userResponse.data.role; // Backend role
      const isSuperUser = userResponse.data.is_superuser; // Superuser flag

      // 🔒 Strict Role Enforcement
      if (view === "faculty" && role !== "faculty" && !isSuperUser) {
        throw new Error("Access RESTRICTED to Faculty members only.");
      }
      if (view === "student" && role !== "student") {
        throw new Error("Access RESTRICTED to Students only.");
      }

      // ✅ Login Successful & Role Verified
      localStorage.setItem("access_token", token);
      localStorage.setItem("refresh_token", response.data.refresh);

      if (role === "faculty") navigate("/faculty");
      else navigate("/student");

    } catch (error) {
      console.error(error.response?.data || error.message);
      localStorage.removeItem("access_token");
      localStorage.removeItem("refresh_token");

      // Extract nice error message
      const msg = error.response?.data?.detail || error.message || "Login failed.";
      setError(msg);
    } finally {
      setLoading(false);
    }
  };

  const resetView = () => {
    setView("initial");
    setError("");
    setUsername("");
    setPassword("");
  };

  // UI Components
  const FeatureItem = ({ icon: Icon, text }) => (
    <div className="flex items-center gap-3 text-cyan-100/90 mb-3">
      <div className="p-2 bg-cyan-500/20 rounded-lg backdrop-blur-sm border border-cyan-500/30">
        <Icon size={18} className="text-cyan-300" />
      </div>
      <span className="text-base font-medium tracking-wide">{text}</span>
    </div>
  );

  return (
    <div className="relative min-h-screen flex items-center justify-center bg-slate-950 text-slate-100 overflow-hidden font-sans selection:bg-cyan-500/30">

      {/* Background - Deep Tech Gradient */}
      <div className="absolute inset-0 bg-gradient-to-br from-slate-950 via-slate-900 to-slate-950 z-0" />

      {/* --- HUD LAYOUT ELEMENTS --- */}
      {view === "initial" && (
        <>
          {/* Top Left - System Status */}
          <div className="absolute top-8 left-8 z-20 hidden md:block opacity-70">
            <div className="flex items-center gap-3 text-cyan-500 mb-2 font-mono text-xs tracking-widest">
              <Activity size={16} className="animate-pulse" />
              <span>SYSTEM_STATUS: ONLINE</span>
            </div>
            <div className="h-[1px] w-32 bg-gradient-to-r from-cyan-500/50 to-transparent"></div>
            <div className="mt-1 text-[10px] text-cyan-400/50 font-mono">
              <div>LAT: 12.9716° N</div>
              <div>LNG: 77.5946° E</div>
              <div>SERVER: RUNNING</div>
            </div>
          </div>

          {/* Top Right - Network & Time */}
          <div className="absolute top-8 right-8 z-20 hidden md:block opacity-70 text-right">
            <div className="flex items-center justify-end gap-3 text-cyan-500 mb-2 font-mono text-xs tracking-widest">
              <span>SECURE_CONNECTION</span>
              <Wifi size={16} />
            </div>
            <div className="h-[1px] w-32 ml-auto bg-gradient-to-l from-cyan-500/50 to-transparent"></div>
            <div className="mt-1 text-[10px] text-cyan-400/50 font-mono">
              <div className="text-lg font-bold text-cyan-100/80">{currentTime}</div>
              <div>IP: 192.168.1.X</div>
            </div>
          </div>

          {/* Bottom Left - Decorative Data Stream */}
          <div className="absolute bottom-8 left-8 z-20 hidden lg:block opacity-30 pointer-events-none select-none">
            <div className="font-mono text-[10px] text-cyan-500/50 leading-tight">
              {Array.from({ length: 12 }).map((_, i) => (
                <div key={i}>{Math.random().toString(16).substring(2, 14).toUpperCase()}</div>
              ))}
            </div>
          </div>
        </>
      )}

      {/* Bottom Right - Footer Info */}
      <div className="absolute bottom-8 right-8 z-20 hidden md:block opacity-70 text-right">
        <div className="flex items-center justify-end gap-2 text-cyan-500/60 font-mono text-xs">
          <Globe size={14} />
          <span>SAS_INTERNAL_NETWORK_V2.4</span>
        </div>
      </div>

      {/* Scanning Line - Left */}
      <div className="absolute left-0 top-0 bottom-0 w-[1px] bg-gradient-to-b from-transparent via-cyan-500/20 to-transparent z-10 hidden xl:block"></div>

      {/* Scanning Line - Right */}
      <div className="absolute right-0 top-0 bottom-0 w-[1px] bg-gradient-to-b from-transparent via-cyan-500/20 to-transparent z-10 hidden xl:block"></div>


      {/* Robot Wireframe Particles */}
      <Particles
        id="tsparticles"
        init={particlesInit}
        options={{
          background: { color: "transparent" },
          fpsLimit: 60,
          interactivity: {
            detectsOn: "canvas",
            events: {
              onHover: { enable: true, mode: "grab" },
              onClick: { enable: true, mode: "push" },
              resize: true,
            },
            modes: {
              grab: { distance: 200, line_linked: { opacity: 0.8 } },
              push: { particles_nb: 4 },
            },
          },
          particles: {
            color: { value: "#06b6d4" }, // Cyan-500
            links: {
              color: "#0891b2", // Cyan-600
              distance: 150,
              enable: true,
              opacity: 0.4,
              width: 1.5,
              triangles: {
                enable: true,
                opacity: 0.05, // Subtle mesh effect
              },
            },
            move: {
              enable: true,
              speed: 1.5,
              direction: "none",
              outModes: { default: "bounce" },
              random: false,
              straight: false,
              attract: { enable: false, rotateX: 600, rotateY: 1200 },
            },
            number: { value: 60, density: { enable: true, area: 800 } },
            opacity: { value: 0.7 },
            shape: { type: "circle" }, // Keep simple nodes for wireframe feel
            size: { value: { min: 2, max: 4 } },
          },
        }}
        className="absolute inset-0 z-0 pointer-events-none"
      />

      <div className="relative z-10 w-full max-w-7xl h-[700px] flex items-center justify-center p-6">

        <AnimatePresence mode="wait">

          {/* === 1. INITIAL VIEW === */}
          {view === "initial" && (
            <motion.div
              key="initial"
              initial={{ opacity: 0, scale: 0.9, y: 20 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 1.1, filter: "blur(10px)" }}
              transition={{ duration: 0.5, ease: "easeOut" }}
              className="flex flex-col items-center justify-center text-center space-y-12 max-w-4xl"
            >
              <div className="space-y-6">
                <div className="relative inline-block">
                  <div className="absolute inset-0 bg-cyan-500 blur-2xl opacity-20 animate-pulse-slow"></div>
                  <div className="relative p-6 rounded-full bg-slate-900 border border-cyan-500/50 shadow-[0_0_30px_rgba(6,182,212,0.3)] backdrop-blur-md">
                    <Bot size={80} className="text-cyan-400" />
                  </div>
                  {/* Decorative Circuit Lines */}
                  <div className="absolute -left-12 top-1/2 w-12 h-[2px] bg-gradient-to-r from-transparent to-cyan-500/50"></div>
                  <div className="absolute -right-12 top-1/2 w-12 h-[2px] bg-gradient-to-l from-transparent to-cyan-500/50"></div>
                </div>

                <h1 className="text-6xl font-extrabold tracking-tighter text-white drop-shadow-2xl">
                  Smart <span className="text-transparent bg-clip-text bg-gradient-to-r from-cyan-400 to-blue-500">Attendance</span> System
                </h1>
                <p className="text-xl text-cyan-100/70 max-w-2xl mx-auto leading-relaxed tracking-wide font-light">
                  Next-gen Facial Recognition Based Automated Attendance System. <br />
                  <span className="text-cyan-400 font-mono text-sm uppercase tracking-widest">[ System Online ]</span>
                </p>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-8 w-full max-w-2xl mt-8">
                {/* Faculty Button */}
                <button
                  onClick={() => setView("faculty")}
                  className="group relative overflow-hidden p-8 bg-slate-900/60 border border-slate-700/50 hover:border-cyan-400/80 rounded-2xl shadow-2xl transition-all duration-300 hover:-translate-y-2 text-left backdrop-blur-xl"
                >
                  <div className="absolute inset-0 bg-gradient-to-br from-cyan-500/5 to-transparent opacity-0 group-hover:opacity-100 transition-opacity duration-300" />
                  <div className="absolute top-0 right-0 p-4 opacity-10 group-hover:opacity-20 transition-opacity">
                    <Cpu size={120} className="text-cyan-400" />
                  </div>
                  <div className="relative z-10">
                    <div className="w-14 h-14 bg-cyan-500/10 rounded-xl flex items-center justify-center mb-5 text-cyan-400 border border-cyan-500/20 group-hover:scale-110 transition-transform duration-300">
                      <Users size={28} />
                    </div>
                    <h3 className="text-2xl font-bold text-white mb-2 font-mono tracking-tight">Faculty_Portal</h3>
                    <p className="text-slate-400 text-sm">Access neural analytics & classroom controls.</p>
                  </div>
                </button>

                {/* Student Button */}
                <button
                  onClick={() => setView("student")}
                  className="group relative overflow-hidden p-8 bg-slate-900/60 border border-slate-700/50 hover:border-blue-400/80 rounded-2xl shadow-2xl transition-all duration-300 hover:-translate-y-2 text-left backdrop-blur-xl"
                >
                  <div className="absolute inset-0 bg-gradient-to-br from-blue-500/5 to-transparent opacity-0 group-hover:opacity-100 transition-opacity duration-300" />
                  <div className="absolute top-0 right-0 p-4 opacity-10 group-hover:opacity-20 transition-opacity">
                    <GraduationCap size={120} className="text-blue-400" />
                  </div>
                  <div className="relative z-10">
                    <div className="w-14 h-14 bg-blue-500/10 rounded-xl flex items-center justify-center mb-5 text-blue-400 border border-blue-500/20 group-hover:scale-110 transition-transform duration-300">
                      <GraduationCap size={28} />
                    </div>
                    <h3 className="text-2xl font-bold text-white mb-2 font-mono tracking-tight">Student_Portal</h3>
                    <p className="text-slate-400 text-sm">View biometric logs & academic trajectory.</p>
                  </div>
                </button>
              </div>
            </motion.div>
          )}

          {/* === 2. SPLIT VIEW (FACULTY or STUDENT) === */}
          {(view === "faculty" || view === "student") && (
            <motion.div
              key="split-view"
              className="flex w-full h-full bg-slate-900/80 rounded-3xl shadow-[0_0_50px_rgba(0,0,0,0.5)] overflow-hidden border border-slate-700 backdrop-blur-2xl"
              initial={{ opacity: 0, scale: 0.95 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0, scale: 1.05 }}
              transition={{ duration: 0.4, ease: "easeOut" }}
            >
              {/* --- FACULTY LAYOUT: Left Info | Right Form --- */}
              {view === "faculty" && (
                <>
                  {/* Left Panel (Info) */}
                  <motion.div
                    initial={{ x: 50, opacity: 0 }}
                    animate={{ x: 0, opacity: 1 }}
                    transition={{ delay: 0.2, duration: 0.5, ease: "circOut" }}
                    className="hidden lg:flex w-1/2 bg-slate-900 text-white p-12 flex-col justify-between relative overflow-hidden border-r border-slate-700"
                  >
                    <div className="absolute inset-0 bg-[radial-gradient(circle_at_top_right,_var(--tw-gradient-stops))] from-cyan-900/40 via-slate-900 to-slate-900" />
                    {/* Tech grid overlay */}
                    <div className="absolute inset-0 opacity-10" style={{ backgroundImage: 'linear-gradient(rgba(6,182,212,0.1) 1px, transparent 1px), linear-gradient(90deg, rgba(6,182,212,0.1) 1px, transparent 1px)', backgroundSize: '40px 40px' }}></div>

                    <div className="relative z-10">
                      <div className="flex items-center gap-3 mb-8 text-cyan-400">
                        <div className="p-2 bg-cyan-900/30 rounded border border-cyan-500/30">
                          <Bot size={24} />
                        </div>
                        <span className="text-sm font-bold tracking-[0.2em] uppercase font-mono">Faculty Module</span>
                      </div>

                      <h2 className="text-4xl font-bold leading-tight mb-6 tracking-tight">Faculty <br /> <span className="text-cyan-400">Portal</span></h2>
                      <p className="text-cyan-100/70 text-lg mb-8 font-light">
                        Manage attendance, view reports, and track student performance efficiently.
                      </p>

                      <div className="space-y-4">
                        <FeatureItem icon={Activity} text="Live Dashboard Metrics & Active Sessions" />
                        <FeatureItem icon={Bot} text="Smart Face Recognition Attendance" />
                        <FeatureItem icon={Users} text="Student Registry & Profile Management" />
                        <FeatureItem icon={BarChart3} text="Weekly Trends & Analytics Reports" />
                      </div>
                    </div>

                    <div className="relative z-10 flex items-center justify-between text-xs text-cyan-600/60 mt-8 font-mono border-t border-cyan-900/30 pt-4">
                      <span>SYS: ONLINE</span>
                      <span>© 2024 SAS.AI</span>
                    </div>
                  </motion.div>

                  {/* Right Panel (Login Form) */}
                  <motion.div
                    initial={{ x: -50, opacity: 0 }}
                    animate={{ x: 0, opacity: 1 }}
                    transition={{ delay: 0.2, duration: 0.5, ease: "circOut" }}
                    className="w-full lg:w-1/2 p-12 flex flex-col justify-center relative bg-slate-950/50"
                  >
                    <button onClick={resetView} className="absolute top-8 left-8 text-slate-500 hover:text-cyan-400 transition-colors flex items-center gap-2 text-sm font-medium">
                      <ArrowLeft size={16} /> <span className="font-mono">BACK_TO_ROOT</span>
                    </button>

                    <div className="max-w-sm mx-auto w-full">
                      <h2 className="text-3xl font-bold text-white mb-2">Faculty Login</h2>
                      <p className="text-slate-400 mb-8 font-mono text-sm">Welcome back! Please enter your details.</p>

                      <form onSubmit={handleSubmit} className="space-y-5">
                        {error && (
                          <div className="flex items-center gap-2 p-3 bg-red-900/20 border border-red-500/30 rounded-lg text-red-400 text-sm animate-pulse">
                            <AlertCircle className="h-4 w-4" />
                            {error}
                          </div>
                        )}
                        <div>
                          <label className="block text-xs font-semibold text-cyan-200/50 mb-1 uppercase tracking-wider font-mono">Username</label>
                          <div className="relative group">
                            <User className="absolute left-3 top-3 text-slate-500 group-focus-within:text-cyan-400 transition-colors" size={18} />
                            <input
                              type="text"
                              value={username}
                              onChange={(e) => setUsername(e.target.value)}
                              className="w-full pl-10 pr-4 py-3 bg-slate-900/80 border border-slate-700/50 rounded-xl focus:ring-2 focus:ring-cyan-500/50 focus:border-cyan-500 outline-none transition-all text-white placeholder-slate-700"
                              placeholder="Enter your username"
                              required
                            />
                          </div>
                        </div>

                        <div>
                          <label className="block text-xs font-semibold text-cyan-200/50 mb-1 uppercase tracking-wider font-mono">Password</label>
                          <div className="relative group">
                            <Lock className="absolute left-3 top-3 text-slate-500 group-focus-within:text-cyan-400 transition-colors" size={18} />
                            <input
                              type="password"
                              value={password}
                              onChange={(e) => setPassword(e.target.value)}
                              className="w-full pl-10 pr-4 py-3 bg-slate-900/80 border border-slate-700/50 rounded-xl focus:ring-2 focus:ring-cyan-500/50 focus:border-cyan-500 outline-none transition-all text-white placeholder-slate-700"
                              placeholder="Enter your password"
                              required
                            />
                          </div>
                        </div>

                        <button
                          type="submit"
                          disabled={loading}
                          className="w-full py-3 bg-gradient-to-r from-cyan-600 to-blue-600 hover:from-cyan-500 hover:to-blue-500 text-white font-bold rounded-xl shadow-[0_0_20px_rgba(6,182,212,0.3)] hover:shadow-[0_0_30px_rgba(6,182,212,0.5)] transition-all flex items-center justify-center gap-2 mt-4 tracking-wide border border-cyan-400/20"
                        >
                          {loading ? <Loader2 className="animate-spin" size={20} /> : "Login"}
                        </button>
                      </form>
                    </div>
                  </motion.div>
                </>
              )}

              {/* --- STUDENT LAYOUT: Left Form | Right Info --- */}
              {view === "student" && (
                <>
                  {/* Left Panel (Login Form) */}
                  <motion.div
                    initial={{ x: 50, opacity: 0 }}
                    animate={{ x: 0, opacity: 1 }}
                    transition={{ delay: 0.2, duration: 0.5, ease: "circOut" }}
                    className="w-full lg:w-1/2 p-12 flex flex-col justify-center relative order-2 lg:order-1 bg-slate-950/50"
                  >
                    <button onClick={resetView} className="absolute top-8 right-8 text-slate-500 hover:text-blue-400 transition-colors flex items-center gap-2 text-sm font-medium z-50">
                      <ArrowLeft size={16} /> <span className="font-mono">BACK_TO_ROOT</span>
                    </button>

                    <div className="max-w-sm mx-auto w-full">
                      <h2 className="text-3xl font-bold text-white mb-2">Student Login</h2>
                      <p className="text-slate-400 mb-8 font-mono text-sm">Welcome back! Please enter your details.</p>

                      <form onSubmit={handleSubmit} className="space-y-5">
                        {error && (
                          <div className="flex items-center gap-2 p-3 bg-red-900/20 border border-red-500/30 rounded-lg text-red-400 text-sm animate-pulse">
                            <AlertCircle className="h-4 w-4" />
                            {error}
                          </div>
                        )}
                        <div>
                          <label className="block text-xs font-semibold text-blue-200/50 mb-1 uppercase tracking-wider font-mono">Email</label>
                          <div className="relative group">
                            <User className="absolute left-3 top-3 text-slate-500 group-focus-within:text-blue-400 transition-colors" size={18} />
                            <input
                              type="email"
                              value={username}
                              onChange={(e) => setUsername(e.target.value)}
                              className="w-full pl-10 pr-4 py-3 bg-slate-900/80 border border-slate-700/50 rounded-xl focus:ring-2 focus:ring-blue-500/50 focus:border-blue-500 outline-none transition-all text-white placeholder-slate-700"
                              placeholder="Enter your Email"
                              required
                            />
                          </div>
                        </div>

                        <div>
                          <label className="block text-xs font-semibold text-blue-200/50 mb-1 uppercase tracking-wider font-mono">Password</label>
                          <div className="relative group">
                            <Lock className="absolute left-3 top-3 text-slate-500 group-focus-within:text-blue-400 transition-colors" size={18} />
                            <input
                              type="password"
                              value={password}
                              onChange={(e) => setPassword(e.target.value)}
                              className="w-full pl-10 pr-4 py-3 bg-slate-900/80 border border-slate-700/50 rounded-xl focus:ring-2 focus:ring-blue-500/50 focus:border-blue-500 outline-none transition-all text-white placeholder-slate-700"
                              placeholder="Enter your password"
                              required
                            />
                          </div>
                          <div className="flex justify-end mt-2">
                            <Link to="/forgot-password" className="text-xs text-blue-400 hover:text-blue-300 transition-colors hover:underline">
                              Forgot Password?
                            </Link>
                          </div>
                        </div>

                        <button
                          type="submit"
                          disabled={loading}
                          className="w-full py-3 bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-500 hover:to-indigo-500 text-white font-bold rounded-xl shadow-[0_0_20px_rgba(59,130,246,0.3)] hover:shadow-[0_0_30px_rgba(59,130,246,0.5)] transition-all flex items-center justify-center gap-2 mt-4 tracking-wide border border-blue-400/20"
                        >
                          {loading ? <Loader2 className="animate-spin" size={20} /> : "Login"}
                        </button>
                      </form>
                    </div>
                  </motion.div>

                  {/* Right Panel (Info) */}
                  <motion.div
                    initial={{ x: -50, opacity: 0 }}
                    animate={{ x: 0, opacity: 1 }}
                    transition={{ delay: 0.2, duration: 0.5, ease: "circOut" }}
                    className="hidden lg:flex w-1/2 bg-slate-900 text-white p-12 flex-col justify-between relative overflow-hidden border-l border-slate-700 order-1 lg:order-2"
                  >
                    <div className="absolute inset-0 bg-[radial-gradient(circle_at_top_left,_var(--tw-gradient-stops))] from-blue-900/40 via-slate-900 to-slate-900" />
                    {/* Tech grid overlay */}
                    <div className="absolute inset-0 opacity-10" style={{ backgroundImage: 'linear-gradient(rgba(59,130,246,0.1) 1px, transparent 1px), linear-gradient(90deg, rgba(59,130,246,0.1) 1px, transparent 1px)', backgroundSize: '40px 40px' }}></div>

                    <div className="relative z-10">
                      <div className="flex items-center gap-3 mb-8 text-blue-400">
                        <div className="p-2 bg-blue-900/30 rounded border border-blue-500/30">
                          <GraduationCap size={24} />
                        </div>
                        <span className="text-sm font-bold tracking-[0.2em] uppercase font-mono">Student Module</span>
                      </div>

                      <h2 className="text-4xl font-bold leading-tight mb-6 tracking-tight">Student <br /> <span className="text-blue-400">Portal</span></h2>
                      <p className="text-blue-100/80 text-lg mb-8 font-light">
                        View your attendance records, track your progress, and get performance updates.
                      </p>

                      <div className="space-y-4">
                        <FeatureItem icon={User} text="Personalized Profile & Academic Info" />
                        <FeatureItem icon={CalendarCheck} text="Real-time Period-wise Status" />
                        <FeatureItem icon={BarChart3} text="Overall, Monthly & Weekly Stats" />
                        <FeatureItem icon={FileText} text="Comprehensive Attendance History" />
                      </div>
                    </div>

                    <div className="relative z-10 flex items-center justify-between text-xs text-blue-600/60 mt-8 font-mono border-t border-blue-900/30 pt-4">
                      <span>SYS: ONLINE</span>
                      <span>© 2024 SAS.AI</span>
                    </div>
                  </motion.div>
                </>
              )}

            </motion.div>
          )}

        </AnimatePresence>
      </div>
    </div>
  );
};

export default Login;
