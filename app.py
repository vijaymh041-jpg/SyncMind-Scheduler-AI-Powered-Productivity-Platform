import os
import random
import string
import smtplib
from email.mime.text import MIMEText
from functools import wraps
from dotenv import load_dotenv
from flask import Flask, render_template, request, jsonify, redirect, url_for, session
from flask_pymongo import PyMongo
from bson.objectid import ObjectId
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
import certifi

# Load environment variables
load_dotenv()

app = Flask(__name__)
app.secret_key = os.urandom(24)

# ==============================================================================
# 1. CONFIGURATION (UPDATED FOR BREVO)
# ==============================================================================
user_uri = os.getenv("MONGO_URI")

# Email Config
mail_server = os.getenv("MAIL_SERVER", "smtp-relay.brevo.com") # Default to Brevo
mail_port = int(os.getenv("MAIL_PORT", 587))
mail_user = os.getenv("MAIL_USERNAME")
mail_pass = os.getenv("MAIL_PASSWORD")

if not user_uri:
    print("CRITICAL ERROR: MONGO_URI is missing from .env file!")
else:
    if ".net/?" in user_uri:
        user_uri = user_uri.replace(".net/?", ".net/RoutineHubDB?")
    elif user_uri.endswith(".net"):
        user_uri = user_uri + "/RoutineHubDB"
    
    app.config["MONGO_URI"] = user_uri
    app.config["MONGO_DBNAME"] = "RoutineHubDB"

try:
    mongo = PyMongo(app, tlsCAFile=certifi.where())
    print("MongoDB Connected Successfully.")
except Exception as e:
    print(f"Init Error: {e}")

def get_start_of_day():
    return datetime.combine(datetime.today(), datetime.min.time())

# ==============================================================================
# AUTHENTICATION DECORATOR & HELPERS
# ==============================================================================
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_email' not in session:
            return redirect(url_for('login_page'))
        return f(*args, **kwargs)
    return decorated_function

# UPDATED EMAIL FUNCTION FOR BREVO
def send_otp_email(to_email, otp):
    # 1. Load Variables
    smtp_server = os.getenv("MAIL_SERVER", "smtp-relay.brevo.com")
    try:
        smtp_port = int(os.getenv("MAIL_PORT", 587))
    except ValueError:
        smtp_port = 587
        
    mail_user = os.getenv("MAIL_USERNAME") 
    mail_pass = os.getenv("MAIL_PASSWORD") 
    mail_sender = os.getenv("MAIL_SENDER") 

    if not mail_user or not mail_pass or not mail_sender:
        return False, "Error: Missing MAIL_USERNAME, MAIL_PASSWORD, or MAIL_SENDER in .env"

    msg = MIMEText(f"Your Verification OTP for Routine Hub is: {otp}")
    msg['Subject'] = "Routine Hub Verification"
    
    # --- THIS IS THE CHANGE ---
    # Formats it as: "Routine Hub <vijaymh041@gmail.com>"
    msg['From'] = f"Routine Hub <{mail_sender}>" 
    # --------------------------
    
    msg['To'] = to_email

    try:
        server = smtplib.SMTP(smtp_server, smtp_port)
        server.starttls()
        server.login(mail_user, mail_pass) 
        server.sendmail(mail_sender, to_email, msg.as_string()) 
        server.quit()
        return True, "Sent"
    except Exception as e:
        return False, str(e)

# ==============================================================================
# AUTH ROUTES (LOGIN / REGISTER / LOGOUT)
# ==============================================================================

@app.route('/login', methods=['GET', 'POST'])
def login_page():
    if request.method == 'POST':
        email = request.json.get('email')
        password = request.json.get('password')
        
        user = mongo.db.USERS.find_one({'email': email})
        if user and check_password_hash(user['password'], password):
            session['user_email'] = email
            session['user_name'] = user['name']
            return jsonify({'msg': 'Login Successful', 'redirect': '/'})
        return jsonify({'msg': 'Invalid Credentials'}), 401
        
    return render_template('login.html')

@app.route('/register', methods=['GET'])
def register_page():
    return render_template('register.html')

