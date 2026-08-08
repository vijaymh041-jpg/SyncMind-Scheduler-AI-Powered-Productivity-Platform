import { useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { fetchAPI } from '../utils/api';
import { useTheme } from '../utils/useTheme';

export default function Register() {
    const [name, setName] = useState('');
    const [email, setEmail] = useState('');
    const [password, setPassword] = useState('');
    const [otp, setOtp] = useState('');
    const [otpSent, setOtpSent] = useState(false); // Change to false if using live Brevo keys
    const [error, setError] = useState('');
    const navigate = useNavigate();
    const { theme, toggleTheme } = useTheme();

    const handleSendOtp = async (e) => {
        e.preventDefault();
        setError('');
        try {
            await fetchAPI('/api/auth/send_otp', {
                method: 'POST',
                body: JSON.stringify({ email })
            });
            setOtpSent(true);
        } catch (err) {
            setError(err.message);
        }
    };

    const handleRegister = async (e) => {
        e.preventDefault();
        setError('');
        try {
            await fetchAPI('/api/auth/verify_register', {
                method: 'POST',
                body: JSON.stringify({ name, email, password, otp })
            });
            navigate('/login');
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
                
                {!otpSent ? (
                    <form onSubmit={handleSendOtp} className="form-group">
                        <input type="email" value={email} onChange={e => setEmail(e.target.value)} placeholder="Email Address" required />
                        <button type="submit" className="btn-primary">Send OTP</button>
                    </form>
                ) : (
                    <form onSubmit={handleRegister} className="form-group">
                        <input type="text" value={name} onChange={e => setName(e.target.value)} placeholder="Full Name" required />
                        <input type="password" value={password} onChange={e => setPassword(e.target.value)} placeholder="Create Password" required />
                        <input type="text" value={otp} onChange={e => setOtp(e.target.value)} placeholder="Enter 6-digit OTP" required />
                        <button type="submit" className="btn-primary">Complete Registration</button>
                    </form>
                )}
                
                <p>
                    Already have an account? <Link to="/login">Login here</Link>
                </p>
                
                <div className="crafted-by">
                    CRAFTED BY VIJAY M H
                </div>
            </div>
        </div>
    );
}