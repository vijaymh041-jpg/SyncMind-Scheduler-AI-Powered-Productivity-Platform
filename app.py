from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from pymongo import MongoClient
from dotenv import load_dotenv
import os
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
import uuid # For generating verification tokens
import datetime # For token expiration
from bson.objectid import ObjectId # Moved from within load_user function

# Brevo API for email sending
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import requests

# Google Generative AI
import google.generativeai as genai

load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'a_very_secret_key') # Needed for Flask-Login and session management
app.config['MONGO_URI'] = os.getenv('MONGO_URI', 'mongodb://localhost:27017/routinehub')
mongo = MongoClient(app.config['MONGO_URI'])
db = mongo.get_database('ROUTINEHUB') # Get the database instance
# Top-level collections for tasks/routines/plans and their completed counterparts
tasks_col = db.tasks
routines_col = db.routines
plans_col = db.plans
tasks_completed_col = db.Task_completed
routines_completed_col = db.Rotine_Completed
plans_completed_col = db.Plans_completed

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login' # Set the login view

# Configure Brevo SMTP
BREVO_SMTP_SERVER = 'smtp-relay.brevo.com'
BREVO_SMTP_PORT = 587  # Using 587 for TLS
# Brevo provides a specific SMTP login (looks like a09aa0001@smtp-brevo.com). Use
# `BREVO_SMTP_LOGIN` for that value. Fall back to SENDER_EMAIL for backward compat.
BREVO_SMTP_USERNAME = os.getenv('BREVO_SMTP_LOGIN', os.getenv('SENDER_EMAIL', '777jay7vijay777@gmail.com'))
# Use the SMTP key value (preferred) or fall back to BREVO_API_KEY if you stored it there.
BREVO_SMTP_PASSWORD = os.getenv('BREVO_SMTP_KEY', os.getenv('BREVO_API_KEY'))
# Display sender (must be a verified sender in Brevo)
BREVO_SENDER = os.getenv('SENDER_EMAIL', BREVO_SMTP_USERNAME)

# REST API key for Brevo (if you want to use HTTP API fallback)
BREVO_REST_API_KEY = os.getenv('BREVO_API_KEY')

# Configure Google Generative AI
genai.configure(api_key=os.getenv('GOOGLE_API_KEY'))

def send_email(to_email, subject, html_content):
    msg = MIMEMultipart('alternative')
    msg['Subject'] = subject
    msg['From'] = f"Routine Hub <{BREVO_SENDER}>"
    msg['To'] = to_email

    part = MIMEText(html_content, 'html')
    msg.attach(part)
    # Try SMTP first
    try:
        print(f"Attempting to send email to {to_email} via SMTP login {BREVO_SMTP_USERNAME}")
        server = smtplib.SMTP(BREVO_SMTP_SERVER, BREVO_SMTP_PORT, timeout=10)
        server.set_debuglevel(0)
        server.ehlo()
        server.starttls()
        server.ehlo()

        pwd_present = 'YES' if (BREVO_SMTP_PASSWORD and len(BREVO_SMTP_PASSWORD) > 0) else 'NO'
        print(f"SMTP auth username: {BREVO_SMTP_USERNAME}")
        print(f"SMTP envelope sender (BREVO_SENDER): {BREVO_SENDER}")
        print(f"SMTP password present: {pwd_present}")

        server.login(BREVO_SMTP_USERNAME, BREVO_SMTP_PASSWORD)
        server.sendmail(BREVO_SENDER, to_email, msg.as_string())
        server.quit()
        print("Email sent successfully via SMTP")
        return True
    except Exception as e:
        print(f"SMTP send failed: {e}")
        # fallback to REST API if available
        try:
            print("Falling back to Brevo REST API send")
            return send_email_rest(to_email, subject, html_content)
        except Exception as e2:
            print(f"REST fallback failed: {e2}")
            return False


def send_email_rest(to_email, subject, html_content):
    """Send email using Brevo HTTP API v3 SMTP endpoint."""
    if not BREVO_REST_API_KEY:
        raise RuntimeError("BREVO_REST_API_KEY not configured")
    url = "https://api.brevo.com/v3/smtp/email"
    headers = {
        'api-key': BREVO_REST_API_KEY,
        'Content-Type': 'application/json'
    }
    payload = {
        'sender': {'name': 'Routine Hub', 'email': BREVO_SENDER},
        'to': [{'email': to_email}],
        'subject': subject,
        'htmlContent': html_content
    }
    resp = requests.post(url, json=payload, headers=headers, timeout=10)
    if resp.status_code in (200,201):
        print('Email sent via REST API')
        return True
    else:
        print('BREVO REST API error', resp.status_code, resp.text)
        return False
