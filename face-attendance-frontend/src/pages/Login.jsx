// src/pages/Login.jsx
import React, { useState, useCallback } from "react";
import { useNavigate } from "react-router-dom";
import axios from "axios";
import { Eye, EyeOff, User, Lock, AlertCircle, Loader2 } from "lucide-react";
import Particles from "react-tsparticles";
import { loadFull } from "tsparticles";

const Login = () => {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const navigate = useNavigate();

  // Initialize Particles
  const particlesInit = useCallback(async (engine) => {
    await loadFull(engine);
  }, []);

  // Login Handler
  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError("");

    try {
      const response = await axios.post("http://127.0.0.1:8000/api/token/", {
        username,
        password,
      });

      localStorage.setItem("access_token", response.data.access);
      localStorage.setItem("refresh_token", response.data.refresh);

      const userResponse = await axios.get(
        "http://127.0.0.1:8000/api/protected/",
        {
          headers: { Authorization: `Bearer ${response.data.access}` },
        }
      );

      const role = userResponse.data.role;
      if (role === "faculty") navigate("/faculty");
      else navigate("/student");
    } catch (error) {
      console.error(error.response?.data || error.message);
      setError("Login failed. Please check your credentials and try again.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="relative min-h-screen flex bg-gray-950 text-gray-100 overflow-hidden">
      {/* 🌌 Particles Background */}
      <Particles
        id="tsparticles"
        init={particlesInit}
        options={{
          background: { color: "transparent" },
          fpsLimit: 60,
          interactivity: {
            events: {
              onHover: { enable: true, mode: "repulse" },
              resize: true,
            },
            modes: { repulse: { distance: 100, duration: 0.3 } },
          },
          particles: {
            color: { value: "#60A5FA" },
            links: {
              color: "#3B82F6",
              distance: 130,
              enable: true,
              opacity: 0.2,
              width: 1,
            },
            move: {
              enable: true,
              speed: 0.8,
              direction: "none",
              outModes: { default: "out" },
            },
            number: { value: 80 },
            opacity: { value: 0.4 },
            shape: { type: "circle" },
            size: { value: { min: 1, max: 3 } },
          },
          detectRetina: true,
        }}
        className="absolute inset-0"
      />

      {/* Left Info Section */}
      <div className="w-1/2 hidden lg:flex flex-col justify-center pl-20 relative z-10">
        <h1 className="text-5xl font-extrabold bg-gradient-to-r from-blue-400 to-indigo-500 bg-clip-text text-transparent">
          Smart Attendance System
        </h1>
        <p className="mt-6 text-gray-300 text-lg max-w-md leading-relaxed">
          An AI-powered facial recognition platform designed for modern
          institutions — secure, efficient, and fully automated.
        </p>
        <p className="mt-4 text-gray-500 text-sm italic">
          Revolutionizing attendance with intelligence and precision.
        </p>
        <div className="mt-10 h-px w-1/3 bg-gradient-to-r from-blue-500/50 to-transparent"></div>
      </div>

      {/* Right Login Section */}
      <div className="w-full lg:w-1/2 flex justify-center items-center relative z-10 p-6">
        <div className="w-full max-w-md bg-white/10 backdrop-blur-xl rounded-3xl border border-white/10 shadow-2xl p-8">
          {/* Header */}
          <div className="text-center mb-8">
            <h2 className="text-3xl font-bold text-white tracking-wide">
              Attendance Portal
            </h2>
            <p className="text-gray-400 mt-2 text-sm">
              Sign in to access attendance system
            </p>
            <p className="text-gray-500 mt-1 text-xs">
              Students: Use your email or USN • Password: Your USN
            </p>
            <p className="text-gray-600 mt-1 text-xs">
              Faculty: Use your username
            </p>
          </div>

          {/* Form */}
          <form onSubmit={handleSubmit} className="space-y-6">
            {error && (
              <div className="flex items-center gap-2 p-3 bg-red-500/10 border border-red-400/30 rounded-xl text-red-300 text-sm">
                <AlertCircle className="h-4 w-4" />
                {error}
              </div>
            )}

            {/* Username/Email */}
            <div>
              <label className="block text-sm font-medium text-gray-300 mb-1">
                {username.includes('@') ? 'Email / USN' : 'Email / USN / Username'}
              </label>
              <div className="relative">
                <User className="absolute left-3 top-3 text-gray-400" />
                <input
                  type="text"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  placeholder={username.includes('@') ? "Enter your email" : "Enter email, USN, or username"}
                  className="w-full pl-10 pr-3 py-2 bg-gray-800/60 border border-gray-700 rounded-xl focus:ring-2 focus:ring-blue-500 outline-none text-gray-100 placeholder-gray-500"
                  required
                />
              </div>
              {username && !username.includes('@') && (
                <p className="text-xs text-gray-500 mt-1">
                  Students: Enter your email or USN (password is your USN)
                </p>
              )}
            </div>

            {/* Password */}
            <div>
              <label className="block text-sm font-medium text-gray-300 mb-1">
                Password
              </label>
              <div className="relative">
                <Lock className="absolute left-3 top-3 text-gray-400" />
                <input
                  type={showPassword ? "text" : "password"}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter password"
                  className="w-full pl-10 pr-10 py-2 bg-gray-800/60 border border-gray-700 rounded-xl focus:ring-2 focus:ring-blue-500 outline-none text-gray-100 placeholder-gray-500"
                  required
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className="absolute right-3 top-2.5 text-gray-400 hover:text-gray-200"
                >
                  {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
                </button>
              </div>
            </div>

            {/* Submit Button */}
            <button
              type="submit"
              disabled={loading}
              className="w-full py-2 bg-gradient-to-r from-blue-600 to-indigo-700 text-white font-semibold rounded-xl hover:opacity-90 transition-all shadow-md shadow-blue-500/20 flex items-center justify-center gap-2"
            >
              {loading ? (
                <>
                  <Loader2 className="animate-spin h-4 w-4" />
                  Signing in...
                </>
              ) : (
                "Sign In"
              )}
            </button>
          </form>

          {/* Footer */}
          <p className="mt-6 text-center text-xs text-gray-500">
            Secure access • Face Recognition Attendance System
          </p>
        </div>
      </div>
    </div>
  );
};

export default Login;