@app.route('/send_otp', methods=['POST'])
def send_otp():
    email = request.json.get('email')
    
    # Check if email is already registered
    if mongo.db.USERS.find_one({'email': email}):
        return jsonify({'msg': 'Email already registered'}), 400
    
    otp = str(random.randint(100000, 999999))
    session['otp'] = otp
    session['otp_email'] = email
    
    # Capture success AND the specific error message
    success, error_message = send_otp_email(email, otp)
    
    if success:
        return jsonify({'msg': 'OTP Sent'}), 200
    else:
        # This will show the real error in your browser popup
        return jsonify({'msg': f'EMAIL FAILED: {error_message}'}), 500
@app.route('/verify_register', methods=['POST'])
def verify_register():
    data = request.json
    otp_input = data.get('otp')
    
    if 'otp' not in session or session['otp'] != otp_input:
        return jsonify({'msg': 'Invalid OTP'}), 400
    
    if session['otp_email'] != data.get('email'):
        return jsonify({'msg': 'Email mismatch'}), 400

    pwd = data.get('password')
    # Basic length check
    if len(pwd) < 8: 
        return jsonify({'msg': 'Password too short'}), 400

    hashed_pw = generate_password_hash(pwd)
    
    mongo.db.USERS.insert_one({
        'name': data.get('name'),
        'dob': data.get('dob'),
        'email': data.get('email'),
        'qualification': data.get('qualification'),
        'password': hashed_pw,
        'created_at': datetime.now()
    })
    
    session.pop('otp', None)
    session.pop('otp_email', None)
    return jsonify({'msg': 'Registration Successful'}), 200

@app.route('/guest_login')
def guest_login():
    session['user_email'] = 'guest_' + str(random.randint(1000,9999))
    session['user_name'] = 'Guest User'
    return redirect(url_for('dashboard'))

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login_page'))

# ==============================================================================
# APP ROUTES (PROTECTED)
# ==============================================================================

@app.route('/')
@login_required
def dashboard():
    user = session['user_email']
    try:
        p_tasks = mongo.db.TASKS.count_documents({'user': user})
        p_routines = mongo.db.ROUTINES.count_documents({'user': user, 'status': 'pending'})
        p_plans = mongo.db.PLANS.count_documents({'user': user, 'status': 'pending'})
        total_pending = p_tasks + p_routines + p_plans

        c_tasks = mongo.db.COMPLETED_TASKS.count_documents({'user': user})
        c_routines = mongo.db.Routine_completed.count_documents({'user': user})
        c_plans = mongo.db.Plan_completed.count_documents({'user': user})
        total_completed = c_tasks + c_routines + c_plans

        start_day = get_start_of_day()
        def count_today(col):
            return col.count_documents({'user': user, 'created_at': {'$gte': start_day}})

        t_today = count_today(mongo.db.TASKS) + count_today(mongo.db.COMPLETED_TASKS)
        r_today = count_today(mongo.db.ROUTINES) + count_today(mongo.db.Routine_completed)
        p_today = count_today(mongo.db.PLANS) + count_today(mongo.db.Plan_completed)
        total_created = t_today + r_today + p_today

        tasks = list(mongo.db.TASKS.find({'user': user}).sort('priority', 1).limit(5))
        routines = list(mongo.db.ROUTINES.find({'user': user, 'status': 'pending'}).sort('priority', 1).limit(5))
        plans = list(mongo.db.PLANS.find({'user': user, 'status': 'pending'}).sort('priority', 1).limit(5))
        
        return render_template('dashboard.html', 
                               created_today=total_created,
                               total_completed=total_completed,
                               total_pending=total_pending,
                               tasks=tasks, top_routines=routines, top_plans=plans)
    except Exception as e:
        return f"Database Error: {e}", 500

# FIND THE info_page FUNCTION AND REPLACE IT
@app.route('/info')
@login_required
def info_page():
    # Pass user_name to the template. Default to 'USER' if missing.
    user_name = session.get('user_name', 'USER')
    return render_template('info.html', user_name=user_name)

