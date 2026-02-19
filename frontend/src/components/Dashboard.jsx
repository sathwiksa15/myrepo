import React, { useEffect, useState } from "react";
import { Brain, LogOut, User, Waves, Zap, Activity } from "lucide-react";
import {
  LineChart,
  Line,
  CartesianGrid,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
} from "recharts";

/**
 * MOCK: apiCall function.
 * Replace this with your actual apiCall utility.
 */
export const apiCall = async (url, options) => {
  const baseUrl = "http://127.0.0.1:5000/api"; // Make sure this matches your Flask server
  const response = await fetch(baseUrl + url, options);
  if (!response.ok) {
    const errorData = await response.json();
    throw new Error(errorData.message || "API call failed");
  }
  return response.json();
};

/**
 * MOCK: ErrorToast component.
 * Replace this with your actual ErrorToast component.
 */
export const ErrorToast = ({ message, onClose }) => {
  if (!message) return null;
  return (
    <div style={{
      position: 'fixed', top: '20px', right: '20px',
      backgroundColor: 'red', color: 'white',
      padding: '16px', borderRadius: '8px', zIndex: 1000
    }}>
      <p>{message}</p>
      <button onClick={onClose} style={{
        position: 'absolute', top: '5px', right: '10px',
        background: 'none', border: 'none', color: 'white',
        fontSize: '20px', cursor: 'pointer'
      }}>
        &times;
      </button>
    </div>
  );
};

