import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { fetchAPI } from '../utils/api';

export default function Dashboard() {
    const [activeTab, setActiveTab] = useState('Dashboard');
    const navigate = useNavigate();

    // Data States
    const [tasks, setTasks] = useState([]);
    const [routines, setRoutines] = useState([]);
    const [plans, setPlans] = useState([]);

    // Form Inputs
    const [taskData, setTaskData] = useState({ title: '', priority: 'Medium', date: '', time: '' });
    const [routineData, setRoutineData] = useState({ name: '', frequency: 'Daily', time: '' });
    const [planData, setPlanData] = useState({ title: '', milestone_date: '' });

    const loadAllData = async () => {
        try {
            const [taskRes, routineRes, planRes] = await Promise.all([
                fetchAPI('/api/tasks/').catch(() => ({ tasks: [] })),
                fetchAPI('/api/tasks/routines/').catch(() => ({ routines: [] })),
                fetchAPI('/api/tasks/plans/').catch(() => ({ plans: [] }))
            ]);
            setTasks(taskRes.tasks || []);
            setRoutines(routineRes.routines || []);
            setPlans(planRes.plans || []);
        } catch (err) {
            if (err.message.includes('Token') || err.message.includes('Unauthorized')) {
                localStorage.removeItem('token');
                navigate('/login');
            }
        }
    };

    useEffect(() => {
        loadAllData();
    }, []);

    // Handlers
    const handleAddTask = async (e) => {
        e.preventDefault();
        await fetchAPI('/api/tasks/add', { method: 'POST', body: JSON.stringify(taskData) });
        setTaskData({ title: '', priority: 'Medium', date: '', time: '' });
        loadAllData();
    };

    const handleAddRoutine = async (e) => {
        e.preventDefault();
        await fetchAPI('/api/tasks/routines/add', { method: 'POST', body: JSON.stringify(routineData) });
        setRoutineData({ name: '', frequency: 'Daily', time: '' });
        loadAllData();
    };

    const handleAddPlan = async (e) => {
        e.preventDefault();
        await fetchAPI('/api/tasks/plans/add', { method: 'POST', body: JSON.stringify(planData) });
        setPlanData({ title: '', milestone_date: '' });
        loadAllData();
    };

    const deleteItem = async (type, id) => {
        let endpoint = '';
        if (type === 'task') endpoint = `/api/tasks/delete/${id}`;
        if (type === 'routine') endpoint = `/api/tasks/routines/delete/${id}`;
        if (type === 'plan') endpoint = `/api/tasks/plans/delete/${id}`;
        
        await fetchAPI(endpoint, { method: 'DELETE' });
        loadAllData();
    };

    // Helper for Calendar view generation (Next 7 Days)
    const getNext7Days = () => {
        const days = [];
        for (let i = 0; i < 7; i++) {
            const d = new Date();
            d.setDate(d.getDate() + i);
            days.push(d.toISOString().split('T')[0]);
        }
        return days;
    };

    const renderContent = () => {
        switch(activeTab) {
            case 'Dashboard':
                return (
                    <>
                        <div className="header-row">
                            <h2>Overview Dashboard</h2>
                        </div>
                        <div className="stats-grid">
                            <div className="stat-card">
                                <h4>Total Tasks</h4>
                                <div className="value">{tasks.length}</div>
                            </div>
                            <div className="stat-card">
                                <h4>Active Routines</h4>
                                <div className="value">{routines.length}</div>
                            </div>
                            <div className="stat-card">
                                <h4>Long-Term Plans</h4>
                                <div className="value">{plans.length}</div>
                            </div>
                        </div>

                        <div className="card">
                            <h3 style={{ marginBottom: '15px' }}>Recent Tasks Summary</h3>
                            {tasks.length === 0 ? <p style={{ color: '#64748b' }}>No active tasks found.</p> : (
                                <ul className="item-list">
                                    {tasks.slice(0, 5).map(task => (
                                        <li key={task._id} className="item-row">
                                            <div>
                                                <strong>{task.title}</strong> 
                                                <span className={`badge ${task.priority}`}>{task.priority}</span>
                                            </div>
                                            <span style={{ fontSize: '0.85rem', color: '#64748b' }}>{task.deadline_date}</span>
                                        </li>
                                    ))}
                                </ul>
                            )}
                        </div>
                    </>
                );
            case 'Tasks':
                return (
                    <>
                        <div className="header-row"><h2>Task Management</h2></div>
                        <div className="card">
                            <h3 style={{ marginBottom: '15px' }}>Add New Task</h3>
                            <form onSubmit={handleAddTask} className="form-group">
                                <input type="text" value={taskData.title} onChange={e => setTaskData({...taskData, title: e.target.value})} placeholder="Task Title" required />
                                <select value={taskData.priority} onChange={e => setTaskData({...taskData, priority: e.target.value})}>
                                    <option value="High">High</option>
                                    <option value="Medium">Medium</option>
                                    <option value="Low">Low</option>
                                </select>
                                <input type="date" value={taskData.date} onChange={e => setTaskData({...taskData, date: e.target.value})} required />
                                <input type="time" value={taskData.time} onChange={e => setTaskData({...taskData, time: e.target.value})} required />
                                <button type="submit" className="btn-primary">Add Task</button>
                            </form>
                        </div>
                        <ul className="item-list">
                            {tasks.map(task => (
                                <li key={task._id} className="item-row">
                                    <div>
                                        <strong>{task.title}</strong> <span className={`badge ${task.priority}`}>{task.priority}</span>
                                        <div style={{ fontSize: '0.85rem', color: '#64748b', marginTop: '4px' }}>Due: {task.deadline_date} at {task.deadline_time}</div>
                                    </div>
                                    <button onClick={() => deleteItem('task', task._id)} className="btn-danger">Delete</button>
                                </li>
                            ))}
                        </ul>
                    </>
                );
            case 'Routines':
                return (
                    <>
                        <div className="header-row"><h2>Daily Routines</h2></div>
                        <div className="card">
                            <h3 style={{ marginBottom: '15px' }}>Add New Routine</h3>
                            <form onSubmit={handleAddRoutine} className="form-group">
                                <input type="text" value={routineData.name} onChange={e => setRoutineData({...routineData, name: e.target.value})} placeholder="Routine Name" required />
                                <select value={routineData.frequency} onChange={e => setRoutineData({...routineData, frequency: e.target.value})}>
                                    <option value="Daily">Daily</option>
                                    <option value="Weekly">Weekly</option>
                                </select>
                                <input type="time" value={routineData.time} onChange={e => setRoutineData({...routineData, time: e.target.value})} required />
                                <button type="submit" className="btn-primary">Add Routine</button>
                            </form>
                        </div>
                        <ul className="item-list">
                            {routines.map(routine => (
                                <li key={routine._id} className="item-row">
                                    <div>
                                        <strong>{routine.name}</strong> <span className={`badge ${routine.frequency}`}>{routine.frequency}</span>
                                        <div style={{ fontSize: '0.85rem', color: '#64748b', marginTop: '4px' }}>Scheduled Time: {routine.time}</div>
                                    </div>
                                    <button onClick={() => deleteItem('routine', routine._id)} className="btn-danger">Delete</button>
                                </li>
                            ))}
                        </ul>
                    </>
                );
            case 'Plans':
                return (
                    <>
                        <div className="header-row"><h2>Long-Term Plans</h2></div>
                        <div className="card">
                            <h3 style={{ marginBottom: '15px' }}>Add Milestone Goal</h3>
                            <form onSubmit={handleAddPlan} className="form-group">
                                <input type="text" value={planData.title} onChange={e => setPlanData({...planData, title: e.target.value})} placeholder="Plan or Goal Title" required />
                                <input type="date" value={planData.milestone_date} onChange={e => setPlanData({...planData, milestone_date: e.target.value})} required />
                                <button type="submit" className="btn-primary">Add Plan</button>
                            </form>
                        </div>
                        <ul className="item-list">
                            {plans.map(plan => (
                                <li key={plan._id} className="item-row">
                                    <div>
                                        <strong>{plan.title}</strong>
                                        <div style={{ fontSize: '0.85rem', color: '#64748b', marginTop: '4px' }}>Target Date: {plan.milestone_date}</div>
                                    </div>
                                    <button onClick={() => deleteItem('plan', plan._id)} className="btn-danger">Delete</button>
                                </li>
                            ))}
                        </ul>
                    </>
                );
            case 'Calendar':
                return (
                    <>
                        <div className="header-row"><h2>Schedule Calendar (Next 7 Days)</h2></div>
                        <div className="calendar-grid">
                            {getNext7Days().map(dateStr => {
                                const dayTasks = tasks.filter(t => t.deadline_date === dateStr);
                                const dayPlans = plans.filter(p => p.milestone_date === dateStr);
                                
                                return (
                                    <div key={dateStr} className="calendar-day-box">
                                        <div className="calendar-day-header">{dateStr}</div>
                                        
                                        {/* Routines show up every day */}
                                        {routines.map(r => (
                                            <div key={r._id} className="calendar-item-chip chip-routine" title={`Routine: ${r.name}`}>
                                                🔄 {r.name}
                                            </div>
                                        ))}
                                        
                                        {dayTasks.map(t => (
                                            <div key={t._id} className="calendar-item-chip chip-task" title={`Task: ${t.title}`}>
                                                📌 {t.title}
                                            </div>
                                        ))}

                                        {dayPlans.map(p => (
                                            <div key={p._id} className="calendar-item-chip chip-plan" title={`Plan: ${p.title}`}>
                                                🎯 {p.title}
                                            </div>
                                        ))}
                                    </div>
                                );
                            })}
                        </div>
                    </>
                );
            default: return null;
        }
    };

    return (
        <div className="dashboard-layout">
            <aside className="sidebar">
                <div className="sidebar-brand">⚡ Routine Hub</div>
                <nav>
                    <button className={`nav-btn ${activeTab === 'Dashboard' ? 'active' : ''}`} onClick={() => setActiveTab('Dashboard')}>Dashboard</button>
                    <button className={`nav-btn ${activeTab === 'Tasks' ? 'active' : ''}`} onClick={() => setActiveTab('Tasks')}>Tasks</button>
                    <button className={`nav-btn ${activeTab === 'Routines' ? 'active' : ''}`} onClick={() => setActiveTab('Routines')}>Routines</button>
                    <button className={`nav-btn ${activeTab === 'Plans' ? 'active' : ''}`} onClick={() => setActiveTab('Plans')}>Plans</button>
                    <button className={`nav-btn ${activeTab === 'Calendar' ? 'active' : ''}`} onClick={() => setActiveTab('Calendar')}>Calendar</button>
                    <button className="nav-btn" onClick={() => navigate('/ai-chat')} style={{ color: '#34d399', marginTop: '10px' }}>✨ Ask AI Assistant</button>
                </nav>
                <button className="logout-btn" onClick={() => { localStorage.removeItem('token'); navigate('/login'); }}>Logout</button>
            </aside>
            <main className="main-content">
                {renderContent()}
            </main>
        </div>
    );
}