class User(UserMixin):
    def __init__(self, username, email, password_hash, is_verified=False, verification_token=None, token_expiration=None, reset_token=None, reset_token_expiration=None, routines=None, tasks=None, id=None):
        self.username = username
        self.email = email
        self.password_hash = password_hash
        self.is_verified = is_verified
        self.verification_token = verification_token
        self.token_expiration = token_expiration
        self.reset_token = reset_token
        self.reset_token_expiration = reset_token_expiration
        self.routines = routines if routines is not None else []
        self.tasks = tasks if tasks is not None else []
        self.id = str(id) if id else None # Convert ObjectId to string

    @staticmethod
    def from_mongo(mongo_doc):
        if mongo_doc:
            routines = mongo_doc.get('routines', [])
            routines = [{**r, '_id': str(r['_id'])} for r in routines if '_id' in r]
            tasks = mongo_doc.get('tasks', [])
            tasks = [{**t, '_id': str(t['_id'])} for t in tasks if '_id' in t]
            return User(
                username=mongo_doc['username'],
                email=mongo_doc['email'],
                password_hash=mongo_doc['password_hash'],
                is_verified=mongo_doc.get('is_verified', False),
                verification_token=mongo_doc.get('verification_token'),
                token_expiration=mongo_doc.get('token_expiration'),
                reset_token=mongo_doc.get('reset_token'),
                reset_token_expiration=mongo_doc.get('reset_token_expiration'),
                routines=routines,
                tasks=tasks,
                id=mongo_doc['_id']
            )
        return None

    def get_id(self):
        return str(self.id)

@login_manager.user_loader
def load_user(user_id):
    try:
        user_data = db.users.find_one({'_id': ObjectId(user_id)})
        return User.from_mongo(user_data) if user_data else None
    except Exception as e:
        return None

@app.route('/')
def home():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return render_template('index.html')