export const Dashboard = ({ user, onNavigate, onLogout }) => {
  const [isDetecting, setIsDetecting] = useState(false);
  const [eegData, setEegData] = useState(null);
  const [error, setError] = useState("");
  const [connectionStatus, setConnectionStatus] = useState("disconnected");

  // --- START DETECTION ---
  const startDetection = async () => {
    setError("");
    setIsDetecting(true);
    setConnectionStatus("connecting");

    try {
      await apiCall("/eeg/start", { method: "POST" });
      await new Promise((resolve) => setTimeout(resolve, 1000));
      setConnectionStatus("connected");
    } catch (err) {
      console.error("Start detection error:", err);
      setError(err.message);
      setConnectionStatus("disconnected");
      setIsDetecting(false);
    }
  };

  // --- STOP DETECTION ---
  const stopDetection = async () => {
    try {
      await apiCall("/eeg/stop", { method: "POST" });
      setIsDetecting(false);
      setConnectionStatus("disconnected");
      setEegData(null); // Clear data on stop
    } catch (err) {
      console.error("Stop detection error:", err);
      setError(err.message);
    }
  };

  // --- POLL /eeg/data EVERY 2 SECONDS ---
  useEffect(() => {
    if (!isDetecting) return;

    const interval = setInterval(async () => {
      try {
        const data = await apiCall("/eeg/data");
        console.log("EEG data fetched:", data); // Check console to see full data
        setEegData(data);
      } catch (err) {
        console.error("EEG fetch error:", err);
        setError(err.message);
        setIsDetecting(false);
        setConnectionStatus("disconnected");
      }
    }, 2000);

    return () => clearInterval(interval);
  }, [isDetecting]);

  // --- GET BRAIN STATE COLOR ---
  const getBrainStateColor = (state) => {
    const colors = {
      Relaxed: "text-green-400",
      Neutral: "text-gray-400",
      Concentrated: "text-red-400",
      Focused: "text-blue-400",
      Alert: "text-yellow-400",
    };
    return colors[state] || "text-gray-400";
  };

  // --- GRAPH DATA CONVERSION ---
  // This code will now work because the (updated) backend sends
  // eegData.waveform and eegData.spectrum
  const waveformData =
    eegData?.waveform?.map((val, i) => ({ sample: i, amplitude: val })) || [];

  const spectrumData =
    eegData?.spectrum?.frequencies?.map((f, i) => ({
      freq: f,
      power: eegData.spectrum.powers[i], // Use direct index, safe if data is valid
    })) || [];

  return (
    <div className="min-h-screen w-screen bg-gradient-to-br from-gray-900 via-purple-900 to-gray-900 p-4">
      {error && <ErrorToast message={error} onClose={() => setError("")} />}

      <div className="max-w-6xl mx-auto">
        {/* Header */}
        <div className="flex items-center justify-between mb-8">
          <div className="flex items-center gap-3">
            <Brain className="text-purple-500" size={36} />
            <h1 className="text-3xl font-bold text-white">NeuroWave Dashboard</h1>
          </div>
          <div className="flex items-center gap-4">
            <button
              onClick={() => onNavigate("profile")}
              className="flex items-center gap-2 bg-gray-800 hover:bg-gray-700 text-white px-4 py-2 rounded-lg transition"
            >
              <User size={18} />
              {user?.name || "User"}
            </button>
            <button
              onClick={onLogout}
              className="flex items-center gap-2 bg-red-900/50 hover:bg-red-900/70 text-red-300 px-4 py-2 rounded-lg transition"
            >
              <LogOut size={18} />
              Logout
            </button>
          </div>
        </div>

        {/* Top Stats */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 mb-8">
          <div className="bg-gray-800 rounded-xl p-6 border border-gray-700">
            <div className="flex items-center justify-between mb-2">
              <h3 className="text-gray-300 font-medium">Connection Status</h3>
              <Zap
                className={
                  connectionStatus === "connected"
                    ? "text-green-400"
                    : "text-gray-500"
                }
                size={20}
              />
            </div>
            <p className="text-2xl font-bold text-white capitalize">
              {connectionStatus}
            </p>
          </div>

          <div className="bg-gray-800 rounded-xl p-6 border border-gray-700">
            <div className="flex items-center justify-between mb-2">
              <h3 className="text-gray-300 font-medium">Brain State</h3>
              <Activity className="text-purple-400" size={20} />
            </div>
            <p
              className={`text-2xl font-bold ${
                eegData ? getBrainStateColor(eegData.brainState) : "text-gray-500"
              }`}
            >
              {eegData?.brainState || "N/A"}
            </p>
          </div>

          <div className="bg-gray-800 rounded-xl p-6 border border-gray-700">
            <div className="flex items-center justify-between mb-2">
              <h3 className="text-gray-300 font-medium">Dominant Frequency</h3>
              <Waves className="text-blue-400" size={20} />
            </div>
            <p className="text-2xl font-bold text-white">
              {eegData?.dominantFrequency
                ? `${eegData.dominantFrequency}`
                : "N/A"}
            </p>
          </div>
        </div>

        {/* Real-Time EEG Waveform */}
        <div className="bg-gray-800 rounded-xl p-6 border border-gray-700 mb-8">
          <h2 className="text-xl font-bold text-white mb-4">EEG Signal (Real-Time)</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={waveformData}>
                <Line
                  type="monotone"
                  dataKey="amplitude"
                  stroke="#a855f7"
                  strokeWidth={2}
                  dot={false}
                  isAnimationActive={false}
                />
                <CartesianGrid strokeDasharray="3 3" stroke="#444" />
                <XAxis dataKey="sample" stroke="#ccc" hide={true} />
                <YAxis stroke="#ccc" />
                <Tooltip />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* EEG Power Spectrum */}
        <div className="bg-gray-800 rounded-xl p-6 border border-gray-700 mb-8">
          <h2 className="text-xl font-bold text-white mb-4">
            EEG Power Spectrum (0–40 Hz)
          </h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={spectrumData}>
                <Line
                  type="monotone"
                  dataKey="power"
                  stroke="#60a5fa"
                  strokeWidth={2}
                  dot={false}
                  isAnimationActive={false}
                />
                <CartesianGrid strokeDasharray="3 3" stroke="#444" />
                <XAxis
                  dataKey="freq"
                  stroke="#ccc"
                  label={{ value: "Hz", position: "insideBottom", offset: -5, fill: "#ccc" }}
                />
                <YAxis stroke="#ccc" />
                <Tooltip />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Waves Overview */}
        <div className="bg-gray-800 rounded-xl p-8 border border-gray-700 mb-6">
          <h2 className="text-2xl font-bold text-white mb-6">
            EEG Wave Power Ratios
          </h2>

          {eegData && (
            <div className="grid grid-cols-2 md:grid-cols-5 gap-4 mb-6">
              {Object.entries(eegData.waves || {}).map(([wave, value]) => (
                <div key={wave} className="bg-gray-700 rounded-lg p-4">
                  <p className="text-gray-400 text-sm mb-1 capitalize">{wave}</p>
                  <p className="text-white text-xl font-bold">{Math.floor(value)}%</p>
                  <div className="w-full bg-gray-600 rounded-full h-2 mt-2">
                    <div
                      className="bg-purple-500 h-2 rounded-full transition-all"
                      style={{ width: `${value}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          )}

          <div className="flex justify-center">
            {!isDetecting ? (
              <button
                onClick={startDetection}
                className="bg-purple-600 hover:bg-purple-700 text-white px-8 py-4 rounded-lg font-semibold text-lg transition flex items-center gap-3"
              >
                <Activity size={24} />
                Start Detection
              </button>
            ) : (
              <button
                onClick={stopDetection}
                className="bg-red-600 hover:bg-red-700 text-white px-8 py-4 rounded-lg font-semibold text-lg transition"
              >
                Stop Detection
              </button>
            )}
          </div>
        </div>

        {/* Interpretation */}
        {eegData?.interpretation && (
          <div className="bg-gray-800 rounded-xl p-6 border border-gray-700">
            <h3 className="text-xl font-bold text-white mb-3">Interpretation</h3>
            <p className="text-gray-300 leading-relaxed">
              {eegData.interpretation}
            </p>
          </div>
        )}
      </div>
    </div>
  );
};

// Add a simple App component to render the Dashboard for testing
const App = () => {
  const [user] = useState({ name: "S.A" });
  return (
    <Dashboard 
      user={user} 
      onNavigate={(page) => console.log('Navigating to', page)}
      onLogout={() => console.log('Logging out')}
    />
  );
};

export default App;

