import { useState, useRef, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { fetchAPI } from '../utils/api';
import { useTheme } from '../utils/useTheme';

export default function AiChat() {
    const [query, setQuery] = useState('');
    const [messages, setMessages] = useState([
        { role: 'ai', text: "Hello! I am your SyncMind AI Assistant. I can help you schedule your day, summarize your tasks, or create long-term plans. How can I help you today?" }
    ]);
    const [loading, setLoading] = useState(false);
    
    // --- Live Clock State ---
    const [currentTime, setCurrentTime] = useState(new Date());

    const navigate = useNavigate();
    const { theme, toggleTheme } = useTheme();
    const chatEndRef = useRef(null);

    // --- Live Clock Effect ---
    useEffect(() => {
        const timer = setInterval(() => setCurrentTime(new Date()), 1000);
        return () => clearInterval(timer);
    }, []);

    const formattedTime = currentTime.toLocaleString('en-US', {
        weekday: 'long', year: 'numeric', month: 'long', day: 'numeric',
        hour: '2-digit', minute: '2-digit', second: '2-digit'
    });

    const scrollToBottom = () => {
        chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
    };
    useEffect(() => { scrollToBottom(); }, [messages, loading]);

    const suggestions = [
        "What are my high priority tasks today?",
        "Suggest a daily routine for better productivity.",
        "Summarize my long-term plans.",
        "How should I organize my schedule tomorrow?"
    ];

    const handleAskAi = async (textToSubmit) => {
        const text = typeof textToSubmit === 'string' ? textToSubmit : query;
        if (!text.trim()) return;

        const userMsg = { role: 'user', text };
        setMessages(prev => [...prev, userMsg]);
        setQuery('');
        setLoading(true);

        try {
            const data = await fetchAPI('/api/ai/chat', {
                method: 'POST',
                body: JSON.stringify({ query: text })
            });
            
            setMessages(prev => [...prev, { role: 'ai', text: data.reply }]);
        } catch (err) {
            setMessages(prev => [...prev, { role: 'ai', text: `Error: ${err.message}. Please ensure your AI microservice is running.` }]);
        } finally {
            setLoading(false);
        }
    };

    const handleClearChat = () => {
        setMessages([{ role: 'ai', text: "Chat history cleared. How can I help you now?" }]);
    };

    return (
        <div className="dashboard-layout">
            <aside className="sidebar">
                <div className="sidebar-brand">⚡ SyncMind</div>
                <nav>
                    <button className="nav-btn" onClick={() => navigate('/dashboard')}>Dashboard</button>
                    <button className="nav-btn" onClick={() => navigate('/dashboard')}>Tasks</button>
                    <button className="nav-btn" onClick={() => navigate('/dashboard')}>Routines</button>
                    <button className="nav-btn" onClick={() => navigate('/dashboard')}>Plans</button>
                    <button className="nav-btn" onClick={() => navigate('/dashboard')}>Calendar</button>
                    <button className="nav-btn active" style={{ color: '#ef4444', marginTop: '10px' }}>✨ Ask AI</button>
                    <button className="nav-btn" onClick={toggleTheme} style={{ marginTop: 'auto', borderTop: '1px solid #333' }}>
                        {theme === 'light' ? '🌙 Dark Mode' : '☀️ Light Mode'}
                    </button>
                </nav>
                <button className="logout-btn" onClick={() => { localStorage.removeItem('token'); navigate('/login'); }}>Logout</button>
            </aside>

            <main className="main-content" style={{ display: 'flex', flexDirection: 'column', height: '100vh', padding: '30px' }}>
                {/* --- LIVE CLOCK INJECTED HERE --- */}
                <div style={{ textAlign: 'right', color: 'var(--text-muted)', fontSize: '0.9rem', marginBottom: '20px', fontWeight: '600' }}>
                    {formattedTime}
                </div>

                <div className="header-row" style={{ marginBottom: '15px' }}>
                    <h2>AI Productivity Assistant</h2>
                    <button onClick={handleClearChat} className="btn-danger">Clear Chat</button>
                </div>

                <div style={{ display: 'flex', gap: '10px', marginBottom: '20px', flexWrap: 'wrap' }}>
                    {suggestions.map((suggestion, index) => (
                        <button 
                            key={index}
                            onClick={() => handleAskAi(suggestion)}
                            style={{
                                backgroundColor: 'var(--card-bg)',
                                color: 'var(--text-main)',
                                border: '1px solid var(--border-color)',
                                borderRadius: '20px',
                                padding: '8px 15px',
                                fontSize: '0.85rem',
                                cursor: 'pointer',
                                transition: 'all 0.2s',
                                fontWeight: '500'
                            }}
                            onMouseOver={e => e.target.style.borderColor = 'var(--primary)'}
                            onMouseOut={e => e.target.style.borderColor = 'var(--border-color)'}
                        >
                            {suggestion}
                        </button>
                    ))}
                </div>

                <div style={{ 
                    flex: 1, 
                    overflowY: 'auto', 
                    backgroundColor: 'var(--card-bg)', 
                    border: '1px solid var(--border-color)', 
                    borderRadius: '12px', 
                    padding: '25px', 
                    display: 'flex', 
                    flexDirection: 'column', 
                    gap: '15px' 
                }}>
                    {messages.map((msg, index) => (
                        <div key={index} style={{ 
                            alignSelf: msg.role === 'user' ? 'flex-end' : 'flex-start', 
                            maxWidth: '75%' 
                        }}>
                            <div style={{ 
                                fontSize: '0.8rem', 
                                color: 'var(--text-muted)', 
                                marginBottom: '5px', 
                                textAlign: msg.role === 'user' ? 'right' : 'left',
                                fontWeight: 'bold'
                            }}>
                                {msg.role === 'user' ? 'You' : 'SyncMind AI'}
                            </div>
                            <div style={{ 
                                padding: '12px 18px', 
                                borderRadius: '12px', 
                                backgroundColor: msg.role === 'user' ? 'var(--primary)' : 'var(--bg-main)', 
                                color: msg.role === 'user' ? '#ffffff' : 'var(--text-main)',
                                border: msg.role === 'user' ? 'none' : '1px solid var(--border-color)',
                                whiteSpace: 'pre-wrap',
                                lineHeight: '1.5'
                            }}>
                                {msg.text}
                            </div>
                        </div>
                    ))}
                    
                    {loading && (
                        <div style={{ alignSelf: 'flex-start', maxWidth: '75%' }}>
                            <div style={{ 
                                padding: '12px 18px', 
                                borderRadius: '12px', 
                                backgroundColor: 'var(--bg-main)', 
                                color: 'var(--text-muted)',
                                border: '1px solid var(--border-color)',
                                fontStyle: 'italic'
                            }}>
                                Analyzing your schedule...
                            </div>
                        </div>
                    )}
                    <div ref={chatEndRef} />
                </div>

                <form 
                    onSubmit={(e) => { e.preventDefault(); handleAskAi(); }} 
                    style={{ display: 'flex', gap: '15px', marginTop: '20px' }}
                >
                    <input 
                        style={{ flex: 1, padding: '16px', fontSize: '1rem' }}
                        type="text" 
                        value={query} 
                        onChange={e => setQuery(e.target.value)} 
                        placeholder="Ask anything about your tasks, routines, or plans..." 
                        disabled={loading}
                    />
                    <button type="submit" className="btn-primary" style={{ width: 'auto', padding: '0 30px' }} disabled={loading}>
                        {loading ? 'Sending...' : 'Send'}
                    </button>
                </form>
            </main>
        </div>
    );
}