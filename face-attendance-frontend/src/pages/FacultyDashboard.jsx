import React, { useState, useEffect } from "react";
import { Link, Routes, Route, useLocation, useNavigate } from "react-router-dom";
import axios from "axios";
import WebRegister from "./WebRegister";
import Recognition from "./Recognition";
import AttendanceRecords from "./AttendanceRecords";

const FacultyDashboard = () => {
  const location = useLocation();
  const navigate = useNavigate();
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);

  // Fetch dashboard stats
  useEffect(() => {
    const fetchStats = async () => {
      try {
        const token = localStorage.getItem("access_token");
        if (!token) {
          navigate("/");
          return;
        }

        const response = await axios.get("http://127.0.0.1:8000/api/dashboard-stats/", {
          headers: {
            Authorization: `Bearer ${token}`,
          },
        });

        setStats(response.data);
      } catch (error) {
        console.error("Failed to fetch dashboard stats:", error);
        if (error.response?.status === 401) {
          navigate("/");
        }
      } finally {
        setLoading(false);
      }
    };

    if (location.pathname === "/faculty" || location.pathname === "/faculty/") {
      fetchStats();
    }
  }, [location.pathname, navigate]);

  // Logout handler with confirmation
  const handleLogout = () => {
    const confirmLogout = window.confirm("Are you sure you want to logout?");
    if (confirmLogout) {
      localStorage.removeItem("access_token");
      localStorage.removeItem("refresh_token");
      sessionStorage.clear();
      navigate("/");
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-950 via-blue-950 to-slate-950 text-white flex flex-col relative overflow-x-hidden">
      {/* Animated Background */}
      <div className="absolute inset-0 overflow-hidden pointer-events-none">
        <div className="absolute top-0 -left-4 w-96 h-96 bg-blue-500/20 rounded-full blur-3xl animate-pulse"></div>
        <div className="absolute bottom-0 -right-4 w-96 h-96 bg-cyan-500/20 rounded-full blur-3xl animate-pulse" style={{ animationDelay: '1s' }}></div>
        <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-96 h-96 bg-purple-500/10 rounded-full blur-3xl animate-pulse" style={{ animationDelay: '2s' }}></div>
      </div>

      {/* ====== Top Bar ====== */}
      <header className="backdrop-blur-xl bg-slate-900/60 border-b border-slate-700/50 shadow-lg sticky top-0 z-50 relative">
        <div className="max-w-7xl mx-auto px-6 py-4 flex justify-between items-center">
          {/* Logo / Title */}
          <h1 className="text-2xl font-bold tracking-wide bg-gradient-to-r from-cyan-400 to-blue-400 bg-clip-text text-transparent">
            Faculty Dashboard
          </h1>

          {/* Navigation */}
          <nav className="flex space-x-6 items-center">
            <Link
              to="/faculty"
              className={`transition-all duration-300 font-medium px-4 py-2 rounded-lg ${
                location.pathname === "/faculty"
                  ? "bg-cyan-500/20 text-cyan-400 border border-cyan-400/30"
                  : "text-slate-300 hover:text-cyan-400 hover:bg-slate-800/50"
              }`}
            >
              Home
            </Link>
            <Link
              to="/faculty/register"
              className={`transition-all duration-300 font-medium px-4 py-2 rounded-lg ${
                location.pathname.includes("register")
                  ? "bg-cyan-500/20 text-cyan-400 border border-cyan-400/30"
                  : "text-slate-300 hover:text-cyan-400 hover:bg-slate-800/50"
              }`}
            >
              Register Student
            </Link>
            <Link
              to="/faculty/recognition"
              className={`transition-all duration-300 font-medium px-4 py-2 rounded-lg ${
                location.pathname.includes("recognition")
                  ? "bg-cyan-500/20 text-cyan-400 border border-cyan-400/30"
                  : "text-slate-300 hover:text-cyan-400 hover:bg-slate-800/50"
              }`}
            >
              Take Attendance
            </Link>
            <Link
              to="/faculty/attendance-records"
              className={`transition-all duration-300 font-medium px-4 py-2 rounded-lg ${
                location.pathname.includes("attendance-records")
                  ? "bg-cyan-500/20 text-cyan-400 border border-cyan-400/30"
                  : "text-slate-300 hover:text-cyan-400 hover:bg-slate-800/50"
              }`}
            >
              Attendance Records
            </Link>

            {/* Logout Button */}
            <button
              onClick={handleLogout}
              className="ml-4 bg-slate-700/50 text-slate-300 px-4 py-2 rounded-lg font-medium hover:bg-slate-600/50 hover:text-white transition-all duration-200 border border-slate-600/50"
            >
              Logout
            </button>
          </nav>
        </div>
      </header>

      {/* ====== Main Content ====== */}
      <main className="flex-1 p-8 relative overflow-y-auto">
        <div className="max-w-7xl mx-auto">
          <Routes>
            {/* Faculty Home Page */}
            <Route
              path="/"
              element={
                <div className="space-y-6">
                  {/* Welcome Section */}
                  <div className="bg-slate-900/40 backdrop-blur-xl rounded-2xl border border-slate-700/50 shadow-2xl p-8">
                    <h2 className="text-3xl font-bold bg-gradient-to-r from-cyan-400 to-blue-400 bg-clip-text text-transparent">
                      Dashboard Overview
                    </h2>
                    <p className="text-slate-400 mt-2">
                      Track your students' attendance and performance
                    </p>
                  </div>

                  {/* Stats Cards */}
                  {loading ? (
                    <div className="flex items-center justify-center py-12">
                      <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-cyan-400"></div>
                    </div>
                  ) : stats ? (
                    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
                      {/* Total Students */}
                      <div className="bg-slate-900/40 backdrop-blur-xl rounded-xl border border-slate-700/50 p-6 hover:border-cyan-400/50 transition-all duration-300">
                        <div className="flex items-center justify-between">
                          <div>
                            <p className="text-slate-400 text-sm">Total Students</p>
                            <p className="text-3xl font-bold text-white mt-2">{stats.total_students}</p>
                            <p className="text-green-400 text-sm mt-1">↑ {stats.students_this_month} this month</p>
                          </div>
                          <div className="w-12 h-12 bg-blue-500/20 rounded-lg flex items-center justify-center">
                            <svg className="w-6 h-6 text-blue-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4.354a4 4 0 110 5.292M15 21H3v-1a6 6 0 0112 0v1zm0 0h6v-1a6 6 0 00-9-5.197M13 7a4 4 0 11-8 0 4 4 0 018 0z" />
                            </svg>
                          </div>
                        </div>
                      </div>

                      {/* Today's Attendance */}
                      <div className="bg-slate-900/40 backdrop-blur-xl rounded-xl border border-slate-700/50 p-6 hover:border-cyan-400/50 transition-all duration-300">
                        <div className="flex items-center justify-between">
                          <div>
                            <p className="text-slate-400 text-sm">Today's Attendance</p>
                            <p className="text-3xl font-bold text-white mt-2">{stats.today_attendance.percentage}%</p>
                            <p className="text-green-400 text-sm mt-1">{stats.today_attendance.present} present</p>
                          </div>
                          <div className="w-12 h-12 bg-green-500/20 rounded-lg flex items-center justify-center">
                            <svg className="w-6 h-6 text-green-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
                            </svg>
                          </div>
                        </div>
                      </div>

                      {/* Weekly Average */}
                      <div className="bg-slate-900/40 backdrop-blur-xl rounded-xl border border-slate-700/50 p-6 hover:border-cyan-400/50 transition-all duration-300">
                        <div className="flex items-center justify-between">
                          <div>
                            <p className="text-slate-400 text-sm">Weekly Average</p>
                            <p className="text-3xl font-bold text-white mt-2">{stats.weekly_average.percentage}%</p>
                            <p className="text-slate-400 text-sm mt-1">Last 7 days</p>
                          </div>
                          <div className="w-12 h-12 bg-orange-500/20 rounded-lg flex items-center justify-center">
                            <svg className="w-6 h-6 text-orange-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" />
                            </svg>
                          </div>
                        </div>
                      </div>

                      {/* Active Sessions */}
                      <div className="bg-slate-900/40 backdrop-blur-xl rounded-xl border border-slate-700/50 p-6 hover:border-cyan-400/50 transition-all duration-300">
                        <div className="flex items-center justify-between">
                          <div>
                            <p className="text-slate-400 text-sm">Active Sessions</p>
                            <p className="text-3xl font-bold text-white mt-2">{stats.active_sessions}</p>
                            <p className="text-cyan-400 text-sm mt-1">{stats.total_sessions} total sessions</p>
                          </div>
                          <div className="w-12 h-12 bg-cyan-500/20 rounded-lg flex items-center justify-center">
                            <svg className="w-6 h-6 text-cyan-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 21V5a2 2 0 00-2-2H7a2 2 0 00-2 2v16m14 0h2m-2 0h-5m-9 0H3m2 0h5M9 7h1m-1 4h1m4-4h1m-1 4h1m-5 10v-5a1 1 0 011-1h2a1 1 0 011 1v5m-4 0h4" />
                            </svg>
                          </div>
                        </div>
                      </div>
                    </div>
                  ) : null}

                  {/* Charts and Activity Row */}
                  {stats && (
                    <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                      {/* Attendance Chart */}
                      <div className="lg:col-span-2 bg-slate-900/40 backdrop-blur-xl rounded-xl border border-slate-700/50 p-6">
                        <h3 className="text-xl font-semibold text-white mb-4">Weekly Attendance Trend</h3>
                        <div className="space-y-4">
                          {stats.weekly_trend.map((item, index) => {
                            const colors = ["bg-cyan-500", "bg-blue-500", "bg-green-500", "bg-orange-500", "bg-purple-500", "bg-pink-500", "bg-yellow-500"];
                            return (
                              <div key={index}>
                                <div className="flex justify-between text-sm mb-1">
                                  <span className="text-slate-300">{item.day}</span>
                                  <span className="text-white font-medium">{item.percentage}%</span>
                                </div>
                                <div className="w-full bg-slate-800/50 rounded-full h-2.5">
                                  <div
                                    className={`${colors[index % colors.length]} h-2.5 rounded-full transition-all duration-500`}
                                    style={{ width: `${item.percentage}%` }}
                                  ></div>
                                </div>
                              </div>
                            );
                          })}
                        </div>
                      </div>

                      {/* Recent Activity */}
                      <div className="bg-slate-900/40 backdrop-blur-xl rounded-xl border border-slate-700/50 p-6">
                        <h3 className="text-xl font-semibold text-white mb-4">Recent Activity</h3>
                        <div className="space-y-4">
                          {stats.recent_activity.length === 0 ? (
                            <p className="text-slate-500 text-sm text-center py-4">No recent activity</p>
                          ) : (
                            stats.recent_activity.map((activity, index) => (
                              <div key={index} className="flex items-start gap-3 p-3 rounded-lg bg-slate-800/30 hover:bg-slate-800/50 transition-colors">
                                <div className="w-8 h-8 bg-cyan-500/20 rounded-lg flex items-center justify-center flex-shrink-0">
                                  <svg className="w-4 h-4 text-cyan-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d={activity.type === 'registration' ? "M18 9v3m0 0v3m0-3h3m-3 0h-3m-2-5a4 4 0 11-8 0 4 4 0 018 0zM3 20a6 6 0 0112 0v1H3v-1z" : "M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"} />
                                  </svg>
                                </div>
                                <div className="flex-1 min-w-0">
                                  <p className="text-sm text-white">{activity.action}</p>
                                  <p className="text-xs text-slate-400 mt-0.5">{activity.time}</p>
                                </div>
                              </div>
                            ))
                          )}
                        </div>
                      </div>
                    </div>
                  )}

                  {/* Quick Actions */}
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                    <Link
                      to="/faculty/register"
                      className="group bg-slate-900/40 backdrop-blur-xl rounded-xl border border-slate-700/50 p-6 hover:border-cyan-400/50 transition-all duration-300 hover:shadow-lg hover:shadow-cyan-500/20"
                    >
                      <div className="flex items-center gap-4">
                        <div className="w-12 h-12 bg-blue-500/20 rounded-lg flex items-center justify-center group-hover:scale-110 transition-transform">
                          <svg className="w-6 h-6 text-blue-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M18 9v3m0 0v3m0-3h3m-3 0h-3m-2-5a4 4 0 11-8 0 4 4 0 018 0zM3 20a6 6 0 0112 0v1H3v-1z" />
                          </svg>
                        </div>
                        <div className="text-left">
                          <h3 className="text-lg font-semibold text-white group-hover:text-cyan-400 transition-colors">Register Student</h3>
                          <p className="text-sm text-slate-400">Add new student profiles</p>
                        </div>
                      </div>
                    </Link>

                    <Link
                      to="/faculty/recognition"
                      className="group bg-slate-900/40 backdrop-blur-xl rounded-xl border border-slate-700/50 p-6 hover:border-cyan-400/50 transition-all duration-300 hover:shadow-lg hover:shadow-cyan-500/20"
                    >
                      <div className="flex items-center gap-4">
                        <div className="w-12 h-12 bg-green-500/20 rounded-lg flex items-center justify-center group-hover:scale-110 transition-transform">
                          <svg className="w-6 h-6 text-green-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
                          </svg>
                        </div>
                        <div className="text-left">
                          <h3 className="text-lg font-semibold text-white group-hover:text-cyan-400 transition-colors">Take Attendance</h3>
                          <p className="text-sm text-slate-400">Start recognition session</p>
                        </div>
                      </div>
                    </Link>
                  </div>
                </div>
              }
            />

            {/* Register Student Page */}
            <Route path="register" element={<WebRegister />} />

            {/* Recognition Page */}
            <Route path="recognition" element={<Recognition />} />

            {/* Attendance Records Page */}
            <Route path="attendance-records" element={<AttendanceRecords />} />
          </Routes>
        </div>
      </main>

      {/* ====== Footer ====== */}
      <footer className="backdrop-blur-xl bg-slate-900/60 border-t border-slate-700/50 py-4 text-center text-slate-400 text-sm relative">
        <p>© {new Date().getFullYear()} Face Attendance System · Faculty Portal</p>
      </footer>
    </div>
  );
};

export default FacultyDashboard;
