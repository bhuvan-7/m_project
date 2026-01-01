// src/pages/ForgotPassword.jsx
import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import axios from "axios";
import { ArrowLeft, Mail, KeyRound, Lock, Loader2, CheckCircle2, AlertCircle } from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";

const ForgotPassword = () => {
    const navigate = useNavigate();
    const [step, setStep] = useState(1); // 1: Email, 2: OTP, 3: New Password
    const [email, setEmail] = useState("");
    const [otp, setOtp] = useState("");
    const [newPassword, setNewPassword] = useState("");
    const [confirmPassword, setConfirmPassword] = useState("");

    const [loading, setLoading] = useState(false);
    const [error, setError] = useState("");
    const [successMsg, setSuccessMsg] = useState("");

    const clearStatus = () => {
        setError("");
        setSuccessMsg("");
    };

    const handleSendOtp = async (e) => {
        e.preventDefault();
        clearStatus();
        setLoading(true);
        try {
            await axios.post("http://127.0.0.1:8000/api/send-otp/", { email });
            setSuccessMsg(`OTP sent to ${email}`);
            setTimeout(() => {
                setStep(2);
                clearStatus();
            }, 1500);
        } catch (err) {
            setError(err.response?.data?.error || "Failed to send OTP.");
        } finally {
            setLoading(false);
        }
    };

    const handleVerifyOtp = async (e) => {
        e.preventDefault();
        clearStatus();
        setLoading(true);
        try {
            await axios.post("http://127.0.0.1:8000/api/verify-otp/", { email, otp });
            setSuccessMsg("OTP Verified!");
            setTimeout(() => {
                setStep(3);
                clearStatus();
            }, 1000);
        } catch (err) {
            setError(err.response?.data?.error || "Invalid OTP.");
        } finally {
            setLoading(false);
        }
    };

    const handleResetPassword = async (e) => {
        e.preventDefault();
        clearStatus();

        if (newPassword !== confirmPassword) {
            setError("Passwords do not match.");
            return;
        }

        if (newPassword.length < 6) {
            setError("Password must be at least 6 characters.");
            return;
        }

        setLoading(true);
        try {
            await axios.post("http://127.0.0.1:8000/api/reset-password/", {
                email,
                otp,
                new_password: newPassword
            });
            setSuccessMsg("Password reset successfully! Redirecting...");
            setTimeout(() => navigate("/"), 2000);
        } catch (err) {
            setError(err.response?.data?.error || "Failed to reset password.");
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="min-h-screen flex items-center justify-center bg-slate-950 text-white p-6 relative overflow-hidden">
            {/* Background Ambience */}
            <div className="absolute inset-0 bg-gradient-to-br from-slate-950 via-slate-900 to-slate-950 z-0" />
            <div className="absolute top-[-20%] left-[-10%] w-[500px] h-[500px] bg-blue-500/10 rounded-full blur-[100px]" />
            <div className="absolute bottom-[-20%] right-[-10%] w-[500px] h-[500px] bg-cyan-500/10 rounded-full blur-[100px]" />

            <motion.div
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                className="w-full max-w-md bg-slate-900/60 backdrop-blur-xl border border-slate-700/50 rounded-2xl p-8 shadow-2xl relative z-10"
            >
                <Link to="/login" className="absolute top-8 left-8 text-slate-400 hover:text-white transition-colors">
                    <ArrowLeft size={20} />
                </Link>

                <div className="text-center mb-8 mt-4">
                    <h2 className="text-2xl font-bold bg-clip-text text-transparent bg-gradient-to-r from-blue-400 to-cyan-400">
                        {step === 1 && "Forgot Password"}
                        {step === 2 && "Verify OTP"}
                        {step === 3 && "Reset Password"}
                    </h2>
                    <p className="text-slate-400 text-sm mt-2">
                        {step === 1 && "Enter your registered email to receive an OTP."}
                        {step === 2 && `Enter the 6-digit code sent to ${email}`}
                        {step === 3 && "Create a new secure password."}
                    </p>
                </div>

                {error && (
                    <motion.div initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: "auto" }} className="mb-4 bg-red-500/10 border border-red-500/20 text-red-400 p-3 rounded-lg text-sm flex items-center gap-2">
                        <AlertCircle size={16} /> {error}
                    </motion.div>
                )}

                {successMsg && (
                    <motion.div initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: "auto" }} className="mb-4 bg-green-500/10 border border-green-500/20 text-green-400 p-3 rounded-lg text-sm flex items-center gap-2">
                        <CheckCircle2 size={16} /> {successMsg}
                    </motion.div>
                )}

                {/* STEP 1: Email Input */}
                {step === 1 && (
                    <form onSubmit={handleSendOtp} className="space-y-6">
                        <div>
                            <label className="block text-xs font-mono text-slate-400 uppercase tracking-wider mb-2">Email Address</label>
                            <div className="relative">
                                <Mail className="absolute left-3 top-3 text-slate-500" size={18} />
                                <input
                                    type="email"
                                    required
                                    className="w-full bg-slate-800/50 border border-slate-700 rounded-lg py-3 pl-10 pr-4 focus:ring-2 focus:ring-blue-500 outline-none transition-all"
                                    placeholder="student@example.com"
                                    value={email}
                                    onChange={(e) => setEmail(e.target.value)}
                                />
                            </div>
                        </div>
                        <button disabled={loading} className="w-full py-3 bg-blue-600 hover:bg-blue-500 rounded-lg font-bold transition-all flex justify-center items-center shadow-lg shadow-blue-500/20">
                            {loading ? <Loader2 className="animate-spin" /> : "Send OTP"}
                        </button>
                    </form>
                )}

                {/* STEP 2: OTP Input */}
                {step === 2 && (
                    <form onSubmit={handleVerifyOtp} className="space-y-6">
                        <div>
                            <label className="block text-xs font-mono text-slate-400 uppercase tracking-wider mb-2">One-Time Password</label>
                            <div className="relative">
                                <KeyRound className="absolute left-3 top-3 text-slate-500" size={18} />
                                <input
                                    type="text"
                                    required
                                    maxLength={6}
                                    className="w-full bg-slate-800/50 border border-slate-700 rounded-lg py-3 pl-10 pr-4 focus:ring-2 focus:ring-blue-500 outline-none transition-all tracking-widest text-lg font-mono"
                                    placeholder="000000"
                                    value={otp}
                                    onChange={(e) => setOtp(e.target.value)}
                                />
                            </div>
                        </div>
                        <button disabled={loading} className="w-full py-3 bg-cyan-600 hover:bg-cyan-500 rounded-lg font-bold transition-all flex justify-center items-center shadow-lg shadow-cyan-500/20">
                            {loading ? <Loader2 className="animate-spin" /> : "Verify Code"}
                        </button>
                        <button type="button" onClick={() => setStep(1)} className="w-full text-xs text-slate-500 hover:text-white mt-4">Resend / Change Email</button>
                    </form>
                )}

                {/* STEP 3: New Password */}
                {step === 3 && (
                    <form onSubmit={handleResetPassword} className="space-y-6">
                        <div>
                            <label className="block text-xs font-mono text-slate-400 uppercase tracking-wider mb-2">New Password</label>
                            <div className="relative">
                                <Lock className="absolute left-3 top-3 text-slate-500" size={18} />
                                <input
                                    type="password"
                                    required
                                    className="w-full bg-slate-800/50 border border-slate-700 rounded-lg py-3 pl-10 pr-4 focus:ring-2 focus:ring-green-500 outline-none transition-all"
                                    placeholder="New Password"
                                    value={newPassword}
                                    onChange={(e) => setNewPassword(e.target.value)}
                                />
                            </div>
                        </div>
                        <div>
                            <label className="block text-xs font-mono text-slate-400 uppercase tracking-wider mb-2">Confirm Password</label>
                            <div className="relative">
                                <Lock className="absolute left-3 top-3 text-slate-500" size={18} />
                                <input
                                    type="password"
                                    required
                                    className="w-full bg-slate-800/50 border border-slate-700 rounded-lg py-3 pl-10 pr-4 focus:ring-2 focus:ring-green-500 outline-none transition-all"
                                    placeholder="Confirm Password"
                                    value={confirmPassword}
                                    onChange={(e) => setConfirmPassword(e.target.value)}
                                />
                            </div>
                        </div>
                        <button disabled={loading} className="w-full py-3 bg-green-600 hover:bg-green-500 rounded-lg font-bold transition-all flex justify-center items-center shadow-lg shadow-green-500/20">
                            {loading ? <Loader2 className="animate-spin" /> : "Reset Password"}
                        </button>
                    </form>
                )}

            </motion.div>
        </div>
    );
};

export default ForgotPassword;
