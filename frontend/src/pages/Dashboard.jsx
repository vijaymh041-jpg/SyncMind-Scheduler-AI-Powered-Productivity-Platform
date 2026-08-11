import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { fetchAPI } from '../utils/api';
import { useTheme } from '../utils/useTheme';

export default function Dashboard() {
    const [activeTab, setActiveTab] = useState('Dashboard');
    const [calendarView, setCalendarView] = useState('month');
    
    const navigate = useNavigate();
    const { theme, toggleTheme } = useTheme();
    const [currentTime, setCurrentTime] = useState(new Date());

    const [tasks, setTasks] = useState([]);
    const [routines, setRoutines] = useState([]);
    const [plans, setPlans] = useState([]);

    const [taskData, setTaskData] = useState({ title: '', priority: 'Medium', date: '', time: '', note: '' });
    const [routineData, setRoutineData] = useState({ name: '', startTime: '', endTime: '', note: '' });
    const [planData, setPlanData] = useState({ title: '', milestone_date: '', note: '' });
    
    const [editingRoutineId, setEditingRoutineId] = useState(null);

    useEffect(() => {
        const timer = setInterval(() => setCurrentTime(new Date()), 1000);
        return () => clearInterval(timer);
    }, []);

    const formattedTime = currentTime.toLocaleString('en-US', {
        weekday: 'long', year: 'numeric', month: 'long', day: 'numeric',
        hour: '2-digit', minute: '2-digit', second: '2-digit'
    });

    const localTodayStr = new Date(currentTime.getTime() - currentTime.getTimezoneOffset() * 60000).toISOString().split('T')[0];
    const currentHour = currentTime.getHours().toString().padStart(2, '0');
    const currentMin = currentTime.getMinutes().toString().padStart(2, '0');
    const localTimeStr = `${currentHour}:${currentMin}`;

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

    useEffect(() => { loadAllData(); }, []);

    // Time Overlap Validator Helper
    const checkTimeOverlap = (newStart, newEnd, skipRoutineId = null) => {
        if (!newStart || !newEnd) return false;
        
        // Check Routine Overlaps
        for (const r of routines) {
            if (r._id === skipRoutineId || r.completed) continue;
            if (newStart < r.endTime && newEnd > r.startTime) return true;
        }
        
        // Check Task Overlaps (Assuming tasks take up a 30-minute block for scheduling purposes)
        for (const t of tasks) {
            if (t.completed || !t.time) continue;
            const tStart = t.time;
            const tEndObj = new Date(`1970-01-01T${t.time}:00`);
            tEndObj.setMinutes(tEndObj.getMinutes() + 30);
            const tEnd = tEndObj.toTimeString().substring(0, 5);
            
            if (newStart < tEnd && newEnd > tStart) return true;
        }
        return false;
    };

    const handleAddTask = async (e) => {
        e.preventDefault();
        if (taskData.date === localTodayStr && taskData.time < localTimeStr) {
            alert("Invalid Time: You cannot schedule tasks in the past.");
            return;
        }
        
        // Basic 30-minute block assumption for tasks
        const tEndObj = new Date(`1970-01-01T${taskData.time}:00`);
        tEndObj.setMinutes(tEndObj.getMinutes() + 30);
        const assumedEndTime = tEndObj.toTimeString().substring(0, 5);
        
        if (checkTimeOverlap(taskData.time, assumedEndTime)) {
            alert("Time conflict: This task overlaps with an existing schedule.");
            return;
        }

        try {
            await fetchAPI('/api/tasks/add', { method: 'POST', body: JSON.stringify(taskData) });
            setTaskData({ title: '', priority: 'Medium', date: '', time: '', note: '' });
            loadAllData();
        } catch (err) {
            alert(`Failed to add task: ${err.message}`);
        }
    };

    const handleAddRoutine = async (e) => {
        e.preventDefault();
        
        if (checkTimeOverlap(routineData.startTime, routineData.endTime, editingRoutineId)) {
            alert("Time conflict: This routine overlaps with an existing schedule.");
            return;
        }

        try {
            if (editingRoutineId) {
                await fetchAPI(`/api/tasks/routines/edit/${editingRoutineId}`, { method: 'PUT', body: JSON.stringify(routineData) });
                setEditingRoutineId(null);
            } else {
                await fetchAPI('/api/tasks/routines/add', { method: 'POST', body: JSON.stringify(routineData) });
            }
            setRoutineData({ name: '', startTime: '', endTime: '', note: '' });
            loadAllData();
        } catch (err) {
            alert(`Failed to save routine: ${err.message}`);
        }
    };

    const startEditRoutine = (routine) => {
        setRoutineData({ 
            name: routine.name, 
            startTime: routine.startTime || '', 
            endTime: routine.endTime || '', 
            note: routine.note || '' 
        });
        setEditingRoutineId(routine._id);
        setActiveTab('Routines');
    };

    const handleAddPlan = async (e) => {
        e.preventDefault();
        try {
            await fetchAPI('/api/tasks/plans/add', { method: 'POST', body: JSON.stringify(planData) });
            setPlanData({ title: '', milestone_date: '', note: '' });
            loadAllData();
        } catch (err) {
            alert(`Failed to add plan: ${err.message}`);
        }
    };

    const deleteItem = async (type, id) => {
        const endpoint = type === 'task' ? `/api/tasks/delete/${id}` : type === 'routine' ? `/api/tasks/routines/delete/${id}` : `/api/tasks/plans/delete/${id}`;
        try {
            await fetchAPI(endpoint, { method: 'DELETE' });
            loadAllData();
        } catch (err) {
            alert(`Failed to delete: ${err.message}`);
        }
    };

    const toggleItem = async (type, id) => {
        const endpoint = type === 'task' ? `/api/tasks/toggle/${id}` : type === 'routine' ? `/api/tasks/routines/toggle/${id}` : `/api/tasks/plans/toggle/${id}`;
        try {
            await fetchAPI(endpoint, { method: 'PUT' });
            loadAllData();
        } catch (err) {
            alert(`Failed to update status: ${err.message}`);
        }
    };

    const getLocalYYYYMMDD = (d) => {
        const offset = d.getTimezoneOffset() * 60000;
        return new Date(d.getTime() - offset).toISOString().split('T')[0];
    };

    const getMonthDays = () => {
        const year = currentTime.getFullYear();
        const month = currentTime.getMonth();
        const firstDay = new Date(year, month, 1).getDay(); 
        const daysInMonth = new Date(year, month + 1, 0).getDate();
        const days = [];
        for (let i = 0; i < firstDay; i++) days.push(null);
        for (let i = 1; i <= daysInMonth; i++) days.push(getLocalYYYYMMDD(new Date(year, month, i)));
        return days;
    };

    const getWeekDays = () => {
        const days = [];
        const first = currentTime.getDate() - currentTime.getDay();
        for (let i = 0; i < 7; i++) {
            const d = new Date(currentTime.getTime());
            d.setDate(first + i);
            days.push(getLocalYYYYMMDD(d));
        }
        return days;
    };

    const renderContent = () => {
        switch(activeTab) {
            case 'Dashboard':
                return (
                    <>
                        <div className="header-row"><h2>Overview Dashboard</h2></div>
                        <div className="stats-grid">
                            <div className="stat-card"><h4>Total Tasks</h4><div className="value">{tasks.length}</div></div>
                            <div className="stat-card"><h4>Active Routines</h4><div className="value">{routines.length}</div></div>
                            <div className="stat-card"><h4>Long-Term Plans</h4><div className="value">{plans.length}</div></div>
                        </div>

                        <div className="card">
                            <h3 style={{ marginBottom: '15px' }}>All Tasks</h3>
                            {tasks.length === 0 ? <p style={{ color: 'var(--text-muted)' }}>No tasks found.</p> : (
                                <ul className="item-list">
                                    {tasks.map(task => (
                                        <li key={task._id} className="item-row" style={{ opacity: task.completed ? 0.6 : 1, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                                            <div style={{ textDecoration: task.completed ? 'line-through' : 'none' }}>
                                                <strong>{task.title}</strong> <span className={`badge ${task.priority}`}>{task.priority}</span>
                                                <div style={{ fontSize: '0.85rem', color: 'var(--text-muted)', marginTop: '4px' }}>Due: {task.deadline_date} {task.deadline_time && `at ${task.deadline_time}`}</div>
                                                {task.note && <div style={{ fontSize: '0.8rem', color: 'var(--text-main)', marginTop: '6px', fontStyle: 'italic', backgroundColor: 'rgba(128, 128, 128, 0.1)', padding: '6px 10px', borderRadius: '6px' }}>📝 {task.note}</div>}
                                            </div>
                                            <div style={{ display: 'flex', gap: '10px' }}>
                                                {!task.completed && (
                                                    <button onClick={() => toggleItem('task', task._id)} style={{ backgroundColor: '#10b981', color: 'white', border: 'none', padding: '6px 12px', borderRadius: '4px', cursor: 'pointer', fontWeight: 'bold' }}>
                                                        Mark as Completed
                                                    </button>
                                                )}
                                                <button onClick={() => deleteItem('task', task._id)} className="btn-danger">Delete</button>
                                            </div>
                                        </li>
                                    ))}
                                </ul>
                            )}
                        </div>

                        <div className="card">
                            <h3 style={{ marginBottom: '15px' }}>Fixed Daily Routines</h3>
                            {routines.length === 0 ? <p style={{ color: 'var(--text-muted)' }}>No routines found.</p> : (
                                <ul className="item-list">
                                    {routines.map(routine => (
                                        <li key={routine._id} className="item-row" style={{ opacity: routine.completed ? 0.6 : 1, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                                            <div style={{ textDecoration: routine.completed ? 'line-through' : 'none' }}>
                                                <strong>{routine.name}</strong> <span className="badge Daily">Daily Fixed</span>
                                                <div style={{ fontSize: '0.85rem', color: 'var(--text-muted)', marginTop: '4px' }}>{routine.startTime} - {routine.endTime}</div>
                                                {routine.note && <div style={{ fontSize: '0.8rem', color: 'var(--text-main)', marginTop: '6px', fontStyle: 'italic', backgroundColor: 'rgba(128, 128, 128, 0.1)', padding: '6px 10px', borderRadius: '6px' }}>📝 {routine.note}</div>}
                                            </div>
                                            <div style={{ display: 'flex', gap: '10px' }}>
                                                {!routine.completed && (
                                                    <button onClick={() => toggleItem('routine', routine._id)} style={{ backgroundColor: '#10b981', color: 'white', border: 'none', padding: '6px 12px', borderRadius: '4px', cursor: 'pointer', fontWeight: 'bold' }}>
                                                        Mark as Completed
                                                    </button>
                                                )}
                                                <button onClick={() => startEditRoutine(routine)} style={{ backgroundColor: '#3b82f6', color: 'white', border: 'none', padding: '6px 12px', borderRadius: '4px', cursor: 'pointer', fontWeight: 'bold' }}>Edit</button>
                                                <button onClick={() => deleteItem('routine', routine._id)} className="btn-danger">Delete</button>
                                            </div>
                                        </li>
                                    ))}
                                </ul>
                            )}
                        </div>
                        
                        <div className="card">
                            <h3 style={{ marginBottom: '15px' }}>All Plans</h3>
                            {plans.length === 0 ? <p style={{ color: 'var(--text-muted)' }}>No plans found.</p> : (
                                <ul className="item-list">
                                    {plans.map(plan => (
                                        <li key={plan._id} className="item-row" style={{ opacity: plan.completed ? 0.6 : 1, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                                            <div style={{ textDecoration: plan.completed ? 'line-through' : 'none' }}>
                                                <strong>{plan.title}</strong>
                                                <div style={{ fontSize: '0.85rem', color: 'var(--text-muted)', marginTop: '4px' }}>Target: {plan.milestone_date}</div>
                                                {plan.note && <div style={{ fontSize: '0.8rem', color: 'var(--text-main)', marginTop: '6px', fontStyle: 'italic', backgroundColor: 'rgba(128, 128, 128, 0.1)', padding: '6px 10px', borderRadius: '6px' }}>📝 {plan.note}</div>}
                                            </div>
                                            <div style={{ display: 'flex', gap: '10px' }}>
                                                {!plan.completed && (
                                                    <button onClick={() => toggleItem('plan', plan._id)} style={{ backgroundColor: '#10b981', color: 'white', border: 'none', padding: '6px 12px', borderRadius: '4px', cursor: 'pointer', fontWeight: 'bold' }}>
                                                        Mark as Completed
                                                    </button>
                                                )}
                                                <button onClick={() => deleteItem('plan', plan._id)} className="btn-danger">Delete</button>
                                            </div>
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
                                <div style={{ display: 'flex', gap: '12px', width: '100%' }}>
                                    <input type="text" value={taskData.title} onChange={e => setTaskData({...taskData, title: e.target.value})} placeholder="Task Title" required />
                                    <select value={taskData.priority} onChange={e => setTaskData({...taskData, priority: e.target.value})}>
                                        <option value="High">High</option>
                                        <option value="Medium">Medium</option>
                                        <option value="Low">Low</option>
                                    </select>
                                </div>
                                <div style={{ display: 'flex', gap: '12px', width: '100%' }}>
                                    <input type="date" value={taskData.date} min={localTodayStr} onChange={e => setTaskData({...taskData, date: e.target.value})} required />
                                    <input type="time" value={taskData.time} min={taskData.date === localTodayStr ? localTimeStr : undefined} onChange={e => setTaskData({...taskData, time: e.target.value})} required />
                                </div>
                                <input type="text" value={taskData.note} onChange={e => setTaskData({...taskData, note: e.target.value})} placeholder="Add a quick note (optional)..." style={{ width: '100%' }} />
                                <button type="submit" className="btn-primary" style={{ width: '100%' }}>Add Task</button>
                            </form>
                        </div>
                    </>
                );
            case 'Routines':
                return (
                    <>
                        <div className="header-row"><h2>Daily Routines</h2></div>
                        <div className="card">
                            <h3 style={{ marginBottom: '15px' }}>{editingRoutineId ? 'Edit Routine' : 'Add New Routine'}</h3>
                            <form onSubmit={handleAddRoutine} className="form-group">
                                <div style={{ display: 'flex', gap: '12px', width: '100%' }}>
                                    <input type="text" value={routineData.name} onChange={e => setRoutineData({...routineData, name: e.target.value})} placeholder="Routine Name" required />
                                    <input type="time" value={routineData.startTime} onChange={e => setRoutineData({...routineData, startTime: e.target.value})} title="Start Time" required />
                                    <input type="time" value={routineData.endTime} onChange={e => setRoutineData({...routineData, endTime: e.target.value})} title="End Time" required />
                                </div>
                                <input type="text" value={routineData.note} onChange={e => setRoutineData({...routineData, note: e.target.value})} placeholder="Add a quick note (optional)..." style={{ width: '100%' }} />
                                <button type="submit" className="btn-primary" style={{ width: '100%' }}>
                                    {editingRoutineId ? 'Update Routine' : 'Add Routine'}
                                </button>
                                {editingRoutineId && (
                                    <button 
                                        type="button" 
                                        onClick={() => {
                                            setEditingRoutineId(null);
                                            setRoutineData({ name: '', startTime: '', endTime: '', note: '' });
                                        }} 
                                        style={{ width: '100%', marginTop: '10px', backgroundColor: 'transparent', border: '1px solid var(--border-color)', color: 'var(--text-main)', padding: '10px', borderRadius: '6px', cursor: 'pointer' }}
                                    >
                                        Cancel Edit
                                    </button>
                                )}
                            </form>
                        </div>
                    </>
                );
            case 'Plans':
                return (
                    <>
                        <div className="header-row"><h2>Long-Term Plans</h2></div>
                        <div className="card">
                            <h3 style={{ marginBottom: '15px' }}>Add Milestone Goal</h3>
                            <form onSubmit={handleAddPlan} className="form-group">
                                <div style={{ display: 'flex', gap: '12px', width: '100%' }}>
                                    <input type="text" value={planData.title} onChange={e => setPlanData({...planData, title: e.target.value})} placeholder="Plan or Goal Title" required />
                                    <input type="date" value={planData.milestone_date} min={localTodayStr} onChange={e => setPlanData({...planData, milestone_date: e.target.value})} required />
                                </div>
                                <input type="text" value={planData.note} onChange={e => setPlanData({...planData, note: e.target.value})} placeholder="Add a quick note (optional)..." style={{ width: '100%' }} />
                                <button type="submit" className="btn-primary" style={{ width: '100%' }}>Add Plan</button>
                            </form>
                        </div>
                    </>
                );
            case 'Calendar':
                return (
                    <>
                        <div className="header-row">
                            <h2>Schedule Calendar</h2>
                            <div style={{ display: 'flex', gap: '10px' }}>
                                <button 
                                    onClick={() => setCalendarView('month')}
                                    style={{
                                        padding: '8px 16px', borderRadius: '6px', fontWeight: 'bold', cursor: 'pointer',
                                        backgroundColor: calendarView === 'month' ? 'var(--primary)' : 'transparent',
                                        color: calendarView === 'month' ? '#fff' : 'var(--primary)',
                                        border: '2px solid var(--primary)'
                                    }}>
                                    Month View
                                </button>
                                <button 
                                    onClick={() => setCalendarView('week')}
                                    style={{
                                        padding: '8px 16px', borderRadius: '6px', fontWeight: 'bold', cursor: 'pointer',
                                        backgroundColor: calendarView === 'week' ? 'var(--primary)' : 'transparent',
                                        color: calendarView === 'week' ? '#fff' : 'var(--primary)',
                                        border: '2px solid var(--primary)'
                                    }}>
                                    Week Details
                                </button>
                            </div>
                        </div>

                        {calendarView === 'month' ? (
                            <div style={{ backgroundColor: 'var(--card-bg)', padding: '20px', borderRadius: '12px', border: '1px solid var(--border-color)' }}>
                                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(7, 1fr)', gap: '10px', marginBottom: '10px', textAlign: 'center', fontWeight: 'bold', color: 'var(--text-muted)' }}>
                                    <div>Sun</div><div>Mon</div><div>Tue</div><div>Wed</div><div>Thu</div><div>Fri</div><div>Sat</div>
                                </div>
                                <div className="calendar-grid" style={{ marginTop: 0 }}>
                                    {getMonthDays().map((dateStr, idx) => {
                                        if (!dateStr) return <div key={`empty-${idx}`} style={{ minHeight: '100px', backgroundColor: 'transparent' }} />;
                                        
                                        const dayTasks = tasks.filter(t => t.deadline_date === dateStr);
                                        const dayPlans = plans.filter(p => p.milestone_date === dateStr);
                                        const isToday = dateStr === localTodayStr;

                                        return (
                                            <div key={dateStr} className="calendar-day-box" style={{ border: isToday ? '2px solid var(--primary)' : '1px solid var(--border-color)' }}>
                                                <div className="calendar-day-header" style={{ color: isToday ? 'var(--primary)' : 'var(--text-muted)' }}>
                                                    {new Date(dateStr).getDate()}
                                                </div>
                                                {routines.slice(0, 2).map(r => (
                                                    <div key={`r-${r._id}`} className="calendar-item-chip chip-routine" style={{ textDecoration: r.completed ? 'line-through' : 'none', opacity: r.completed ? 0.5 : 1 }}>
                                                        🔄 {r.name}
                                                    </div>
                                                ))}
                                                {dayTasks.slice(0, 2).map(t => (
                                                    <div key={`t-${t._id}`} className="calendar-item-chip chip-task" style={{ textDecoration: t.completed ? 'line-through' : 'none', opacity: t.completed ? 0.5 : 1 }}>
                                                        📌 {t.title}
                                                    </div>
                                                ))}
                                                {dayPlans.slice(0, 2).map(p => (
                                                    <div key={`p-${p._id}`} className="calendar-item-chip chip-plan" style={{ textDecoration: p.completed ? 'line-through' : 'none', opacity: p.completed ? 0.5 : 1 }}>
                                                        🎯 {p.title}
                                                    </div>
                                                ))}
                                            </div>
                                        );
                                    })}
                                </div>
                            </div>
                        ) : (
                            <div style={{ display: 'flex', flexDirection: 'column', gap: '15px' }}>
                                {getWeekDays().map(dateStr => {
                                    const dayTasks = tasks.filter(t => t.deadline_date === dateStr);
                                    const dayPlans = plans.filter(p => p.milestone_date === dateStr);
                                    const d = new Date(dateStr);
                                    const dayName = new Date(d.getTime() + d.getTimezoneOffset() * 60000).toLocaleDateString('en-US', { weekday: 'long', month: 'short', day: 'numeric' });
                                    const isToday = dateStr === localTodayStr;

                                    return (
                                        <div key={dateStr} className="card" style={{ padding: '20px', borderLeft: isToday ? '5px solid var(--primary)' : '1px solid var(--border-color)' }}>
                                            <h3 style={{ borderBottom: '1px solid var(--border-color)', paddingBottom: '10px', marginBottom: '15px', color: isToday ? 'var(--primary)' : 'var(--text-main)' }}>
                                                {dayName} {isToday && '(Today)'}
                                            </h3>
                                            
                                            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '20px' }}>
                                                <div style={{ flex: '1', minWidth: '220px' }}>
                                                    <h4 style={{ color: 'var(--text-muted)', marginBottom: '10px', fontSize: '0.9rem' }}>DAILY ROUTINES</h4>
                                                    {routines.length === 0 ? <p style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>No routines</p> : routines.map(r => (
                                                        <div key={r._id} style={{ padding: '10px', backgroundColor: 'rgba(59, 130, 246, 0.1)', color: '#3b82f6', borderRadius: '6px', marginBottom: '8px', fontSize: '0.9rem', display: 'flex', justifyContent: 'space-between' }}>
                                                            <span style={{ textDecoration: r.completed ? 'line-through' : 'none' }}>🔄 {r.name}</span>
                                                            <strong>{r.startTime} - {r.endTime}</strong>
                                                        </div>
                                                    ))}
                                                </div>

                                                <div style={{ flex: '1', minWidth: '220px' }}>
                                                    <h4 style={{ color: 'var(--text-muted)', marginBottom: '10px', fontSize: '0.9rem' }}>TASKS</h4>
                                                    {dayTasks.length === 0 ? <p style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>No tasks scheduled</p> : dayTasks.map(t => (
                                                        <div key={t._id} style={{ padding: '10px', backgroundColor: 'rgba(220, 38, 38, 0.1)', color: 'var(--primary)', borderRadius: '6px', marginBottom: '8px', fontSize: '0.9rem', display: 'flex', justifyContent: 'space-between' }}>
                                                            <span style={{ textDecoration: t.completed ? 'line-through' : 'none' }}>📌 {t.title} ({t.priority})</span>
                                                            <strong>{t.deadline_time}</strong>
                                                        </div>
                                                    ))}
                                                </div>

                                                <div style={{ flex: '1', minWidth: '220px' }}>
                                                    <h4 style={{ color: 'var(--text-muted)', marginBottom: '10px', fontSize: '0.9rem' }}>LONG-TERM PLANS</h4>
                                                    {dayPlans.length === 0 ? <p style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>No milestones</p> : dayPlans.map(p => (
                                                        <div key={p._id} style={{ padding: '10px', backgroundColor: 'rgba(139, 92, 246, 0.1)', color: '#8b5cf6', borderRadius: '6px', marginBottom: '8px', fontSize: '0.9rem' }}>
                                                            <span style={{ textDecoration: p.completed ? 'line-through' : 'none' }}>🎯 {p.title}</span>
                                                        </div>
                                                    ))}
                                                </div>
                                            </div>
                                        </div>
                                    );
                                })}
                            </div>
                        )}
                    </>
                );
            default: return null;
        }
    };

    return (
        <div className="dashboard-layout">
            <aside className="sidebar">
                <div className="sidebar-brand">⚡ SyncMind</div>
                <nav>
                    <button className={`nav-btn ${activeTab === 'Dashboard' ? 'active' : ''}`} onClick={() => setActiveTab('Dashboard')}>Dashboard</button>
                    <button className={`nav-btn ${activeTab === 'Tasks' ? 'active' : ''}`} onClick={() => setActiveTab('Tasks')}>Tasks</button>
                    <button className={`nav-btn ${activeTab === 'Routines' ? 'active' : ''}`} onClick={() => setActiveTab('Routines')}>Routines</button>
                    <button className={`nav-btn ${activeTab === 'Plans' ? 'active' : ''}`} onClick={() => setActiveTab('Plans')}>Plans</button>
                    <button className={`nav-btn ${activeTab === 'Calendar' ? 'active' : ''}`} onClick={() => setActiveTab('Calendar')}>Calendar</button>
                    <button className="nav-btn" onClick={() => navigate('/ai-chat')} style={{ color: '#ef4444', marginTop: '10px' }}>✨ Ask AI</button>
                    <button className="nav-btn" onClick={toggleTheme} style={{ marginTop: 'auto', borderTop: '1px solid #333' }}>
                        {theme === 'light' ? '🌙 Dark Mode' : '☀️ Light Mode'}
                    </button>
                </nav>
                <button className="logout-btn" onClick={() => { localStorage.removeItem('token'); navigate('/login'); }}>Logout</button>
            </aside>
            <main className="main-content">
                <div style={{ textAlign: 'right', color: 'var(--text-muted)', fontSize: '0.9rem', marginBottom: '20px', fontWeight: '600' }}>
                    {formattedTime}
                </div>
                {renderContent()}
            </main>
        </div>
    );
}