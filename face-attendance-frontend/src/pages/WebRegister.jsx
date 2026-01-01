import React, { useState, useRef } from "react";
import Webcam from "react-webcam";
import axios from "axios";

const WebRegister = () => {
  const webcamRef = useRef(null);
  const [showCamera, setShowCamera] = useState(false);
  const [capturedImages, setCapturedImages] = useState([]);
  const [loading, setLoading] = useState(false);
  const [emailError, setEmailError] = useState("");

  const [formData, setFormData] = useState({
    first_name: "",
    last_name: "",
    usn: "",
    phone: "",
    email: "",
    branch: "",
    semester: "",
  });

  const isValidEmail = (email) =>
    /^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$/.test(email);

  const handleChange = (e) => {
    const { name, value } = e.target;

    if (name === "first_name" || name === "last_name") {
      if (/^[a-zA-Z]*$/.test(value))
        setFormData({ ...formData, [name]: value });
      return;
    }

    if (name === "usn") {
      if (/^[a-zA-Z0-9]*$/.test(value) && value.length <= 10)
        setFormData({ ...formData, usn: value.toUpperCase() });
      return;
    }

    if (name === "phone") {
      if (/^[0-9]*$/.test(value) && value.length <= 10)
        setFormData({ ...formData, phone: value });
      return;
    }

    if (name === "email") {
      setFormData({ ...formData, email: value });
      if (value && !isValidEmail(value)) {
        setEmailError("Invalid email format (e.g., example@gmail.com)");
      } else {
        setEmailError("");
      }
      return;
    }

    setFormData({ ...formData, [name]: value });
  };

  const capture = () => {
    if (webcamRef.current) {
      const imageSrc = webcamRef.current.getScreenshot();
      setCapturedImages((prev) => [...prev, imageSrc]);
    }
  };

  const captureMultiple = () => {
    setShowCamera(true);
    setCapturedImages([]);
    setTimeout(() => {
      let count = 0;
      const interval = setInterval(() => {
        capture();
        count++;
        if (count === 25) clearInterval(interval);
      }, 300);
    }, 5000);
  };

  const handleSubmit = async () => {
    for (const [key, value] of Object.entries(formData)) {
      if (!value) {
        alert(`⚠️ Please fill out the ${key.replace("_", " ")} field.`);
        return;
      }
    }

    if (!isValidEmail(formData.email)) {
      alert("❌ Please enter a valid email address.");
      return;
    }

    if (capturedImages.length < 25) {
      alert("⚠️ Please capture 25 images before submitting.");
      return;
    }

    try {
      setLoading(true);
      const token = localStorage.getItem("access_token");
      if (!token) {
        alert("❌ No faculty token found. Please login again.");
        return;
      }

      const response = await axios.post(
        "http://127.0.0.1:8000/api/web-capture-upload/",
        {
          ...formData,
          images: capturedImages,
        },
        {
          headers: {
            Authorization: `Bearer ${token}`,
            "Content-Type": "application/json",
          },
        }
      );

      alert("✅ Student registered successfully!");
      console.log("Response:", response.data);

      setFormData({
        first_name: "",
        last_name: "",
        usn: "",
        phone: "",
        email: "",
        branch: "",
        semester: "",
      });
      setCapturedImages([]);
      setShowCamera(false);
    } catch (error) {
      console.error(error.response?.data || error.message);
      alert("❌ Registration failed. Check console.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="h-screen w-full overflow-hidden bg-gradient-to-br from-slate-950 via-blue-950 to-slate-950 relative">
      {/* Animated Background */}
      <div className="absolute inset-0 overflow-hidden pointer-events-none">
        <div className="absolute -top-40 -right-40 w-80 h-80 bg-blue-500/10 rounded-full blur-3xl animate-pulse"></div>
        <div className="absolute -bottom-40 -left-40 w-96 h-96 bg-purple-500/10 rounded-full blur-3xl animate-pulse" style={{ animationDelay: '1s' }}></div>
      </div>

      {/* Main Container */}
      <div className="w-full flex flex-col relative z-10 p-4 md:p-6 gap-4">
        {/* Compact Header */}
        <div className="flex-shrink-0 flex items-center justify-between px-4">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-lg bg-gradient-to-br from-blue-500 to-cyan-500 flex items-center justify-center shadow-lg">
              <svg className="w-6 h-6 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M18 9v3m0 0v3m0-3h3m-3 0h-3m-2-5a4 4 0 11-8 0 4 4 0 018 0zM3 20a6 6 0 0112 0v1H3v-1z" />
              </svg>
            </div>
            <div>
              <h1 className="text-xl font-bold bg-gradient-to-r from-blue-400 to-cyan-400 bg-clip-text text-transparent">Student Registration</h1>
              <p className="text-xs text-slate-400">Faculty Portal</p>
            </div>
          </div>
          <div className="flex items-center gap-2 px-3 py-1.5 rounded-full bg-slate-800/50 border border-slate-700/50">
            <div className="w-2 h-2 bg-green-500 rounded-full animate-pulse"></div>
            <span className="text-xs text-slate-300">Active</span>
          </div>
        </div>

        {/* Content Grid - Horizontal Layout */}
        <div className="grid grid-cols-2 gap-4">
          {/* Left: Form */}
          <div className="flex flex-col min-h-0 bg-slate-900/40 backdrop-blur-xl rounded-xl border border-slate-700/50 overflow-hidden">
            <div className="flex-shrink-0 px-4 py-3 border-b border-slate-700/50 bg-slate-800/50">
              <h2 className="text-sm font-semibold text-white flex items-center gap-2">
                <svg className="w-4 h-4 text-blue-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                </svg>
                Registration Form
              </h2>
            </div>

            <div className="flex-1 min-h-0 overflow-y-auto p-4">
              <div className="grid grid-cols-2 gap-3">
                <div className="space-y-1">
                  <label className="text-xs font-medium text-slate-400">First Name</label>
                  <input
                    name="first_name"
                    placeholder="First name"
                    value={formData.first_name}
                    onChange={handleChange}
                    className="w-full bg-slate-800/50 border border-slate-600/50 px-3 py-2 rounded-lg text-sm text-white placeholder-slate-500 focus:ring-2 focus:ring-blue-500 focus:border-transparent outline-none"
                  />
                </div>
                <div className="space-y-1">
                  <label className="text-xs font-medium text-slate-400">Last Name</label>
                  <input
                    name="last_name"
                    placeholder="Last name"
                    value={formData.last_name}
                    onChange={handleChange}
                    className="w-full bg-slate-800/50 border border-slate-600/50 px-3 py-2 rounded-lg text-sm text-white placeholder-slate-500 focus:ring-2 focus:ring-blue-500 focus:border-transparent outline-none"
                  />
                </div>
                <div className="space-y-1">
                  <label className="text-xs font-medium text-slate-400">USN</label>
                  <input
                    name="usn"
                    placeholder="USN (Max 10)"
                    value={formData.usn}
                    onChange={handleChange}
                    maxLength="10"
                    className="w-full bg-slate-800/50 border border-slate-600/50 px-3 py-2 rounded-lg text-sm text-white uppercase placeholder-slate-500 focus:ring-2 focus:ring-cyan-500 focus:border-transparent outline-none"
                  />
                </div>
                <div className="space-y-1">
                  <label className="text-xs font-medium text-slate-400">Phone</label>
                  <input
                    name="phone"
                    placeholder="10 digits"
                    value={formData.phone}
                    onChange={handleChange}
                    maxLength="10"
                    className="w-full bg-slate-800/50 border border-slate-600/50 px-3 py-2 rounded-lg text-sm text-white placeholder-slate-500 focus:ring-2 focus:ring-green-500 focus:border-transparent outline-none"
                  />
                </div>
                <div className="col-span-2 space-y-1">
                  <label className="text-xs font-medium text-slate-400">Email</label>
                  <input
                    name="email"
                    placeholder="example@gmail.com"
                    value={formData.email}
                    onChange={handleChange}
                    className="w-full bg-slate-800/50 border border-slate-600/50 px-3 py-2 rounded-lg text-sm text-white placeholder-slate-500 focus:ring-2 focus:ring-purple-500 focus:border-transparent outline-none"
                  />
                  {emailError && <p className="text-red-400 text-xs">{emailError}</p>}
                </div>
                <div className="space-y-1">
                  <label className="text-xs font-medium text-slate-400">Branch</label>
                  <input
                    name="branch"
                    placeholder="CSE, ISE"
                    value={formData.branch}
                    onChange={handleChange}
                    className="w-full bg-slate-800/50 border border-slate-600/50 px-3 py-2 rounded-lg text-sm text-white placeholder-slate-500 focus:ring-2 focus:ring-yellow-500 focus:border-transparent outline-none"
                  />
                </div>
                <div className="space-y-1">
                  <label className="text-xs font-medium text-slate-400">Semester</label>
                  <select
                    name="semester"
                    value={formData.semester}
                    onChange={handleChange}
                    className="w-full bg-slate-800/50 border border-slate-600/50 px-3 py-2 rounded-lg text-sm text-white focus:ring-2 focus:ring-pink-500 focus:border-transparent outline-none"
                  >
                    <option value="">Select</option>
                    {[...Array(8)].map((_, i) => (
                      <option key={i + 1} value={i + 1}>Sem {i + 1}</option>
                    ))}
                  </select>
                </div>
              </div>
            </div>

            <div className="flex-shrink-0 p-4 border-t border-slate-700/50 bg-slate-800/50 flex gap-3">
              <button
                onClick={captureMultiple}
                disabled={loading}
                className="flex-1 px-4 py-2.5 bg-gradient-to-r from-blue-600 to-cyan-600 hover:from-blue-700 hover:to-cyan-700 rounded-lg text-sm text-white font-semibold shadow-lg transition-all disabled:opacity-50 flex items-center justify-center gap-2"
              >
                <svg className="w-4 h-4" fill="currentColor" viewBox="0 0 20 20">
                  <path fillRule="evenodd" d="M4 5a2 2 0 00-2 2v8a2 2 0 002 2h12a2 2 0 002-2V7a2 2 0 00-2-2h-1.586a1 1 0 01-.707-.293l-1.121-1.121A2 2 0 0011.172 3H8.828a2 2 0 00-1.414.586L6.293 4.707A1 1 0 015.586 5H4zm6 9a3 3 0 100-6 3 3 0 000 6z" clipRule="evenodd" />
                </svg>
                Capture
              </button>
              <button
                onClick={handleSubmit}
                disabled={loading}
                className="flex-1 px-4 py-2.5 bg-gradient-to-r from-green-600 to-emerald-600 hover:from-green-700 hover:to-emerald-700 rounded-lg text-sm text-white font-semibold shadow-lg transition-all disabled:opacity-50 flex items-center justify-center gap-2"
              >
                {loading ? (
                  <>
                    <svg className="w-4 h-4 animate-spin" fill="none" viewBox="0 0 24 24">
                      <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                      <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                    </svg>
                    Processing
                  </>
                ) : (
                  <>
                    <svg className="w-4 h-4" fill="currentColor" viewBox="0 0 20 20">
                      <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
                    </svg>
                    Register
                  </>
                )}
              </button>
            </div>
          </div>

          {/* Right: Camera */}
          <div className="flex flex-col min-h-0 bg-slate-900/40 backdrop-blur-xl rounded-xl border border-slate-700/50 overflow-hidden">
            <div className="flex-shrink-0 px-4 py-3 border-b border-slate-700/50 bg-slate-800/50">
              <h2 className="text-sm font-semibold text-white flex items-center gap-2">
                <svg className="w-4 h-4 text-cyan-400" fill="currentColor" viewBox="0 0 20 20">
                  <path fillRule="evenodd" d="M4 5a2 2 0 00-2 2v8a2 2 0 002 2h12a2 2 0 002-2V7a2 2 0 00-2-2h-1.586a1 1 0 01-.707-.293l-1.121-1.121A2 2 0 0011.172 3H8.828a2 2 0 00-1.414.586L6.293 4.707A1 1 0 015.586 5H4zm6 9a3 3 0 100-6 3 3 0 000 6z" clipRule="evenodd" />
                </svg>
                Camera Capture
                {showCamera && (
                  <span className="ml-auto text-xs text-cyan-400 font-bold">{capturedImages.length}/25</span>
                )}
              </h2>
            </div>

            <div className="flex-1 min-h-0 overflow-hidden p-4">
              {showCamera ? (
                <div className="h-full flex flex-col gap-3">
                  {capturedImages.length === 25 ? (
                    <div className="h-full flex flex-col items-center justify-center gap-6 animate-fadeIn">
                      <div className="w-20 h-20 bg-green-500/10 rounded-full flex items-center justify-center border border-green-500/50 shadow-[0_0_20px_rgba(34,197,94,0.3)]">
                        <svg className="w-10 h-10 text-green-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                        </svg>
                      </div>
                      <div className="text-center space-y-2">
                        <h3 className="text-xl font-bold text-white">Capture Complete</h3>
                        <p className="text-sm text-slate-400">Successfully captured 25 reference images.</p>
                      </div>
                      <div className="flex flex-col w-full max-w-[240px] gap-3 mt-2">
                        <button
                          onClick={handleSubmit}
                          disabled={loading}
                          className="w-full px-4 py-3 bg-gradient-to-r from-green-600 to-emerald-600 hover:from-green-500 hover:to-emerald-500 rounded-lg text-sm text-white font-bold shadow-lg transition-all transform hover:scale-[1.02] flex items-center justify-center gap-2"
                        >
                          {loading ? (
                            <svg className="w-4 h-4 animate-spin" fill="none" viewBox="0 0 24 24">
                              <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                              <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                            </svg>
                          ) : (
                            <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
                            </svg>
                          )}
                          Register Student
                        </button>
                        <button
                          onClick={captureMultiple}
                          disabled={loading}
                          className="w-full px-4 py-3 bg-slate-800 hover:bg-slate-700 border border-slate-600 hover:border-slate-500 rounded-lg text-sm text-slate-300 font-semibold transition-all flex items-center justify-center gap-2"
                        >
                          <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
                          </svg>
                          Recapture Images
                        </button>
                      </div>
                    </div>
                  ) : (
                    <>
                      <div className="relative flex-shrink-0 w-full">
                        <div className="w-full max-h-[42vh] aspect-video mx-auto">
                          <div className="relative border-2 border-cyan-400/50 rounded-lg overflow-hidden w-full h-full">
                            <Webcam
                              ref={webcamRef}
                              screenshotFormat="image/jpeg"
                              className="w-full h-full object-cover"
                              videoConstraints={{ facingMode: "user" }}
                            />
                            <div className="absolute top-2 right-2 flex items-center gap-1.5 px-2 py-1 bg-red-500/90 rounded-full">
                              <div className="w-1.5 h-1.5 bg-white rounded-full animate-pulse"></div>
                              <span className="text-xs font-semibold text-white">REC</span>
                            </div>
                          </div>
                        </div>
                      </div>

                      <div className="flex-shrink-0">
                        <div className="h-1.5 bg-slate-800 rounded-full overflow-hidden">
                          <div
                            className="h-full bg-gradient-to-r from-blue-500 to-cyan-500 transition-all duration-300"
                            style={{ width: `${(capturedImages.length / 25) * 100}%` }}
                          ></div>
                        </div>
                      </div>
                    </>
                  )}
                </div>
              ) : (
                <div className="h-full flex flex-col items-center justify-center gap-4">
                  <div className="w-24 h-24 bg-slate-800/50 rounded-full flex items-center justify-center border border-slate-600/50">
                    <svg className="w-12 h-12 text-slate-500" fill="currentColor" viewBox="0 0 20 20">
                      <path fillRule="evenodd" d="M4 5a2 2 0 00-2 2v8a2 2 0 002 2h12a2 2 0 002-2V7a2 2 0 00-2-2h-1.586a1 1 0 01-.707-.293l-1.121-1.121A2 2 0 0011.172 3H8.828a2 2 0 00-1.414.586L6.293 4.707A1 1 0 015.586 5H4zm6 9a3 3 0 100-6 3 3 0 000 6z" clipRule="evenodd" />
                    </svg>
                  </div>
                  <div className="text-center">
                    <h3 className="text-lg font-semibold text-slate-300">Camera Ready</h3>
                    <p className="text-xs text-slate-500 mt-1">Click capture to start</p>
                  </div>
                  <div className="flex gap-3">
                    <div className="text-center px-3 py-2 bg-slate-800/30 rounded-lg border border-slate-700/30">
                      <div className="text-lg font-bold text-blue-400">25</div>
                      <div className="text-xs text-slate-500">Frames</div>
                    </div>
                    <div className="text-center px-3 py-2 bg-slate-800/30 rounded-lg border border-slate-700/30">
                      <div className="text-lg font-bold text-cyan-400">HD</div>
                      <div className="text-xs text-slate-500">Quality</div>
                    </div>
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Compact Footer */}
        <div className="flex-shrink-0 px-4 py-2 border-t border-slate-800/50 flex items-center justify-between text-xs text-slate-500">
          <p>© 2025 Faculty Portal</p>
          <div className="flex items-center gap-3">
            <span className="flex items-center gap-1.5">
              <svg className="w-3 h-3 text-green-400" fill="currentColor" viewBox="0 0 20 20">
                <path fillRule="evenodd" d="M2.166 4.999A11.954 11.954 0 0010 1.944 11.954 11.954 0 0017.834 5c.11.65.166 1.32.166 2.001 0 5.225-3.34 9.67-8 11.317C5.34 16.67 2 12.225 2 7c0-.682.057-1.35.166-2.001zm11.541 3.708a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z" clipRule="evenodd" />
              </svg>
              Secured
            </span>
            <span>v2.0</span>
          </div>
        </div>
      </div>

      <style>{`
        @keyframes fadeIn {
          from {
            opacity: 0;
            transform: scale(0.8);
          }
          to {
            opacity: 1;
            transform: scale(1);
          }
        }
      `}</style>
    </div>
  );
};

export default WebRegister;
