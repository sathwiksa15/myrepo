import { useEffect, useState } from "react";
import { Login } from "./components/Login";
import { Signup } from "./components/Signup";
import { Dashboard } from "./components/Dashboard";
import { Profile } from "./components/Profile";

function App() {
  const [currentPage, setCurrentPage] = useState('login');
  const [user, setUser] = useState(null);

  useEffect(() => {
    const savedUser = localStorage.getItem('user');
    if (savedUser) {
      const userData = JSON.parse(savedUser);
      if (userData.token) {
        setUser(userData);
        setCurrentPage('dashboard');
      }
    }
  }, []);

  const handleLogin = (userData) => {
    setUser(userData);
    setCurrentPage('dashboard');
  };

  const handleLogout = () => {
    localStorage.removeItem('user');
    setUser(null);
    setCurrentPage('login');
  };

  return (
    <>
      {currentPage === 'login' && <Login onLogin={handleLogin} onNavigate={setCurrentPage} />}
      {currentPage === 'signup' && <Signup onNavigate={setCurrentPage} />}
      {currentPage === 'dashboard' && <Dashboard user={user} onNavigate={setCurrentPage} onLogout={handleLogout} />}
      {currentPage === 'profile' && <Profile user={user} onLogout={handleLogout} onNavigate={setCurrentPage} />}
    </>
  );
}

export default App;