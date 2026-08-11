from flask import Blueprint, request, jsonify
from functools import wraps
import jwt
import os
import requests
from datetime import datetime, timedelta
from bson.objectid import ObjectId
from apscheduler.schedulers.background import BackgroundScheduler

task_bp = Blueprint('task_bp', __name__)
JWT_SECRET = os.getenv('JWT_SECRET', 'super-secret-key')
BREVO_API_KEY = os.getenv('BREVO_API_KEY', '')

# Initialize Background Scheduler for Email Reminders
scheduler = BackgroundScheduler()
scheduler.start()

# FIX: Lazy-load the database to prevent Circular Import crashes
def get_db():
    from app import mongo
    return mongo.db

def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = None
        if 'Authorization' in request.headers:
            token = request.headers['Authorization'].split(" ")[1]
        if not token:
            return jsonify({'error': 'Token is missing!'}), 401
        try:
            data = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
            current_user_email = data['email']
        except:
            return jsonify({'error': 'Token is invalid!'}), 401
        return f(current_user_email, *args, **kwargs)
    return decorated

# --- HELPERS ---
def send_routine_reminder(user_email, routine_name, start_time):
    """Sends email via Brevo exactly 10 minutes before the routine."""
    url = "https://api.brevo.com/v3/smtp/email"
    headers = {
        "accept": "application/json",
        "api-key": BREVO_API_KEY,
        "content-type": "application/json"
    }
    payload = {
        "sender": {"name": "SyncMind Scheduler", "email": "notifications@syncmind.com"},
        "to": [{"email": user_email}],
        "subject": f"Reminder: '{routine_name}' starts in 10 minutes!",
        "textContent": f"Hello,\n\nThis is an automated reminder that your daily routine '{routine_name}' is scheduled to start at {start_time}.\n\nStay on track!"
    }
    try:
        requests.post(url, json=payload, headers=headers)
    except Exception as e:
        print(f"Brevo email failed: {e}")

def to_minutes(time_str):
    if not time_str: 
        return 0
    try:
        # Forces string conversion and safely attempts to split HH:MM
        h, m = map(int, str(time_str).split(':'))
        return h * 60 + m
    except Exception:
        # If the database contains old/invalid time formats, ignore them safely
        return 0

def check_time_conflict(email, new_start_str, new_end_str, skip_id=None):
    """Validates time slots to prevent overlaps across the board."""
    if not new_start_str or not new_end_str: return False
    ns = to_minutes(new_start_str)
    ne = to_minutes(new_end_str)

    # 1. Check Routines
    routines = list(get_db().ROUTINES.find({'user': email, 'completed': False}))
    for r in routines:
        if skip_id and str(r['_id']) == str(skip_id): continue
        if r.get('startTime') and r.get('endTime'):
            rs = to_minutes(r['startTime'])
            re = to_minutes(r['endTime'])
            if ns < re and ne > rs: return True # Overlap

    # 2. Check Tasks (Assuming a standard 30 min block for scheduling overlap purposes)
    tasks = list(get_db().TASKS.find({'user': email, 'completed': False}))
    for t in tasks:
        if t.get('deadline_time'):
            ts = to_minutes(t['deadline_time'])
            te = ts + 30 
            if ns < te and ne > ts: return True

    return False

# --- TASKS ---
@task_bp.route('/', methods=['GET'])
@token_required
def get_tasks(current_user_email):
    tasks = list(get_db().TASKS.find({'user': current_user_email}))
    for t in tasks: t['_id'] = str(t['_id'])
    return jsonify({'tasks': tasks}), 200

@task_bp.route('/add', methods=['POST'])
@token_required
def add_task(current_user_email):
    data = request.json
    d_time = data.get('time')
    
    # Conflict check for tasks (assumes 30min block)
    if d_time:
        ts = to_minutes(d_time)
        te_str = f"{(ts+30)//60:02d}:{(ts+30)%60:02d}"
        if check_time_conflict(current_user_email, d_time, te_str):
            return jsonify({'error': 'Time conflict: Overlaps with an existing schedule'}), 409

    get_db().TASKS.insert_one({
        'user': current_user_email,
        'title': data.get('title'),
        'priority': data.get('priority'),
        'deadline_date': data.get('date'),
        'deadline_time': d_time,
        'note': data.get('note', ''),
        'completed': False
    })
    return jsonify({'message': 'Task added'}), 201

@task_bp.route('/delete/<task_id>', methods=['DELETE'])
@token_required
def delete_task(current_user_email, task_id):
    get_db().TASKS.delete_one({'_id': ObjectId(task_id), 'user': current_user_email})
    return jsonify({'message': 'Task deleted'}), 200

@task_bp.route('/toggle/<item_id>', methods=['PUT'])
@token_required
def toggle_task(current_user_email, item_id):
    task = get_db().TASKS.find_one({'_id': ObjectId(item_id), 'user': current_user_email})
    if task:
        get_db().TASKS.update_one({'_id': ObjectId(item_id)}, {'$set': {'completed': not task.get('completed', False)}})
        return jsonify({'message': 'Task toggled'}), 200
    return jsonify({'error': 'Not found'}), 404

