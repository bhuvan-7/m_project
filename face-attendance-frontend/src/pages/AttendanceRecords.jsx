import React, { useState, useEffect } from "react";
import axios from "axios";
import { Search, Filter, Download, Calendar, Clock, User, Loader2 } from "lucide-react";

const AttendanceRecords = () => {
  const [attendanceRecords, setAttendanceRecords] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  
  // Filter states
  const [nameFilter, setNameFilter] = useState("");
  const [dateFilter, setDateFilter] = useState("");
  const [periodFilter, setPeriodFilter] = useState("");
  
  // Available options for filters
  const [availablePeriods, setAvailablePeriods] = useState([]);
  const [recentDates, setRecentDates] = useState([]);

  // Fetch attendance records
  const fetchAttendanceRecords = async () => {
    try {
      setLoading(true);
      setError("");
      const token = localStorage.getItem("access_token");
      if (!token) {
        setError("No authentication token found");
        return;
      }

      // Build query parameters
      const params = new URLSearchParams();
      if (nameFilter) params.append("name", nameFilter);
      if (dateFilter) params.append("date", dateFilter);
      if (periodFilter) params.append("period", periodFilter);

      const response = await axios.get(
        `http://127.0.0.1:8000/api/faculty-attendance-records/?${params.toString()}`,
        {
          headers: {
            Authorization: `Bearer ${token}`,
          },
        }
      );

      setAttendanceRecords(response.data.attendance_records || []);
      setAvailablePeriods(response.data.available_periods || []);
      setRecentDates(response.data.recent_dates || []);
    } catch (error) {
      console.error("Failed to fetch attendance records:", error);
      if (error.response?.status === 401) {
        setError("Authentication failed. Please login again.");
      } else {
        setError(error.response?.data?.error || "Failed to fetch attendance records");
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAttendanceRecords();
  }, []); // Initial load

  // Apply filters when they change
  useEffect(() => {
    const timeoutId = setTimeout(() => {
      fetchAttendanceRecords();
    }, 500); // Debounce for 500ms

    return () => clearTimeout(timeoutId);
  }, [nameFilter, dateFilter, periodFilter]);

  // Clear all filters
  const clearFilters = () => {
    setNameFilter("");
    setDateFilter("");
    setPeriodFilter("");
  };

  // Export to CSV
  const exportToCSV = () => {
    const headers = ["Student Name", "USN", "Email", "Date", "Period", "Status", "Marked At"];
    const rows = attendanceRecords.map((record) => [
      record.student_name,
      record.usn,
      record.email,
      record.date,
      record.period,
      record.status,
      new Date(record.marked_at).toLocaleString(),
    ]);

    const csvContent = [
      headers.join(","),
      ...rows.map((row) => row.map((cell) => `"${cell}"`).join(",")),
    ].join("\n");

    const blob = new Blob([csvContent], { type: "text/csv" });
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `attendance_records_${new Date().toISOString().split("T")[0]}.csv`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    window.URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="bg-slate-900/40 backdrop-blur-xl rounded-2xl border border-slate-700/50 shadow-2xl p-6">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-3xl font-bold bg-gradient-to-r from-cyan-400 to-blue-400 bg-clip-text text-transparent">
              Attendance Records
            </h2>
            <p className="text-slate-400 mt-2">
              View and filter all student attendance records
            </p>
          </div>
          <button
            onClick={exportToCSV}
            disabled={loading || attendanceRecords.length === 0}
            className="flex items-center gap-2 px-4 py-2 bg-green-600 hover:bg-green-700 rounded-lg text-white font-medium transition-all disabled:opacity-50 disabled:cursor-not-allowed"
          >
            <Download className="w-4 h-4" />
            Export CSV
          </button>
        </div>
      </div>

      {/* Filters */}
      <div className="bg-slate-900/40 backdrop-blur-xl rounded-xl border border-slate-700/50 p-6">
        <div className="flex items-center gap-3 mb-4">
          <Filter className="w-5 h-5 text-cyan-400" />
          <h3 className="text-lg font-semibold text-white">Filters</h3>
          {(nameFilter || dateFilter || periodFilter) && (
            <button
              onClick={clearFilters}
              className="ml-auto text-sm text-cyan-400 hover:text-cyan-300 underline"
            >
              Clear All
            </button>
          )}
        </div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {/* Name Filter */}
          <div className="space-y-2">
            <label className="text-sm font-medium text-slate-400 flex items-center gap-2">
              <User className="w-4 h-4" />
              Student Name / USN
            </label>
            <div className="relative">
              <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 w-4 h-4 text-slate-400" />
              <input
                type="text"
                placeholder="Search by name, USN, or email..."
                value={nameFilter}
                onChange={(e) => setNameFilter(e.target.value)}
                className="w-full pl-10 pr-4 py-2 bg-slate-800/50 border border-slate-600/50 rounded-lg text-white placeholder-slate-500 focus:ring-2 focus:ring-cyan-500 focus:border-transparent outline-none"
              />
            </div>
          </div>

          {/* Date Filter */}
          <div className="space-y-2">
            <label className="text-sm font-medium text-slate-400 flex items-center gap-2">
              <Calendar className="w-4 h-4" />
              Date
            </label>
            <input
              type="date"
              value={dateFilter}
              onChange={(e) => setDateFilter(e.target.value)}
              className="w-full px-4 py-2 bg-slate-800/50 border border-slate-600/50 rounded-lg text-white focus:ring-2 focus:ring-cyan-500 focus:border-transparent outline-none"
            />
          </div>

          {/* Period Filter */}
          <div className="space-y-2">
            <label className="text-sm font-medium text-slate-400 flex items-center gap-2">
              <Clock className="w-4 h-4" />
              Period
            </label>
            <select
              value={periodFilter}
              onChange={(e) => setPeriodFilter(e.target.value)}
              className="w-full px-4 py-2 bg-slate-800/50 border border-slate-600/50 rounded-lg text-white focus:ring-2 focus:ring-cyan-500 focus:border-transparent outline-none"
            >
              <option value="">All Periods</option>
              {availablePeriods.map((period) => (
                <option key={period} value={period}>
                  {period}
                </option>
              ))}
            </select>
          </div>
        </div>
      </div>

      {/* Error Message */}
      {error && (
        <div className="bg-red-900/40 border border-red-700/50 rounded-xl p-4 text-red-300">
          {error}
        </div>
      )}

      {/* Attendance Table */}
      <div className="bg-slate-900/40 backdrop-blur-xl rounded-xl border border-slate-700/50 overflow-hidden">
        {loading ? (
          <div className="flex items-center justify-center py-12">
            <Loader2 className="w-8 h-8 text-cyan-400 animate-spin" />
          </div>
        ) : attendanceRecords.length === 0 ? (
          <div className="text-center py-12">
            <p className="text-slate-400 text-lg">No attendance records found</p>
            <p className="text-slate-500 text-sm mt-2">
              {nameFilter || dateFilter || periodFilter
                ? "Try adjusting your filters"
                : "No records available"}
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead className="bg-slate-800/50 border-b border-slate-700/50">
                <tr>
                  <th className="px-6 py-4 text-left text-xs font-semibold text-slate-300 uppercase tracking-wider">
                    Student
                  </th>
                  <th className="px-6 py-4 text-left text-xs font-semibold text-slate-300 uppercase tracking-wider">
                    USN
                  </th>
                  <th className="px-6 py-4 text-left text-xs font-semibold text-slate-300 uppercase tracking-wider">
                    Date
                  </th>
                  <th className="px-6 py-4 text-left text-xs font-semibold text-slate-300 uppercase tracking-wider">
                    Period
                  </th>
                  <th className="px-6 py-4 text-left text-xs font-semibold text-slate-300 uppercase tracking-wider">
                    Status
                  </th>
                  <th className="px-6 py-4 text-left text-xs font-semibold text-slate-300 uppercase tracking-wider">
                    Marked At
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-700/50">
                {attendanceRecords.map((record) => (
                  <tr
                    key={record.id}
                    className="hover:bg-slate-800/30 transition-colors"
                  >
                    <td className="px-6 py-4 whitespace-nowrap">
                      <div className="text-sm font-medium text-white">
                        {record.student_name}
                      </div>
                      {record.email && (
                        <div className="text-xs text-slate-400">{record.email}</div>
                      )}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap">
                      <div className="text-sm text-slate-300 font-mono">
                        {record.usn}
                      </div>
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap">
                      <div className="text-sm text-slate-300">
                        {new Date(record.date).toLocaleDateString("en-US", {
                          year: "numeric",
                          month: "short",
                          day: "numeric",
                        })}
                      </div>
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap">
                      <div className="text-sm text-slate-300 font-medium">
                        {record.period}
                      </div>
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap">
                      <span
                        className={`inline-flex items-center px-3 py-1 rounded-full text-xs font-semibold ${
                          record.status === "Present"
                            ? "bg-green-500/20 text-green-400 border border-green-500/30"
                            : "bg-red-500/20 text-red-400 border border-red-500/30"
                        }`}
                      >
                        {record.status}
                      </span>
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap">
                      <div className="text-sm text-slate-400">
                        {record.marked_at
                          ? new Date(record.marked_at).toLocaleString("en-US", {
                              month: "short",
                              day: "numeric",
                              hour: "2-digit",
                              minute: "2-digit",
                            })
                          : "-"}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {/* Summary Footer */}
        {!loading && attendanceRecords.length > 0 && (
          <div className="bg-slate-800/50 border-t border-slate-700/50 px-6 py-4">
            <div className="flex items-center justify-between text-sm">
              <span className="text-slate-400">
                Showing <span className="text-white font-semibold">{attendanceRecords.length}</span>{" "}
                record{attendanceRecords.length !== 1 ? "s" : ""}
              </span>
              <div className="flex items-center gap-4">
                <span className="text-slate-400">
                  Present:{" "}
                  <span className="text-green-400 font-semibold">
                    {attendanceRecords.filter((r) => r.status === "Present").length}
                  </span>
                </span>
                <span className="text-slate-400">
                  Absent:{" "}
                  <span className="text-red-400 font-semibold">
                    {attendanceRecords.filter((r) => r.status === "Absent").length}
                  </span>
                </span>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export default AttendanceRecords;