@app.route('/dashboard')
@login_required
def dashboard():
    # Query fresh user data from DB to compute counts and upcoming items
    try:
        user_doc = db.users.find_one({'_id': ObjectId(current_user.id)})
    except Exception:
        user_doc = None

    # fetch from collections
    routines = list(routines_col.find({'user_id': ObjectId(current_user.id)})) if user_doc else []
    tasks = list(tasks_col.find({'user_id': ObjectId(current_user.id)})) if user_doc else []
    plans = list(plans_col.find({'user_id': ObjectId(current_user.id)})) if user_doc else []

    total_routines = len(routines)
    total_tasks = len(tasks)
    pending_routines = sum(1 for r in routines if r.get('status')!='completed')
    pending_tasks = sum(1 for t in tasks if t.get('status')!='completed')

    # Find next upcoming task/plan by date
    def parse_dt(item):
        try:
            d = item.get('deadline_date') or item.get('date')
            t = item.get('deadline_time') or item.get('time') or '00:00'
            if not d:
                return None
            return datetime.datetime.fromisoformat(f"{d} {t}")
        except Exception:
            return None

    next_task = None
    next_plan = None
    now = datetime.datetime.utcnow()
    task_times = [(parse_dt(t), t) for t in tasks]
    task_times = [p for p in task_times if p[0] and p[0] >= now]
    if task_times:
        next_task = min(task_times, key=lambda x: x[0])[1]

    plan_times = [(parse_dt(p), p) for p in plans]
    plan_times = [p for p in plan_times if p[0] and p[0] >= now]
    if plan_times:
        next_plan = min(plan_times, key=lambda x: x[0])[1]

    # Build simple top-5 lists (by numeric priority when available, otherwise fallback to insertion order)
    def _priority_val(item):
        p = item.get('priority') if isinstance(item, dict) else None
        try:
            return int(p)
        except Exception:
            mapping = {'low': 1, 'normal': 2, 'medium': 2, 'high': 3, 'critical': 4}
            return mapping.get(str(p).lower(), 0)

    top_tasks = sorted(tasks, key=_priority_val, reverse=True)[:5] if tasks else []
    top_routines = sorted(routines, key=_priority_val, reverse=True)[:5] if routines else []
    top_plans = sorted(plans, key=_priority_val, reverse=True)[:5] if plans else []

    return render_template('dashboard.html', user=current_user,
                           total_routines=total_routines, total_tasks=total_tasks,
                           pending_routines=pending_routines, pending_tasks=pending_tasks,
                           next_task=next_task, next_plan=next_plan,
                           tasks=tasks, routines=routines, plans=plans,
                           top_tasks=top_tasks, top_routines=top_routines, top_plans=top_plans)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')

        try:
            if db.users.find_one({'username': username}):
                flash('Username already exists.')
                return redirect(url_for('register'))
            if db.users.find_one({'email': email}):
                flash('Email already registered.')
                return redirect(url_for('register'))
        except Exception as e:
            flash('Database connection error. Please ensure MongoDB is running.')
            return redirect(url_for('register'))

        # Create a pending registration (do NOT add to users collection yet)
        hashed_password = generate_password_hash(password)
        verification_token = str(uuid.uuid4())
        token_expiration = datetime.datetime.utcnow() + datetime.timedelta(hours=24) # 24 hour expiration

        pending = {
            'username': username,
            'email': email,
            'password_hash': hashed_password,
            'verification_token': verification_token,
            'token_expiration': token_expiration,
            'created_at': datetime.datetime.utcnow()
        }
        try:
            # Remove any previous pending for this email
            db.pending_users.delete_many({'email': email})
            db.pending_users.insert_one(pending)
        except Exception as e:
            flash('Database connection error. Please ensure MongoDB is running.')
            return redirect(url_for('register'))

        # Send verification email (user will be created after verifying)
        html_content = render_template('email/verify_email.html', username=username, token=verification_token)

        if send_email(email, "Verify Your Routine Hub Account", html_content):
            flash('A verification email has been sent to your email address. Complete verification to finish registration.')
        else:
            flash('Error sending verification email. Please try again later.')

        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        try:
            user_data = db.users.find_one({'email': email})
        except Exception as e:
            flash('Database connection error. Please ensure MongoDB is running.')
            return redirect(url_for('login'))

        if user_data and check_password_hash(user_data['password_hash'], password):
            user = User.from_mongo(user_data)
            if user.is_verified:
                login_user(user)
                flash('Logged in successfully.')
                return redirect(url_for('home'))
            else:
                flash('Please verify your email address to log in.')
        else:
            flash('Invalid email or password.')

    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.')
    return redirect(url_for('home'))

