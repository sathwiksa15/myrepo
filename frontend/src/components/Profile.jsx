import { AlertCircle, LogOut, User } from "lucide-react";
import { useState } from "react";

export const Profile = ({ user, onLogout, onNavigate }) => {
  const [isEditing, setIsEditing] = useState(false);
  const [name, setName] = useState(user?.name || '');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const handleUpdate = async () => {
    if (!name.trim()) {
      setError('Name cannot be empty');
      return;
    }

    setLoading(true);
    setError('');
    try {
      await apiCall('/user/profile', {
        method: 'PUT',
        body: JSON.stringify({ name }),
      });
      
      const updatedUser = { ...user, name };
      localStorage.setItem('user', JSON.stringify(updatedUser));
      setSuccess('Profile updated successfully!');
      setIsEditing(false);
      setTimeout(() => setSuccess(''), 3000);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen w-screen bg-gradient-to-br from-gray-900 via-purple-900 to-gray-900 p-4">
      <div className="max-w-2xl mx-auto">
        <div className="bg-gray-800 rounded-2xl shadow-2xl p-8 border border-gray-700">
          <div className="flex items-center justify-between mb-6">
            <button
              onClick={() => onNavigate('dashboard')}
              className="text-purple-400 hover:text-purple-300"
            >
              ← Back to Dashboard
            </button>
            <button
              onClick={onLogout}
              className="flex items-center gap-2 text-red-400 hover:text-red-300"
            >
              <LogOut size={18} />
              Logout
            </button>
          </div>

          <div className="flex items-center justify-center mb-8">
            <div className="bg-purple-600 rounded-full p-6">
              <User className="text-white" size={48} />
            </div>
          </div>

          <h2 className="text-3xl font-bold text-white text-center mb-8">Profile</h2>

          {error && (
            <div className="bg-red-900/20 border border-red-500 rounded-lg p-3 mb-4 flex items-start gap-2">
              <AlertCircle className="text-red-500 flex-shrink-0" size={18} />
              <p className="text-red-300 text-sm">{error}</p>
            </div>
          )}

          {success && (
            <div className="bg-green-900/20 border border-green-500 rounded-lg p-3 mb-4">
              <p className="text-green-300 text-sm">{success}</p>
            </div>
          )}

          <div className="space-y-6">
            <div>
              <label className="block text-gray-300 text-sm font-medium mb-2">Name</label>
              {isEditing ? (
                <input
                  type="text"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  className="w-full bg-gray-700 text-white rounded-lg px-4 py-3 focus:outline-none focus:ring-2 focus:ring-purple-500"
                  disabled={loading}
                />
              ) : (
                <p className="text-white text-lg bg-gray-700 rounded-lg px-4 py-3">{user?.name}</p>
              )}
            </div>

            <div>
              <label className="block text-gray-300 text-sm font-medium mb-2">Email</label>
              <p className="text-white text-lg bg-gray-700 rounded-lg px-4 py-3">{user?.email}</p>
            </div>

            {isEditing ? (
              <div className="flex gap-3">
                <button
                  onClick={handleUpdate}
                  disabled={loading}
                  className="flex-1 bg-purple-600 hover:bg-purple-700 disabled:bg-gray-600 text-white py-3 rounded-lg font-semibold transition"
                >
                  {loading ? 'Saving...' : 'Save Changes'}
                </button>
                <button
                  onClick={() => {
                    setIsEditing(false);
                    setName(user?.name || '');
                    setError('');
                  }}
                  disabled={loading}
                  className="flex-1 bg-gray-700 hover:bg-gray-600 text-white py-3 rounded-lg font-semibold transition"
                >
                  Cancel
                </button>
              </div>
            ) : (
              <button
                onClick={() => setIsEditing(true)}
                className="w-full bg-purple-600 hover:bg-purple-700 text-white py-3 rounded-lg font-semibold transition"
              >
                Edit Profile
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};