# --- ROUTINES ---
@task_bp.route('/routines/', methods=['GET'])
@token_required
def get_routines(current_user_email):
    routines = list(get_db().ROUTINES.find({'user': current_user_email}))
    for r in routines: r['_id'] = str(r['_id'])
    return jsonify({'routines': routines}), 200

@task_bp.route('/routines/add', methods=['POST'])
@token_required
def add_routine(current_user_email):
    data = request.json
    st = data.get('startTime')
    et = data.get('endTime')
    name = data.get('name')

    if check_time_conflict(current_user_email, st, et):
        return jsonify({'error': 'Time conflict: Overlaps with an existing schedule'}), 409

    result = get_db().ROUTINES.insert_one({
        'user': current_user_email,
        'name': name,
        'startTime': st,
        'endTime': et,
        'note': data.get('note', ''),
        'completed': False
    })
    routine_id = str(result.inserted_id)

    # Schedule Email Reminder
    if st:
        try:
            start_dt = datetime.strptime(st, "%H:%M")
            reminder_time = start_dt - timedelta(minutes=10)
            scheduler.add_job(
                func=send_routine_reminder,
                trigger='cron',
                hour=reminder_time.hour,
                minute=reminder_time.minute,
                args=[current_user_email, name, st],
                id=routine_id
            )
        except Exception as e:
            print("Failed to schedule email:", e)

    return jsonify({'message': 'Routine added'}), 201

@task_bp.route('/routines/edit/<routine_id>', methods=['PUT'])
@token_required
def edit_routine(current_user_email, routine_id):
    data = request.json
    st = data.get('startTime')
    et = data.get('endTime')
    name = data.get('name')

    if check_time_conflict(current_user_email, st, et, skip_id=routine_id):
        return jsonify({'error': 'Time conflict: Overlaps with an existing schedule'}), 409

    get_db().ROUTINES.update_one(
        {'_id': ObjectId(routine_id), 'user': current_user_email},
        {'$set': {
            'name': name,
            'startTime': st,
            'endTime': et,
            'note': data.get('note', '')
        }}
    )

    # Update Scheduled Email
    try:
        scheduler.remove_job(routine_id)
    except:
        pass
    if st:
        try:
            start_dt = datetime.strptime(st, "%H:%M")
            reminder_time = start_dt - timedelta(minutes=10)
            scheduler.add_job(
                func=send_routine_reminder,
                trigger='cron',
                hour=reminder_time.hour,
                minute=reminder_time.minute,
                args=[current_user_email, name, st],
                id=routine_id
            )
        except Exception as e:
            print("Failed to reschedule email:", e)

    return jsonify({'message': 'Routine updated'}), 200

@task_bp.route('/routines/delete/<routine_id>', methods=['DELETE'])
@token_required
def delete_routine(current_user_email, routine_id):
    get_db().ROUTINES.delete_one({'_id': ObjectId(routine_id), 'user': current_user_email})
    try:
        scheduler.remove_job(routine_id)
    except:
        pass
    return jsonify({'message': 'Routine deleted'}), 200

@task_bp.route('/routines/toggle/<item_id>', methods=['PUT'])
@token_required
def toggle_routine(current_user_email, item_id):
    routine = get_db().ROUTINES.find_one({'_id': ObjectId(item_id), 'user': current_user_email})
    if routine:
        get_db().ROUTINES.update_one({'_id': ObjectId(item_id)}, {'$set': {'completed': not routine.get('completed', False)}})
        return jsonify({'message': 'Routine toggled'}), 200
    return jsonify({'error': 'Not found'}), 404

# --- PLANS ---
@task_bp.route('/plans/', methods=['GET'])
@token_required
def get_plans(current_user_email):
    plans = list(get_db().PLANS.find({'user': current_user_email}))
    for p in plans: p['_id'] = str(p['_id'])
    return jsonify({'plans': plans}), 200

@task_bp.route('/plans/add', methods=['POST'])
@token_required
def add_plan(current_user_email):
    data = request.json
    get_db().PLANS.insert_one({
        'user': current_user_email,
        'title': data.get('title'),
        'milestone_date': data.get('milestone_date'),
        'note': data.get('note', ''),
        'completed': False
    })
    return jsonify({'message': 'Plan added'}), 201

@task_bp.route('/plans/delete/<plan_id>', methods=['DELETE'])
@token_required
def delete_plan(current_user_email, plan_id):
    get_db().PLANS.delete_one({'_id': ObjectId(plan_id), 'user': current_user_email})
    return jsonify({'message': 'Plan deleted'}), 200

@task_bp.route('/plans/toggle/<item_id>', methods=['PUT'])
@token_required
def toggle_plan(current_user_email, item_id):
    plan = get_db().PLANS.find_one({'_id': ObjectId(item_id), 'user': current_user_email})
    if plan:
        get_db().PLANS.update_one({'_id': ObjectId(item_id)}, {'$set': {'completed': not plan.get('completed', False)}})
        return jsonify({'message': 'Plan toggled'}), 200
    return jsonify({'error': 'Not found'}), 404