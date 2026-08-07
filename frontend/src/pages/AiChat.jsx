import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { fetchAPI } from '../utils/api';

export default function AiChat() {
    const [query, setQuery] = useState('');
    const [messages, setMessages] = useState([]);
    const [loading, setLoading] = useState(false);
    const navigate = useNavigate();

    const handleAskAi = async (e) => {
        e.preventDefault();
        if (!query.trim()) return;

        const userMsg = { role: 'user', text: query };
        setMessages(prev => [...prev, userMsg]);
        setQuery('');
        setLoading(true);

        try {
            const data = await fetchAPI('/api/ai/chat', {
                method: 'POST',
                body: JSON.stringify({ query: userMsg.text })
            });
            
            const aiMsg = { role: 'ai', text: data.reply };
            setMessages(prev => [...prev, aiMsg]);
        } catch (err) {
            setMessages(prev => [...prev, { role: 'ai', text: `Error: ${err.message}` }]);
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="container">
            <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '20px' }}>
                <h2>Routine Hub AI Assistant</h2>
                <button onClick={() => navigate('/dashboard')}>Back to Dashboard</button>
            </div>

            <div style={{ height: '400px', overflowY: 'auto', border: '1px solid #e5e7eb', borderRadius: '8px', padding: '20px', marginBottom: '20px', backgroundColor: '#fafafa' }}>
                {messages.length === 0 && <p style={{ color: '#6b7280', textAlign: 'center', marginTop: '150px' }}>Ask me about your tasks or schedule!</p>}
                
                {messages.map((msg, index) => (
                    <div key={index} style={{ marginBottom: '15px', textAlign: msg.role === 'user' ? 'right' : 'left' }}>
                        <span style={{ 
                            display: 'inline-block', 
                            padding: '10px 15px', 
                            borderRadius: '15px', 
                            backgroundColor: msg.role === 'user' ? '#2563eb' : '#e5e7eb', 
                            color: msg.role === 'user' ? 'white' : 'black',
                            maxWidth: '75%'
                        }}>
                            {msg.text}
                        </span>
                    </div>
                ))}
                {loading && <div style={{ textAlign: 'left', color: '#6b7280' }}>AI is thinking...</div>}
            </div>

            <form onSubmit={handleAskAi} style={{ display: 'flex', gap: '10px' }}>
                <input 
                    style={{ flex: 1 }}
                    type="text" 
                    value={query} 
                    onChange={e => setQuery(e.target.value)} 
                    placeholder="E.g., What are my high priority tasks for today?" 
                />
                <button type="submit" disabled={loading}>Send</button>
            </form>
        </div>
    );
}