@app.route('/forgot_password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        email = request.form.get('email')
        try:
            user = db.users.find_one({'email': email})
        except Exception as e:
            flash('Database connection error. Please ensure MongoDB is running.')
            return redirect(url_for('forgot_password'))

        if user:
            reset_token = str(uuid.uuid4())
            reset_token_expiration = datetime.datetime.utcnow() + datetime.timedelta(hours=1) # 1 hour expiration
            try:
                db.users.update_one(
                    {'_id': user['_id']},
                    {'$set': {'reset_token': reset_token, 'reset_token_expiration': reset_token_expiration}}
                )
            except Exception as e:
                flash('Database connection error. Please ensure MongoDB is running.')
                return redirect(url_for('forgot_password'))

            # Send reset password email
            html_content = render_template('email/reset_password.html', username=user['username'], token=reset_token)

            if send_email(email, "Reset Your Routine Hub Password", html_content):
                flash('A password reset link has been sent to your email address.')
            else:
                flash('Error sending password reset email. Please try again later.')
        else:
            flash('No account found with that email address.')

        return redirect(url_for('login'))
    return render_template('forgot_password.html')

@app.route('/reset_password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    try:
        user = db.users.find_one({'reset_token': token})
    except Exception as e:
        flash('Database connection error. Please ensure MongoDB is running.')
        return redirect(url_for('forgot_password'))
    if not user:
        flash('Invalid or expired password reset token.')
        return redirect(url_for('forgot_password'))

    if user['reset_token_expiration'] < datetime.datetime.utcnow():
        flash('Password reset token has expired.')
        try:
            db.users.update_one({'_id': user['_id']}, {'$set': {'reset_token': None, 'reset_token_expiration': None}})
        except Exception as e:
            pass  # Ignore if can't update
        return redirect(url_for('forgot_password'))

    if request.method == 'POST':
        new_password = request.form.get('password')
        hashed_password = generate_password_hash(new_password)
        try:
            db.users.update_one(
                {'_id': user['_id']},
                {'$set': {'password_hash': hashed_password, 'reset_token': None, 'reset_token_expiration': None}}
            )
        except Exception as e:
            flash('Database connection error. Please ensure MongoDB is running.')
            return redirect(url_for('reset_password', token=token))
        flash('Your password has been reset successfully. You can now log in.')
        return redirect(url_for('login'))

    return render_template('reset_password.html', token=token)

@app.route('/guest')
def guest():
    return render_template('guest.html')


@app.route('/tasks')
@login_required
def tasks():
    try:
        today_str = datetime.datetime.now().strftime('%Y-%m-%d')
        todays_count = tasks_col.count_documents({'user_id': ObjectId(current_user.id), 'created_at_date': today_str})
        completed_count = tasks_completed_col.count_documents({'user_id': ObjectId(current_user.id)})
        pending_count = tasks_col.count_documents({'user_id': ObjectId(current_user.id)})

        tasks_data = list(tasks_col.find({'user_id': ObjectId(current_user.id)}).sort('created_at', -1))
        for task in tasks_data:
            task['_id'] = str(task['_id'])
        return render_template('tasks.html', tasks=tasks_data, todays_count=todays_count, completed_count=completed_count, pending_count=pending_count)
    except Exception as e:
        print(f"Error on tasks route: {e}")
        return render_template('tasks.html', tasks=[], todays_count=0, completed_count=0, pending_count=0)


@app.route('/routines')
@login_required
def routines():
    try:
        today_str = datetime.datetime.now().strftime('%Y-%m-%d')
        todays_count = routines_col.count_documents({'user_id': ObjectId(current_user.id), 'created_at_date': today_str})
        completed_count = routines_completed_col.count_documents({'user_id': ObjectId(current_user.id)})
        pending_count = routines_col.count_documents({'user_id': ObjectId(current_user.id)})

        routines_data = list(routines_col.find({'user_id': ObjectId(current_user.id)}).sort('created_at', -1))
        for routine in routines_data:
            routine['_id'] = str(routine['_id'])
        return render_template('routines.html', routines=routines_data, todays_count=todays_count, completed_count=completed_count, pending_count=pending_count)
    except Exception as e:
        print(f"Error on routines route: {e}")
        return render_template('routines.html', routines=[], todays_count=0, completed_count=0, pending_count=0)


@app.route('/plan')
@login_required
def plan():
    try:
        today_str = datetime.datetime.now().strftime('%Y-%m-%d')
        todays_count = plans_col.count_documents({'user_id': ObjectId(current_user.id), 'created_at_date': today_str})
        completed_count = plans_completed_col.count_documents({'user_id': ObjectId(current_user.id)})
        pending_count = plans_col.count_documents({'user_id': ObjectId(current_user.id)})

        plans_data = list(plans_col.find({'user_id': ObjectId(current_user.id)}).sort('created_at', -1))
        for plan_item in plans_data:
            plan_item['_id'] = str(plan_item['_id'])
        return render_template('plan.html', plans=plans_data, todays_count=todays_count, completed_count=completed_count, pending_count=pending_count)
    except Exception as e:
        print(f"Error on plan route: {e}")
        return render_template('plan.html', plans=[], todays_count=0, completed_count=0, pending_count=0)


@app.route('/email_setup')
@login_required
def email_setup():
    return render_template('email_setup.html')


@app.route('/api/my_tasks')
@login_required
def api_my_tasks():
    try:
        try:
            page = int(request.args.get('page', 1))
            per_page = int(request.args.get('per_page', 10))
        except Exception:
            page = 1; per_page = 10
        skip = (page - 1) * per_page
        cursor = tasks_col.find({'user_id': ObjectId(current_user.id)}).skip(skip).limit(per_page)
        page_tasks = []
        total = tasks_col.count_documents({'user_id': ObjectId(current_user.id)})
        for t in cursor:
            t['_id'] = str(t['_id'])
            page_tasks.append(t)
        return jsonify({'tasks': page_tasks, 'total': total, 'page': page, 'per_page': per_page})
    except Exception:
        return jsonify({'tasks': [], 'total': 0, 'page': 1, 'per_page': 10})


@app.route('/api/my_routines')
@login_required
def api_my_routines():
    try:
        try:
            page = int(request.args.get('page', 1))
            per_page = int(request.args.get('per_page', 10))
        except Exception:
            page = 1; per_page = 10
        skip = (page - 1) * per_page
        cursor = routines_col.find({'user_id': ObjectId(current_user.id)}).skip(skip).limit(per_page)
        page_routines = []
        total = routines_col.count_documents({'user_id': ObjectId(current_user.id)})
        for r in cursor:
            r['_id'] = str(r['_id'])
            page_routines.append(r)
        return jsonify({'routines': page_routines, 'total': total, 'page': page, 'per_page': per_page})
    except Exception:
        return jsonify({'routines': [], 'total': 0, 'page': 1, 'per_page': 10})


@app.route('/add_plan', methods=['POST'])
@login_required
def add_plan():
    data = request.get_json()
    title = data.get('title')
    date = data.get('date')
    time = data.get('time')
    priority = data.get('priority', 'low')
    if not title or not date:
        return jsonify({'success': False, 'message': 'Missing plan data.'}), 400
    try:
        plans_col.insert_one({
            'user_id': ObjectId(current_user.id),
            'title': title,
            'date': date,
            'time': time,
            'priority': priority,
            'created_at': datetime.datetime.now(),
            'created_at_date': datetime.datetime.now().strftime('%Y-%m-%d')
        })
        return jsonify({'success': True, 'message': 'Plan added successfully.'}), 201
    except Exception:
        return jsonify({'success': False, 'message': 'Database error.'}), 500


@app.route('/finish_plan/<id>', methods=['DELETE'])
@login_required
def finish_plan(id):
    try:
        plan = plans_col.find_one_and_delete({'_id': ObjectId(id), 'user_id': ObjectId(current_user.id)})
        if plan:
            plan['finished_at'] = datetime.datetime.now()
            plans_completed_col.insert_one(plan)
            return jsonify({'success':True, 'message':'Plan marked as finished!'})
        return jsonify({'success':False, 'message':'Plan not found.'})
    except Exception as e:
        return jsonify({'success':False, 'message':str(e)})


@app.route('/edit_plan/<id>', methods=['PUT'])
@login_required
def edit_plan(id):
    data = request.get_json()
    title = data.get('title')
    date = data.get('date')
    time = data.get('time')
    status = data.get('status')
    priority = data.get('priority')
    if not title or not date:
        return jsonify({'success': False, 'message': 'Missing plan data.'}), 400
    update_fields = {
        'plans.$.title': title,
        'plans.$.date': date,
        'plans.$.time': time
    }
    if status:
        update_fields['plans.$.status'] = status
    if priority is not None:
        update_fields['plans.$.priority'] = priority
    try:
        db.users.update_one({'_id': ObjectId(current_user.id), 'plans._id': ObjectId(id)}, {'$set': update_fields})
        return jsonify({'success': True, 'message': 'Plan updated successfully.'}), 200
    except Exception:
        return jsonify({'success': False, 'message': 'Database error.'}), 500


@app.route('/delete_plan/<plan_id>', methods=['DELETE'])
@login_required
def delete_plan(plan_id):
    try:
        db.users.update_one({'_id': ObjectId(current_user.id)}, {'$pull': {'plans': {'_id': ObjectId(plan_id)}}})
        return jsonify({'success': True, 'message': 'Plan deleted successfully.'}), 200
    except Exception:
        return jsonify({'success': False, 'message': 'Database error.'}), 500


@app.route('/api/my_plans')
@login_required
def api_my_plans():
    try:
        user_doc = db.users.find_one({'_id': ObjectId(current_user.id)})
        plans = user_doc.get('plans', [])
        try:
            page = int(request.args.get('page', 1))
            per_page = int(request.args.get('per_page', 10))
        except Exception:
            page = 1; per_page = 10
        start = (page - 1) * per_page
        end = start + per_page
        total = len(plans)
        page_plans = plans[start:end]
        for p in page_plans:
            if isinstance(p.get('_id'), ObjectId):
                p['_id'] = str(p['_id'])
        return jsonify({'plans': page_plans, 'total': total, 'page': page, 'per_page': per_page})
    except Exception:
        return jsonify({'plans': [], 'total': 0, 'page': 1, 'per_page': 10})


@app.route('/api/dashboard_metrics')
@login_required
def api_dashboard_metrics():
    try:
        user_doc = db.users.find_one({'_id': ObjectId(current_user.id)})
    except Exception:
        return jsonify({'success': False, 'message': 'DB error'}), 500

    tasks = user_doc.get('tasks', []) if user_doc else []
    routines = user_doc.get('routines', []) if user_doc else []
    plans = user_doc.get('plans', []) if user_doc else []

    total_tasks = len(tasks)
    total_routines = len(routines)
    total_plans = len(plans)

    completed_tasks = sum(1 for t in tasks if t.get('status') == 'completed')
    pending_tasks = total_tasks - completed_tasks

    completed_routines = sum(1 for r in routines if r.get('status') == 'completed')
    pending_routines = total_routines - completed_routines

    # tasks per day for next 7 days
    today = datetime.date.today()
    tasks_by_day = []
    for i in range(7):
        d = today + datetime.timedelta(days=i)
        ds = d.isoformat()
        count = sum(1 for t in tasks if t.get('deadline_date') == ds)
        tasks_by_day.append({'date': ds, 'count': count})

    return jsonify({
        'success': True,
        'totals': {'tasks': total_tasks, 'routines': total_routines, 'plans': total_plans},
        'status_counts': {'tasks': {'completed': completed_tasks, 'pending': pending_tasks}, 'routines': {'completed': completed_routines, 'pending': pending_routines}},
        'tasks_by_day': tasks_by_day
    })


@app.route('/api/calendar_events')
@login_required
def api_calendar_events():
    try:
        user_doc = db.users.find_one({'_id': ObjectId(current_user.id)})
    except Exception:
        return jsonify({'events': []})

    events = []
    # routines as recurring events (daysOfWeek: every day if not specified)
    routines = user_doc.get('routines', []) if user_doc else []
    for r in routines:
        days = r.get('daysOfWeek', None)
        if days is None:
            days = [0,1,2,3,4,5,6]
        events.append({
            'id': str(r.get('_id')), 'title': f"{r.get('name')} (Routine)",
            'daysOfWeek': days, 'startTime': r.get('start_time'), 'endTime': r.get('end_time'), 'color':'#cc0000'
        })

    # tasks and plans as single events
    tasks = user_doc.get('tasks', []) if user_doc else []
    for t in tasks:
        if not t.get('deadline_date'):
            continue
        start = t['deadline_date']
        if t.get('deadline_time'):
            start = f"{start}T{t.get('deadline_time')}"
        events.append({'id': str(t.get('_id')), 'title': f"{t.get('name')} (Task)", 'start': start, 'allDay': not bool(t.get('deadline_time')), 'color':'#000000'})

    plans = user_doc.get('plans', []) if user_doc else []
    for p in plans:
        if not p.get('date'):
            continue
        start = p['date']
        if p.get('time'):
            start = f"{start}T{p.get('time')}"
        events.append({'id': str(p.get('_id')), 'title': f"{p.get('title')} (Plan)", 'start': start, 'allDay': not bool(p.get('time')), 'color':'#000000'})

    return jsonify({'events': events})

@app.route('/verify_email/<token>')
def verify_email(token):
    # First, try to find a pending registration with this token
    try:
        pending = db.pending_users.find_one({'verification_token': token})
    except Exception as e:
        flash('Database connection error. Please ensure MongoDB is running.')
        return redirect(url_for('register'))

    if pending:
        if pending['token_expiration'] < datetime.datetime.utcnow():
            flash('Verification token has expired. Please register again.')
            try:
                db.pending_users.delete_one({'_id': pending['_id']})
            except Exception:
                pass
            return redirect(url_for('register'))

        # Move pending to users collection as verified
        user_doc = {
            'username': pending['username'],
            'email': pending['email'],
            'password_hash': pending['password_hash'],
            'is_verified': True,
            'verification_token': None,
            'token_expiration': None,
            'routines': [],
            'tasks': [],
            'created_at': datetime.datetime.utcnow()
        }
        try:
            db.users.insert_one(user_doc)
            db.pending_users.delete_one({'_id': pending['_id']})
        except Exception as e:
            flash('Database connection error. Please ensure MongoDB is running.')
            return redirect(url_for('register'))
        flash('Your email has been verified! Registration is complete — you can now log in.')
        return redirect(url_for('login'))

    # If not in pending, fall back to existing users (maybe already created)
    try:
        user = db.users.find_one({'verification_token': token})
    except Exception as e:
        flash('Database connection error. Please ensure MongoDB is running.')
        return redirect(url_for('register'))
    if not user:
        flash('Invalid or expired verification token.')
        return redirect(url_for('register'))

    if user['token_expiration'] < datetime.datetime.utcnow():
        flash('Verification token has expired. Please register again.')
        try:
            db.users.delete_one({'_id': user['_id']})
        except Exception as e:
            pass
        return redirect(url_for('register'))

    try:
        db.users.update_one({'_id': user['_id']}, {'$set': {'is_verified': True, 'verification_token': None, 'token_expiration': None}})
    except Exception as e:
        flash('Database connection error. Please ensure MongoDB is running.')
        return redirect(url_for('register'))
    flash('Your email has been verified! You can now log in.')
    return redirect(url_for('login'))

@app.route('/add_routine', methods=['POST'])
@login_required
def add_routine():
    data = request.get_json()
    title = data.get('title')
    priority = data.get('priority', 'low')

    if not title:
        return jsonify({'success': False, 'message': 'Missing routine title.'}), 400

    try:
        routines_col.insert_one({
            'user_id': ObjectId(current_user.id),
            'title': title,
            'priority': priority,
            'created_at': datetime.datetime.now(),
            'created_at_date': datetime.datetime.now().strftime('%Y-%m-%d')
        })
        return jsonify({'success': True, 'message': 'Routine added successfully.'}), 201
    except Exception as e:
        return jsonify({'success': False, 'message': 'Database connection error.'}), 500

@app.route('/edit_routine/<routine_id>', methods=['PUT'])
@login_required
def edit_routine(routine_id):
    data = request.get_json()
    routine_name = data.get('name')
    start_time = data.get('start_time')
    end_time = data.get('end_time')
    status = data.get('status')

    if not routine_name or not start_time or not end_time:
        return jsonify({'success': False, 'message': 'Missing routine data.'}), 400

    update_fields = {
        'routines.$.name': routine_name,
        'routines.$.start_time': start_time,
        'routines.$.end_time': end_time
    }
    if status:
        update_fields['routines.$.status'] = status

    try:
        db.users.update_one(
            {'_id': ObjectId(current_user.id), 'routines._id': ObjectId(routine_id)},
            {'$set': update_fields}
        )
    except Exception as e:
        return jsonify({'success': False, 'message': 'Database connection error.'}), 500
    return jsonify({'success': True, 'message': 'Routine updated successfully.'}), 200

@app.route('/delete_routine/<routine_id>', methods=['DELETE'])
@login_required
def delete_routine(routine_id):
    try:
        db.users.update_one(
            {'_id': ObjectId(current_user.id)},
            {'$pull': {'routines': {'_id': ObjectId(routine_id)}}}
        )
    except Exception as e:
        return jsonify({'success': False, 'message': 'Database connection error.'}), 500
    return jsonify({'success': True, 'message': 'Routine deleted successfully.'}), 200

@app.route('/finish_routine/<id>', methods=['DELETE'])
@login_required
def finish_routine(id):
    try:
        routine = routines_col.find_one_and_delete({'_id': ObjectId(id), 'user_id': ObjectId(current_user.id)})
        if routine:
            routine['finished_at'] = datetime.datetime.now()
            routines_completed_col.insert_one(routine)
            return jsonify({'success':True, 'message':'Routine marked as finished!'})
        return jsonify({'success':False, 'message':'Routine not found.'})
    except Exception as e:
        return jsonify({'success':False, 'message':str(e)})

@app.route('/add_task', methods=['POST'])
@login_required
def add_task():
    data = request.get_json()
    title = data.get('title')
    priority = data.get('priority', 'low')

    if not title:
        return jsonify({'success': False, 'message': 'Missing task title.'}), 400

    try:
        tasks_col.insert_one({
            'user_id': ObjectId(current_user.id),
            'title': title,
            'priority': priority,
            'created_at': datetime.datetime.now(),
            'created_at_date': datetime.datetime.now().strftime('%Y-%m-%d')
        })
    except Exception as e:
        return jsonify({'success': False, 'message': 'Database connection error.'}), 500
    return jsonify({'success': True, 'message': 'Task added successfully.'}), 201

@app.route('/finish_task/<id>', methods=['DELETE'])
@login_required
def finish_task(id):
    try:
        task = tasks_col.find_one_and_delete({'_id': ObjectId(id), 'user_id': ObjectId(current_user.id)})
        if task:
            task['finished_at'] = datetime.datetime.now()
            tasks_completed_col.insert_one(task)
            return jsonify({'success':True, 'message':'Task marked as finished!'})
        return jsonify({'success':False, 'message':'Task not found.'})
    except Exception as e:
        return jsonify({'success':False, 'message':str(e)})


@app.route('/edit_task/<id>', methods=['PUT'])
@login_required
def edit_task(id):
    data = request.get_json()
    task_name = data.get('name')
    deadline_date = data.get('deadline_date')
    deadline_time = data.get('deadline_time')
    status = data.get('status')
    priority = data.get('priority')

    if not task_name or not deadline_date:
        return jsonify({'success': False, 'message': 'Missing task data.'}), 400

    update_fields = {
        'tasks.$.name': task_name,
        'tasks.$.deadline_date': deadline_date,
        'tasks.$.deadline_time': deadline_time
    }
    if status:
        update_fields['tasks.$.status'] = status
    if priority is not None:
        update_fields['tasks.$.priority'] = priority

    try:
        db.users.update_one(
            {'_id': ObjectId(current_user.id), 'tasks._id': ObjectId(task_id)},
            {'$set': update_fields}
        )
    except Exception as e:
        return jsonify({'success': False, 'message': 'Database connection error.'}), 500
    return jsonify({'success': True, 'message': 'Task updated successfully.'}), 200

@app.route('/delete_task/<task_id>', methods=['DELETE'])
@login_required
def delete_task(task_id):
    try:
        db.users.update_one(
            {'_id': ObjectId(current_user.id)},
            {'$pull': {'tasks': {'_id': ObjectId(task_id)}}}
        )
    except Exception as e:
        return jsonify({'success': False, 'message': 'Database connection error.'}), 500
    return jsonify({'success': True, 'message': 'Task deleted successfully.'}), 200

@app.route('/ai_suggestions', methods=['POST'])
@login_required
def ai_suggestions():
    user_routines = current_user.routines
    user_tasks = current_user.tasks

    # Prepare a prompt for the AI model based on existing routines and tasks
    prompt = "Based on the following routines and tasks, suggest 3 new, similar routines or tasks that would fit a productive daily schedule. Focus on variety and reasonable time allocations. Only provide the suggestions in a comma separated list. \n\nRoutines: "
    for routine in user_routines:
        prompt += f"{routine['name']} from {routine['start_time']} to {routine['end_time']}, "
    
    prompt += "\nTasks: "
    for task in user_tasks:
        prompt += f"{task['name']} by {task['deadline_date']} {task.get('deadline_time', '')}, "

    # Try different models in order of preference
    models_to_try = ['gemini-1.5-flash', 'gemini-1.5-pro', 'gemini-pro']
    
    for model_name in models_to_try:
        try:
            current_model = genai.GenerativeModel(model_name)
            response = current_model.generate_content(prompt)
            suggestions = response.text.strip().split(',')
            return jsonify({'success': True, 'suggestions': suggestions}), 200
        except Exception as e:
            error_msg = str(e)
            print(f"Error with model {model_name}: {e}")
            # If this is the last model to try, return the error
            if model_name == models_to_try[-1]:
                if 'does not work with your current plan' in error_msg or 'api key' in error_msg.lower() or 'Invalid Model' in error_msg:
                    return jsonify({
                        'success': False, 
                        'message': 'Your API key or plan does not support these models. Please: 1) Go to Google Cloud Console, 2) Enable "Generative Language API", 3) Verify your API key has access, 4) Check your billing/quota settings.'
                    }), 500
                return jsonify({'success': False, 'message': f'Error generating suggestions: {error_msg}'}), 500
            # Otherwise, try the next model
            continue
    
    return jsonify({'success': False, 'message': 'Could not initialize any AI model. Please check your GOOGLE_API_KEY configuration.'}), 500



if __name__ == '__main__':
    app.run(debug=True)
