import { useState } from "react";
import { AlertCircle, Brain } from 'lucide-react';
// Assuming apiCall is a utility function you have that handles fetch and error parsing
// A basic example might be:
// const apiCall = async (endpoint, options) => {
//   const response = await fetch(`http://127.0.0.1:5000/api${endpoint}`, {
//     headers: { 'Content-Type': 'application/json' },
//     ...options,
//   });
//   const data = await response.json();
//   if (!response.ok) {
//     throw new Error(data.error || 'Something went wrong');
//   }
//   return data;
// };

export const Login = ({ onLogin, onNavigate }) => {
  // --- 1. Renamed state to 'email' ---
  const [email, setEmail] = useState(''); 
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    
    // --- 2. Updated validation ---
    if (!email || !password) { 
      setError('Please fill in both email and password');
      return;
    }

    setLoading(true);
    try {
      // --- 3. Updated API call body to send 'email' ---
      const data = await fetch('http://127.0.0.1:5000/api/auth/login', { 
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password }), 
      });

      const result = await data.json();

      if (!data.ok) {
        // This will catch 400, 401, 500 errors from Flask
        // and use the "error" message from the JSON response
        throw new Error(result.error || 'Login failed');
      }
      
      // --- 4. Handle successful login based on backend response ---
      if (result.access_token) {
        // Store the token and user info
        localStorage.setItem('token', result.access_token);
        const user = { email: result.email, fullName: result.fullName };
        localStorage.setItem('user', JSON.stringify(user));
        
        // Call the onLogin prop to update parent state
        onLogin(user); 
      } else {
        throw new Error(result.error || 'Login failed: No token received');
      }

    } catch (err) {
      // This 'catch' block is what displays the API error
      // It catches the 'throw new Error' from above
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen w-screen bg-gradient-to-br from-gray-900 via-purple-900 to-gray-900 flex items-center justify-center p-4">
      <div className="bg-gray-800 rounded-2xl shadow-2xl p-8 w-full max-w-md border border-gray-700">
        <div className="flex items-center justify-center mb-6">
          <Brain className="text-purple-500" size={48} />
        </div>
        <h2 className="text-3xl font-bold text-white text-center mb-2">NeuroWave</h2>
        <p className="text-gray-400 text-center mb-6">EEG Brain Wave Detection</p>

        {/* This section correctly displays the API error stored in the 'error' state */}
        {error && (
          <div className="bg-red-900/20 border border-red-500 rounded-lg p-3 mb-4 flex items-start gap-2">
            <AlertCircle className="text-red-500 flex-shrink-0" size={18} />
            <p className="text-red-300 text-sm">{error}</p>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            {/* --- 5. Updated label and input props for 'email' --- */}
            <label className="block text-gray-300 text-sm font-medium mb-2">Email</label>
            <input
              type="email" 
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full bg-gray-700 text-white rounded-lg px-4 py-3 focus:outline-none focus:ring-2 focus:ring-purple-500"
              placeholder="your.email@example.com"
              disabled={loading}
            />
          </div>

          <div>
            <label className="block text-gray-300 text-sm font-medium mb-2">Password</label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full bg-gray-700 text-white rounded-lg px-4 py-3 focus:outline-none focus:ring-2 focus:ring-purple-500"
              placeholder="••••••••"
              disabled={loading}
            />
          </div>

          <button
            type="submit"
            disabled={loading}
            className="w-full bg-purple-600 hover:bg-purple-700 disabled:bg-gray-600 text-white py-3 rounded-lg font-semibold transition"
          >
            {loading ? 'Logging in...' : 'Login'}
          </button>
        </form>

        <p className="text-gray-400 text-center mt-6">
          Don't have an account?{' '}
          <button onClick={() => onNavigate('signup')} className="text-purple-400 hover:text-purple-300">
            Sign up
          </button>
        </p>
      </div>
    </div>
  );
};