@app.route('/get_schedule', methods=['POST'])
@login_required
def get_schedule():
    user = session['user_email']
    selected_date = request.json.get('date')
    
    t_active = list(mongo.db.TASKS.find({'user': user, 'deadline_date': selected_date}))
    t_done = list(mongo.db.COMPLETED_TASKS.find({'user': user, 'deadline_date': selected_date}))
    tasks = t_active + t_done

    p_active = list(mongo.db.PLANS.find({'user': user, 'date': selected_date}))
    p_done = list(mongo.db.Plan_completed.find({'user': user, 'date': selected_date}))
    plans = p_active + p_done

    routines = list(mongo.db.ROUTINES.find({'user': user, 'status': 'pending'}))

    for item in tasks + plans + routines: 
        item['_id'] = str(item['_id'])
        
    return jsonify({'tasks': tasks, 'plans': plans, 'routines': routines})

# --- TASKS ---
@app.route('/tasks')
@login_required
def tasks():
    user = session['user_email']
    pending_items = list(mongo.db.TASKS.find({'user': user}))
    completed_items = list(mongo.db.COMPLETED_TASKS.find({'user': user}))
    all_tasks = pending_items + completed_items
    all_tasks.sort(key=lambda x: x.get('created_at', datetime.min), reverse=True)

    return render_template('tasks.html', 
                           tasks=all_tasks,
                           todays_count=mongo.db.TASKS.count_documents({'user': user, 'created_at': {'$gte': get_start_of_day()}}),
                           completed_count=mongo.db.COMPLETED_TASKS.count_documents({'user': user}),
                           pending_count=mongo.db.TASKS.count_documents({'user': user}))

@app.route('/add_task', methods=['POST'])
@login_required
def add_task():
    data = request.json
    mongo.db.TASKS.insert_one({
        'user': session['user_email'],
        'title': data.get('title'), 'description': data.get('description'),
        'priority': data.get('priority'),
        'deadline_date': data.get('date'), 'deadline_time': data.get('time'),
        'status': 'pending', 'created_at': datetime.now()
    })
    return jsonify({'msg': 'Task Added'}), 200

@app.route('/edit_task/<id>', methods=['PUT'])
@login_required
def edit_task(id):
    data = request.json
    mongo.db.TASKS.update_one({'_id': ObjectId(id), 'user': session['user_email']}, {'$set': {
        'title': data.get('title'), 'description': data.get('description'),
        'priority': data.get('priority'),
        'deadline_date': data.get('date'), 'deadline_time': data.get('time')
    }})
    return jsonify({'msg': 'Updated'}), 200

@app.route('/finish_task/<id>', methods=['DELETE'])
@login_required
def finish_task(id):
    item = mongo.db.TASKS.find_one({'_id': ObjectId(id), 'user': session['user_email']})
    if item:
        item['finished_at'] = datetime.now()
        item['status'] = 'finished'
        mongo.db.COMPLETED_TASKS.insert_one(item)
        mongo.db.TASKS.delete_one({'_id': ObjectId(id)})
        return jsonify({'msg': 'Moved'}), 200
    return jsonify({'msg': 'Not Found'}), 404

@app.route('/delete_task/<id>', methods=['DELETE'])
@login_required
def delete_task(id):
    user = session['user_email']
    res = mongo.db.TASKS.delete_one({'_id': ObjectId(id), 'user': user})
    if res.deleted_count == 0:
        mongo.db.COMPLETED_TASKS.delete_one({'_id': ObjectId(id), 'user': user})
    return jsonify({'msg': 'Deleted'}), 200

# --- ROUTINES ---
@app.route('/routines')
@login_required
def routines():
    user = session['user_email']
    pending_items = list(mongo.db.ROUTINES.find({'user': user, 'status': 'pending'}))
    completed_items = list(mongo.db.Routine_completed.find({'user': user}))
    all_routines = pending_items + completed_items
    all_routines.sort(key=lambda x: x.get('created_at', datetime.min), reverse=True)

    return render_template('routines.html', 
                           routines=all_routines,
                           todays_count=mongo.db.ROUTINES.count_documents({'user': user, 'created_at': {'$gte': get_start_of_day()}}),
                           completed_count=mongo.db.Routine_completed.count_documents({'user': user}),
                           pending_count=mongo.db.ROUTINES.count_documents({'user': user, 'status': 'pending'}))

@app.route('/add_routine', methods=['POST'])
@login_required
def add_routine():
    data = request.json
    mongo.db.ROUTINES.insert_one({
        'user': session['user_email'],
        'name': data.get('title'), 'description': data.get('description'),
        'priority': data.get('priority'),
        'start_time': data.get('start_time'), 'end_time': data.get('end_time'),
        'status': 'pending', 'created_at': datetime.now()
    })
    return jsonify({'msg': 'Routine Added'}), 200

