import React, { useCallback } from 'react'
import { BrowserRouter as Router, Routes, Route } from 'react-router-dom'
import { loadFull } from 'tsparticles'
import Particles from 'react-tsparticles'

import StudentDashboard from './pages/StudentDashboard'
import FacultyDashboard from './pages/FacultyDashboard'
import Login from './pages/Login'
import ForgotPassword from './pages/ForgotPassword'

const App = () => {
  const particlesInit = useCallback(async (engine) => {
    await loadFull(engine)
  }, [])

  return (
    <div className="relative min-h-screen w-screen bg-[#0b0e17] overflow-y-auto text-white">
      {/* Background Particles */}
      <Particles
        id="tsparticles"
        init={particlesInit}
        className="absolute inset-0 z-0"
        options={{
          background: {
            color: { value: "#0b0e17" },
          },
          particles: {
            number: { value: 50, density: { enable: true, area: 800 } },
            color: { value: "#4f46e5" },
            shape: { type: "circle" },
            opacity: { value: 0.5 },
            size: { value: 3 },
            move: { enable: true, speed: 1 },
            links: {
              enable: true,
              color: "#4f46e5",
              distance: 150,
              opacity: 0.4,
              width: 1,
            },
          },
        }}
      />

      {/* Routes (content always above particles) */}
      <div className="relative z-10">
        <Router>
          <Routes>
            <Route path="/" element={<Login />} />
            <Route path="/forgot-password" element={<ForgotPassword />} />
            <Route path="/student/*" element={<StudentDashboard />} />
            <Route path="/faculty/*" element={<FacultyDashboard />} />
          </Routes>
        </Router>
      </div>
    </div>
  )
}

export default App
