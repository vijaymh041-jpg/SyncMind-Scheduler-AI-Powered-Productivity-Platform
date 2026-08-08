import { useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { fetchAPI } from '../utils/api';
import { useTheme } from '../utils/useTheme';

export default function Login() {
    const [email, setEmail] = useState('');
    const [password, setPassword] = useState('');
    const [error, setError] = useState('');
    const navigate = useNavigate();
    const { theme, toggleTheme } = useTheme();

    const handleLogin = async (e) => {
        e.preventDefault();
        setError('');
        try {
            const data = await fetchAPI('/api/auth/login', {
                method: 'POST',
                body: JSON.stringify({ email, password })
            });
            localStorage.setItem('token', data.token);
            navigate('/dashboard');
        } catch (err) {
            setError(err.message);
        }
    };

    return (
        <div className="auth-container">
            <button className="theme-toggle-btn" onClick={toggleTheme}>
                {theme === 'light' ? '🌙 Dark Mode' : '☀️ Light Mode'}
            </button>
            
            <div className="auth-card">
                <h2>SyncMind-Scheduler-<br/>AI-Powered-Productivity-Platform</h2>
                {error && <p style={{ color: 'var(--primary)', fontWeight: 'bold' }}>{error}</p>}
                
                <form onSubmit={handleLogin} className="form-group">
                    <input type="email" value={email} onChange={e => setEmail(e.target.value)} placeholder="Email Address" required />
                    <input type="password" value={password} onChange={e => setPassword(e.target.value)} placeholder="Password" required />
                    <button type="submit" className="btn-primary">Secure Login</button>
                </form>
                
                <p>
                    Need an account? <Link to="/register">Register here</Link>
                </p>
            </div>
        </div>
    );
}