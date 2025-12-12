import React, { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import axios from "axios";
import { Calendar, Clock, TrendingUp, User, Mail, Phone, GraduationCap, CheckCircle, XCircle, AlertCircle } from "lucide-react";

const StudentDashboard = () => {
  const navigate = useNavigate();
  const [dashboardData, setDashboardData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // Fetch dashboard data
  useEffect(() => {
    const fetchDashboardData = async () => {
      try {
        const token = localStorage.getItem("access_token");
        if (!token) {
          navigate("/");
          return;
        }

        const response = await axios.get("http://127.0.0.1:8000/api/student-dashboard/", {
          headers: {
            Authorization: `Bearer ${token}`,
          },
        });

        setDashboardData(response.data);
        setError("");
      } catch (error) {
        console.error("Failed to fetch dashboard data:", error);
        if (error.response?.status === 401) {
          navigate("/");
        } else {
          setError("Failed to load dashboard data. Please try again.");
        }
      } finally {
        setLoading(false);
      }
    };

    fetchDashboardData();
  }, [navigate]);

  // Logout handler
  const handleLogout = () => {
    const confirmLogout = window.confirm("Are you sure you want to logout?");
    if (confirmLogout) {
      localStorage.removeItem("access_token");
      localStorage.removeItem("refresh_token");
      sessionStorage.clear();
      navigate("/");
    }
  };

  // Format date for display
  const formatDate = (dateString) => {
    const date = new Date(dateString);
    return date.toLocaleDateString("en-US", { 
      weekday: "short", 
      year: "numeric", 
      month: "short", 
      day: "numeric" 
    });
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
            Student Dashboard
          </h1>

          {/* Logout Button */}
          <button
            onClick={handleLogout}
            className="bg-slate-700/50 text-slate-300 px-4 py-2 rounded-lg font-medium hover:bg-slate-600/50 hover:text-white transition-all duration-200 border border-slate-600/50"
          >
            Logout
          </button>
        </div>
      </header>

      {/* ====== Main Content ====== */}
      <main className="flex-1 p-8 relative overflow-y-auto">
        <div className="max-w-7xl mx-auto">
          {loading ? (
            <div className="flex items-center justify-center py-12">
              <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-cyan-400"></div>
            </div>
          ) : error ? (
            <div className="bg-red-500/10 border border-red-400/30 rounded-xl p-4 text-red-300 flex items-center gap-2">
              <AlertCircle className="h-5 w-5" />
              {error}
            </div>
          ) : dashboardData ? (
            <div className="space-y-6">
              {/* Welcome Section with Profile */}
              <div className="bg-slate-900/40 backdrop-blur-xl rounded-2xl border border-slate-700/50 shadow-2xl p-8">
                <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-6">
                  <div>
                    <h2 className="text-3xl font-bold bg-gradient-to-r from-cyan-400 to-blue-400 bg-clip-text text-transparent">
                      Welcome back, {dashboardData.profile.first_name}! 👋
                    </h2>
                    <p className="text-slate-400 mt-2">
                      View your attendance records and statistics
                    </p>
                  </div>
                  
                  {/* Profile Card */}
                  <div className="bg-slate-800/50 rounded-xl p-6 border border-slate-700/50 min-w-[280px]">
                    <div className="space-y-3">
                      <div className="flex items-center gap-3">
                        <User className="h-5 w-5 text-cyan-400" />
                        <div>
                          <p className="text-xs text-slate-400">USN</p>
                          <p className="text-white font-semibold">{dashboardData.profile.usn}</p>
                        </div>
                      </div>
                      {dashboardData.profile.email && (
                        <div className="flex items-center gap-3">
                          <Mail className="h-5 w-5 text-cyan-400" />
                          <div>
                            <p className="text-xs text-slate-400">Email</p>
                            <p className="text-white text-sm">{dashboardData.profile.email}</p>
                          </div>
                        </div>
                      )}
                      {dashboardData.profile.phone && (
                        <div className="flex items-center gap-3">
                          <Phone className="h-5 w-5 text-cyan-400" />
                          <div>
                            <p className="text-xs text-slate-400">Phone</p>
                            <p className="text-white text-sm">{dashboardData.profile.phone}</p>
                          </div>
                        </div>
                      )}
                      {dashboardData.profile.branch && (
                        <div className="flex items-center gap-3">
                          <GraduationCap className="h-5 w-5 text-cyan-400" />
                          <div>
                            <p className="text-xs text-slate-400">Branch</p>
                            <p className="text-white text-sm">{dashboardData.profile.branch} - Sem {dashboardData.profile.semester}</p>
                          </div>
                        </div>
                      )}
                    </div>
                  </div>
                </div>
              </div>

              {/* Stats Cards */}
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
                {/* Overall Attendance */}
                <div className="bg-slate-900/40 backdrop-blur-xl rounded-xl border border-slate-700/50 p-6 hover:border-cyan-400/50 transition-all duration-300">
                  <div className="flex items-center justify-between">
                    <div>
                      <p className="text-slate-400 text-sm">Overall Attendance</p>
                      <p className="text-3xl font-bold text-white mt-2">{dashboardData.overall_stats.percentage}%</p>
                      <p className="text-cyan-400 text-sm mt-1">
                        {dashboardData.overall_stats.total_present} / {dashboardData.overall_stats.total_records} classes
                      </p>
                    </div>
                    <div className="w-12 h-12 bg-cyan-500/20 rounded-lg flex items-center justify-center">
                      <TrendingUp className="w-6 h-6 text-cyan-400" />
                    </div>
                  </div>
                </div>

                {/* Today's Attendance */}
                <div className="bg-slate-900/40 backdrop-blur-xl rounded-xl border border-slate-700/50 p-6 hover:border-cyan-400/50 transition-all duration-300">
                  <div className="flex items-center justify-between">
                    <div>
                      <p className="text-slate-400 text-sm">Today's Status</p>
                      <p className={`text-3xl font-bold mt-2 ${
                        dashboardData.today.status === "Present" ? "text-green-400" : 
                        dashboardData.today.status === "Absent" ? "text-red-400" : 
                        "text-yellow-400"
                      }`}>
                        {dashboardData.today.status === "Present" ? "✓" : dashboardData.today.status === "Absent" ? "✗" : "?"}
                      </p>
                      <p className={`text-sm mt-1 ${
                        dashboardData.today.status === "Present" ? "text-green-400" : 
                        dashboardData.today.status === "Absent" ? "text-red-400" : 
                        "text-yellow-400"
                      }`}>
                        {dashboardData.today.status}
                      </p>
                    </div>
                    <div className={`w-12 h-12 rounded-lg flex items-center justify-center ${
                      dashboardData.today.status === "Present" ? "bg-green-500/20" : 
                      dashboardData.today.status === "Absent" ? "bg-red-500/20" : 
                      "bg-yellow-500/20"
                    }`}>
                      {dashboardData.today.status === "Present" ? (
                        <CheckCircle className="w-6 h-6 text-green-400" />
                      ) : dashboardData.today.status === "Absent" ? (
                        <XCircle className="w-6 h-6 text-red-400" />
                      ) : (
                        <Clock className="w-6 h-6 text-yellow-400" />
                      )}
                    </div>
                  </div>
                </div>

                {/* Weekly Average */}
                <div className="bg-slate-900/40 backdrop-blur-xl rounded-xl border border-slate-700/50 p-6 hover:border-cyan-400/50 transition-all duration-300">
                  <div className="flex items-center justify-between">
                    <div>
                      <p className="text-slate-400 text-sm">Weekly Average</p>
                      <p className="text-3xl font-bold text-white mt-2">{dashboardData.weekly_stats.percentage}%</p>
                      <p className="text-slate-400 text-sm mt-1">
                        {dashboardData.weekly_stats.present} / {dashboardData.weekly_stats.total} classes
                      </p>
                    </div>
                    <div className="w-12 h-12 bg-orange-500/20 rounded-lg flex items-center justify-center">
                      <Calendar className="w-6 h-6 text-orange-400" />
                    </div>
                  </div>
                </div>

                {/* Monthly Average */}
                <div className="bg-slate-900/40 backdrop-blur-xl rounded-xl border border-slate-700/50 p-6 hover:border-cyan-400/50 transition-all duration-300">
                  <div className="flex items-center justify-between">
                    <div>
                      <p className="text-slate-400 text-sm">Monthly Average</p>
                      <p className="text-3xl font-bold text-white mt-2">{dashboardData.monthly_stats.percentage}%</p>
                      <p className="text-slate-400 text-sm mt-1">
                        {dashboardData.monthly_stats.present} / {dashboardData.monthly_stats.total} classes
                      </p>
                    </div>
                    <div className="w-12 h-12 bg-purple-500/20 rounded-lg flex items-center justify-center">
                      <Calendar className="w-6 h-6 text-purple-400" />
                    </div>
                  </div>
                </div>
              </div>

              {/* Today's Periods & Weekly Trend Row */}
              <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                {/* Today's Periods */}
                {dashboardData.today.periods.length > 0 && (
                  <div className="bg-slate-900/40 backdrop-blur-xl rounded-xl border border-slate-700/50 p-6">
                    <h3 className="text-xl font-semibold text-white mb-4 flex items-center gap-2">
                      <Clock className="h-5 w-5 text-cyan-400" />
                      Today's Periods
                    </h3>
                    <div className="space-y-3">
                      {dashboardData.today.periods.map((period, index) => (
                        <div key={index} className="flex items-center justify-between p-3 rounded-lg bg-slate-800/30">
                          <div className="flex items-center gap-3">
                            <div className={`w-2 h-2 rounded-full ${
                              period.status === "Present" ? "bg-green-400" : "bg-red-400"
                            }`}></div>
                            <span className="text-white font-medium">Period {period.period}</span>
                          </div>
                          <span className={`text-sm font-medium ${
                            period.status === "Present" ? "text-green-400" : "text-red-400"
                          }`}>
                            {period.status}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Weekly Attendance Trend */}
                <div className={`bg-slate-900/40 backdrop-blur-xl rounded-xl border border-slate-700/50 p-6 ${dashboardData.today.periods.length > 0 ? 'lg:col-span-2' : 'lg:col-span-3'}`}>
                  <h3 className="text-xl font-semibold text-white mb-4 flex items-center gap-2">
                    <TrendingUp className="h-5 w-5 text-cyan-400" />
                    Weekly Attendance Trend
                  </h3>
                  <div className="space-y-4">
                    {dashboardData.weekly_trend.map((item, index) => {
                      const colors = ["bg-cyan-500", "bg-blue-500", "bg-green-500", "bg-orange-500", "bg-purple-500", "bg-pink-500", "bg-yellow-500"];
                      return (
                        <div key={index}>
                          <div className="flex justify-between items-center text-sm mb-2">
                            <div className="flex items-center gap-3">
                              <span className="text-slate-300 font-medium w-20">{item.day.substring(0, 3)}</span>
                              <span className="text-slate-500 text-xs">{item.date_short}</span>
                            </div>
                            <div className="flex items-center gap-4">
                              <span className="text-slate-400 text-xs">
                                {item.present}P / {item.absent}A
                              </span>
                              <span className="text-white font-medium w-14 text-right">{item.percentage}%</span>
                            </div>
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
              </div>

              {/* Recent Attendance Records */}
              <div className="bg-slate-900/40 backdrop-blur-xl rounded-xl border border-slate-700/50 p-6">
                <h3 className="text-xl font-semibold text-white mb-4 flex items-center gap-2">
                  <Calendar className="h-5 w-5 text-cyan-400" />
                  Recent Attendance Records
                </h3>
                <div className="overflow-x-auto">
                  <table className="w-full">
                    <thead>
                      <tr className="border-b border-slate-700/50">
                        <th className="text-left py-3 px-4 text-slate-400 font-medium text-sm">Date</th>
                        <th className="text-left py-3 px-4 text-slate-400 font-medium text-sm">Day</th>
                        <th className="text-left py-3 px-4 text-slate-400 font-medium text-sm">Period</th>
                        <th className="text-left py-3 px-4 text-slate-400 font-medium text-sm">Status</th>
                        <th className="text-left py-3 px-4 text-slate-400 font-medium text-sm">Time</th>
                      </tr>
                    </thead>
                    <tbody>
                      {dashboardData.recent_attendance.length === 0 ? (
                        <tr>
                          <td colSpan="5" className="text-center py-8 text-slate-500">
                            No attendance records found
                          </td>
                        </tr>
                      ) : (
                        dashboardData.recent_attendance.map((record, index) => (
                          <tr key={index} className="border-b border-slate-800/50 hover:bg-slate-800/30 transition-colors">
                            <td className="py-3 px-4 text-white">{record.date_formatted}</td>
                            <td className="py-3 px-4 text-slate-300">{record.day.substring(0, 3)}</td>
                            <td className="py-3 px-4 text-white font-medium">Period {record.period}</td>
                            <td className="py-3 px-4">
                              <span className={`inline-flex items-center gap-1 px-2 py-1 rounded-full text-xs font-medium ${
                                record.status === "Present" 
                                  ? "bg-green-500/20 text-green-400 border border-green-400/30" 
                                  : "bg-red-500/20 text-red-400 border border-red-400/30"
                              }`}>
                                {record.status === "Present" ? (
                                  <CheckCircle className="h-3 w-3" />
                                ) : (
                                  <XCircle className="h-3 w-3" />
                                )}
                                {record.status}
                              </span>
                            </td>
                            <td className="py-3 px-4 text-slate-400 text-sm">
                              {new Date(record.marked_at).toLocaleTimeString("en-US", { 
                                hour: "2-digit", 
                                minute: "2-digit" 
                              })}
                            </td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          ) : null}
        </div>
      </main>

      {/* ====== Footer ====== */}
      <footer className="backdrop-blur-xl bg-slate-900/60 border-t border-slate-700/50 py-4 text-center text-slate-400 text-sm relative">
        <p>© {new Date().getFullYear()} Face Attendance System · Student Portal</p>
      </footer>
    </div>
  );
};

export default StudentDashboard;