@app.route('/edit_routine/<id>', methods=['PUT'])
@login_required
def edit_routine(id):
    data = request.json
    mongo.db.ROUTINES.update_one({'_id': ObjectId(id), 'user': session['user_email']}, {'$set': {
        'name': data.get('title'), 'description': data.get('description'),
        'priority': data.get('priority'),
        'start_time': data.get('start_time'), 'end_time': data.get('end_time')
    }})
    return jsonify({'msg': 'Updated'}), 200

@app.route('/finish_routine/<id>', methods=['DELETE'])
@login_required
def finish_routine(id):
    item = mongo.db.ROUTINES.find_one({'_id': ObjectId(id), 'user': session['user_email']})
    if item:
        item['finished_at'] = datetime.now()
        item['status'] = 'finished'
        mongo.db.Routine_completed.insert_one(item)
        mongo.db.ROUTINES.delete_one({'_id': ObjectId(id)})
        return jsonify({'msg': 'Moved'}), 200
    return jsonify({'msg': 'Not Found'}), 404

@app.route('/delete_routine/<id>', methods=['DELETE'])
@login_required
def delete_routine(id):
    user = session['user_email']
    res = mongo.db.ROUTINES.delete_one({'_id': ObjectId(id), 'user': user})
    if res.deleted_count == 0:
        mongo.db.Routine_completed.delete_one({'_id': ObjectId(id), 'user': user})
    return jsonify({'msg': 'Deleted'}), 200

# --- PLANS ---
@app.route('/plan')
@login_required
def plan():
    user = session['user_email']
    pending_items = list(mongo.db.PLANS.find({'user': user, 'status': 'pending'}))
    completed_items = list(mongo.db.Plan_completed.find({'user': user}))
    all_plans = pending_items + completed_items
    all_plans.sort(key=lambda x: x.get('created_at', datetime.min), reverse=True)

    return render_template('plan.html', 
                           plans=all_plans,
                           todays_count=mongo.db.PLANS.count_documents({'user': user, 'created_at': {'$gte': get_start_of_day()}}),
                           completed_count=mongo.db.Plan_completed.count_documents({'user': user}),
                           pending_count=mongo.db.PLANS.count_documents({'user': user, 'status': 'pending'}))

@app.route('/add_plan', methods=['POST'])
@login_required
def add_plan():
    data = request.json
    mongo.db.PLANS.insert_one({
        'user': session['user_email'],
        'title': data.get('title'), 'description': data.get('description'),
        'priority': data.get('priority'),
        'date': data.get('date'), 'time': data.get('time'),
        'status': 'pending', 'created_at': datetime.now()
    })
    return jsonify({'msg': 'Plan Added'}), 200

@app.route('/edit_plan/<id>', methods=['PUT'])
@login_required
def edit_plan(id):
    data = request.json
    mongo.db.PLANS.update_one({'_id': ObjectId(id), 'user': session['user_email']}, {'$set': {
        'title': data.get('title'), 'description': data.get('description'),
        'priority': data.get('priority'),
        'date': data.get('date'), 'time': data.get('time')
    }})
    return jsonify({'msg': 'Updated'}), 200

@app.route('/finish_plan/<id>', methods=['DELETE'])
@login_required
def finish_plan(id):
    item = mongo.db.PLANS.find_one({'_id': ObjectId(id), 'user': session['user_email']})
    if item:
        item['finished_at'] = datetime.now()
        item['status'] = 'finished'
        mongo.db.Plan_completed.insert_one(item)
        mongo.db.PLANS.delete_one({'_id': ObjectId(id)})
        return jsonify({'msg': 'Moved'}), 200
    return jsonify({'msg': 'Not Found'}), 404

@app.route('/delete_plan/<id>', methods=['DELETE'])
@login_required
def delete_plan(id):
    user = session['user_email']
    res = mongo.db.PLANS.delete_one({'_id': ObjectId(id), 'user': user})
    if res.deleted_count == 0:
        mongo.db.Plan_completed.delete_one({'_id': ObjectId(id), 'user': user})
    return jsonify({'msg': 'Deleted'}), 200

if __name__ == '__main__':
    app.run(debug=True, port=5000)