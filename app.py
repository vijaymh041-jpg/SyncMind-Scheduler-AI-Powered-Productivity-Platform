import os
import random
import smtplib
import json
import requests
import dns.resolver
from email.mime.text import MIMEText
from functools import wraps
from dotenv import load_dotenv
from flask import Flask, render_template, request, jsonify, redirect, url_for, session
from flask_pymongo import PyMongo
from bson.objectid import ObjectId
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
import certifi

# --- FIX FOR DNS TIMEOUT ERROR ---
dns.resolver.default_resolver = dns.resolver.Resolver(configure=False)
dns.resolver.default_resolver.nameservers = ['8.8.8.8']

# Load environment variables
load_dotenv()

app = Flask(__name__)
# Static key ensures you don't get logged out when the server restarts
app.secret_key = 'dev_testing_key_123'

# ==============================================================================
# 1. CONFIGURATION
# ==============================================================================
user_uri = os.getenv("MONGO_URI")

# --- AI CONFIGURATION (DIRECT REST API) ---
GEMINI_API_KEY = os.getenv("GOOGLE_API_KEY")
# USING 1.5-FLASH TO AVOID QUOTA ERRORS
GEMINI_API_URL = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_API_KEY}"

# Email Config
mail_server = os.getenv("MAIL_SERVER", "smtp-relay.brevo.com") 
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

# --- HELPER FUNCTIONS ---
def get_start_of_day():
    return datetime.combine(datetime.today(), datetime.min.time())

def get_today_str():
    return datetime.now().strftime('%Y-%m-%d')

# ==============================================================================
# AI HELPER FUNCTIONS (DIRECT REST API)
# ==============================================================================
def ask_gemini_json(prompt):
    if not GEMINI_API_KEY: return None
    headers = {'Content-Type': 'application/json'}
    payload = { "contents": [{ "parts": [{"text": prompt + " Respond strictly in JSON format. Do not use Markdown blocks."}] }] }
    try:
        response = requests.post(GEMINI_API_URL, headers=headers, json=payload)
        if response.status_code != 200: 
            print(f"AI Error: {response.text}")
            return None
        text = response.json()['candidates'][0]['content']['parts'][0]['text']
        return json.loads(text.replace("```json", "").replace("```", "").strip())
    except Exception as e: 
        print(f"AI JSON Exception: {e}")
        return None

def ask_gemini_text(prompt):
    if not GEMINI_API_KEY: return "AI Configuration Error."
    headers = {'Content-Type': 'application/json'}
    payload = { "contents": [{ "parts": [{"text": prompt}] }] }
    try:
        response = requests.post(GEMINI_API_URL, headers=headers, json=payload)
        if response.status_code == 200:
            return response.json()['candidates'][0]['content']['parts'][0]['text']
        return f"AI Error: {response.text}"
    except Exception as e: return f"Connection Error: {str(e)}"

# ==============================================================================
# AUTH & ROUTES
# ==============================================================================
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_email' not in session:
            return redirect(url_for('login_page'))
        return f(*args, **kwargs)
    return decorated_function

def send_otp_email(to_email, otp):
    smtp_server = os.getenv("MAIL_SERVER", "smtp-relay.brevo.com")
    try: smtp_port = int(os.getenv("MAIL_PORT", 587))
    except: smtp_port = 587
    mail_user = os.getenv("MAIL_USERNAME") 
    mail_pass = os.getenv("MAIL_PASSWORD") 
    mail_sender = os.getenv("MAIL_SENDER") 
    
    if not mail_user or not mail_pass or not mail_sender: return False, "Missing Config"
    
    msg = MIMEText(f"Your OTP: {otp}")
    msg['Subject'] = "Routine Hub Verification"
    msg['From'] = f"Routine Hub <{mail_sender}>"
    msg['To'] = to_email
    
    try:
        server = smtplib.SMTP(smtp_server, smtp_port)
        server.starttls()
        server.login(mail_user, mail_pass)
        server.sendmail(mail_sender, to_email, msg.as_string())
        server.quit()
        return True, "Sent"
    except Exception as e: return False, str(e)

@app.route('/login', methods=['GET', 'POST'])
def login_page():
    if request.method == 'POST':
        if request.is_json:
            data = request.json
            email = data.get('email')
            password = data.get('password')
        else:
            email = request.form.get('email')
            password = request.form.get('password')
        
        user = mongo.db.USERS.find_one({'email': email})
        if user and check_password_hash(user['password'], password):
            session['user_email'] = email
            session['user_name'] = user['name']
            if request.is_json: return jsonify({'msg': 'Login Successful', 'redirect': '/'})
            else: return redirect(url_for('dashboard'))
        
        if request.is_json: return jsonify({'msg': 'Invalid Credentials'}), 401
        else: return render_template('login.html', error="Invalid Credentials")
    return render_template('login.html')

@app.route('/register', methods=['GET'])
def register_page(): return render_template('register.html')

@app.route('/send_otp', methods=['POST'])
def send_otp():
    data = request.json
    if mongo.db.USERS.find_one({'email': data['email']}): return jsonify({'msg': 'Email registered'}), 400
    otp = str(random.randint(100000, 999999))
    session['otp'] = otp; session['otp_email'] = data['email']
    success, err = send_otp_email(data['email'], otp)
    return jsonify({'msg': 'OTP Sent' if success else f'Error: {err}'}), 200 if success else 500

@app.route('/verify_register', methods=['POST'])
def verify_register():
    data = request.json
    if session.get('otp') != data.get('otp'): return jsonify({'msg': 'Invalid OTP'}), 400
    hashed_pw = generate_password_hash(data['password'])
    mongo.db.USERS.insert_one({
        'name': data['name'], 
        'email': data['email'], 
        'password': hashed_pw, 
        'created_at': datetime.now()
    })
    session.pop('otp', None)
    return jsonify({'msg': 'Registered'}), 200

@app.route('/guest_login')
def guest_login(): 
    session['user_email'] = 'guest'
    session['user_name'] = 'Guest'
    return redirect(url_for('dashboard'))

@app.route('/logout')
def logout(): session.clear(); return redirect(url_for('login_page'))

# --- MAIN PAGES ---

@app.route('/')
@login_required
def dashboard():
    user = session['user_email']
    tasks = list(mongo.db.TASKS.find({'user': user}).sort('priority', 1).limit(3))
    routines = list(mongo.db.ROUTINES.find({'user': user}).sort('start_time', 1).limit(3))
    plans = list(mongo.db.PLANS.find({'user': user}).sort('date', 1).limit(3))
    
    p_cnt = mongo.db.TASKS.count_documents({'user': user, 'status': 'pending'})
    c_cnt = mongo.db.COMPLETED_TASKS.count_documents({'user': user}) + mongo.db.Routine_completed.count_documents({'user': user})
    c_today = mongo.db.TASKS.count_documents({'user': user, 'created_at': {'$gte': get_start_of_day()}})
    
    return render_template('dashboard.html', tasks=tasks, top_routines=routines, top_plans=plans, 
                           total_pending=p_cnt, total_completed=c_cnt, created_today=c_today)

@app.route('/info')
@login_required
def info_page():
    return render_template('info.html', user_name=session.get('user_name'))

@app.route('/chat')
@login_required
def chat_page():
    return render_template('chat.html', user_name=session.get('user_name'))

@app.route('/tasks')
@login_required
def tasks():
    user = session['user_email']
    today = get_today_str()
    pending = list(mongo.db.TASKS.find({'user': user, 'deadline_date': {'$gte': today}}))
    completed = list(mongo.db.COMPLETED_TASKS.find({'user': user, 'deadline_date': {'$gte': today}}))
    pending.sort(key=lambda x: x.get('deadline_time', '00:00'))
    completed.sort(key=lambda x: x.get('deadline_time', '00:00'))
    return render_template('tasks.html', tasks=pending+completed, todays_count=len(pending)+len(completed), completed_count=len(completed), pending_count=len(pending))

@app.route('/routines')
@login_required
def routines():
    user = session['user_email']
    routines = list(mongo.db.ROUTINES.find({'user': user}))
    for r in routines:
        if 'priority' not in r: r['priority'] = 'Medium'
    return render_template('routines.html', routines=routines, todays_count=len(routines), completed_count=0, pending_count=len(routines))

@app.route('/plan')
@login_required
def plan():
    user = session['user_email']
    plans = list(mongo.db.PLANS.find({'user': user, 'status': 'pending'}))
    return render_template('plan.html', plans=plans, todays_count=len(plans), completed_count=0, pending_count=len(plans))

# --- API ENDPOINTS (DATA & AI) ---

@app.route('/api/my_plans')
@login_required
def my_plans():
    # Serves all events for Calendar Dots (Includes Pending AND Completed tasks)
    user = session['user_email']
    events = []
    
    # 1. Plans
    plans = list(mongo.db.PLANS.find({'user': user}))
    for p in plans:
        if p.get('date'):
            events.append({'title': p['title'], 'start': p['date'], 'color': '#2196f3'}) # Blue
        
    # 2. Pending Tasks
    pending_tasks = list(mongo.db.TASKS.find({'user': user}))
    for t in pending_tasks:
        d_date = t.get('deadline_date') or t.get('date')
        if d_date:
            events.append({'title': t['title'], 'start': d_date, 'color': '#d32f2f'}) # Red
            
    # 3. Completed Tasks (FIX: Now included in Calendar)
    completed_tasks = list(mongo.db.COMPLETED_TASKS.find({'user': user}))
    for t in completed_tasks:
        d_date = t.get('deadline_date') or t.get('date')
        if d_date:
            events.append({'title': t['title'] + ' (✓)', 'start': d_date, 'color': 'green'}) # Green for done
        
    return jsonify({'plans': events})

@app.route('/api/day_details')
@login_required
def day_details():
    # Returns details for a specific clicked date
    user = session['user_email']
    date_str = request.args.get('date')
    
    # SEARCH USING BOTH FIELD NAMES ($or query) to handle legacy data
    query = {
        'user': user, 
        '$or': [{'deadline_date': date_str}, {'date': date_str}]
    }
    
    pending_tasks = list(mongo.db.TASKS.find(query))
    completed_tasks = list(mongo.db.COMPLETED_TASKS.find(query))
    
    all_tasks = pending_tasks + completed_tasks
    for t in all_tasks: t['_id'] = str(t['_id'])
    
    plans = list(mongo.db.PLANS.find({'user': user, 'date': date_str}))
    for p in plans: p['_id'] = str(p['_id'])
    
    routines = list(mongo.db.ROUTINES.find({'user': user}))
    for r in routines: r['_id'] = str(r['_id'])
    
    return jsonify({'tasks': all_tasks, 'plans': plans, 'routines': routines})

@app.route('/api/ai_chat', methods=['POST'])
@login_required
def ai_chat():
    user_query = request.json.get('query')
    user = session['user_email']
    tasks = list(mongo.db.TASKS.find({'user': user}, {'_id': 0, 'title': 1, 'deadline_date': 1}))
    routines = list(mongo.db.ROUTINES.find({'user': user}, {'_id': 0, 'name': 1, 'start_time': 1}))
    plans = list(mongo.db.PLANS.find({'user': user}, {'_id': 0, 'title': 1, 'date': 1}))
    
    prompt = f"User Data: Tasks={tasks}, Routines={routines}, Plans={plans}. Question: {user_query}. Answer simply."
    reply = ask_gemini_text(prompt)
    return jsonify({'reply': reply})

@app.route('/api/ai_insight', methods=['POST'])
@login_required
def ai_insight():
    data = ask_gemini_json(f"User stats: {request.json}. Give 1 short motivational sentence.")
    return jsonify({'message': data.get('message', 'Keep pushing!') if data else 'Stay focused!'})

@app.route('/api/ai_parse', methods=['POST'])
@login_required
def ai_parse():
    text = request.json.get('text')
    today = get_today_str()
    prompt = f"""
    Parse this task: "{text}". Today is {today}.
    Return strictly JSON: {{ "title": "...", "description": "...", "priority": "High/Medium/Low", "date": "YYYY-MM-DD", "time": "HH:MM" }}
    """
    data = ask_gemini_json(prompt)
    if data: return jsonify(data)
    return jsonify({'error': 'AI Parse Failed'}), 500

@app.route('/api/ai_routine', methods=['POST'])
@login_required
def ai_routine():
    text = request.json.get('text')
    prompt = f"""
    Create a routine for: "{text}".
    Return strictly JSON: {{ "title": "...", "description": "...", "priority": "High/Medium/Low", "start_time": "HH:MM", "end_time": "HH:MM" }}
    """
    data = ask_gemini_json(prompt)
    if data: return jsonify(data)
    return jsonify({'error': 'AI Parse Failed'}), 500

# --- CRUD ENDPOINTS ---

@app.route('/add_task', methods=['POST'])
@login_required
def add_task():
    # FIX: Explicitly map 'date' from frontend to 'deadline_date'
    data = request.json
    mongo.db.TASKS.insert_one({
        'user': session['user_email'], 
        'title': data.get('title'), 
        'description': data.get('description'), 
        'priority': data.get('priority'), 
        'deadline_date': data.get('date'),  # Explicitly save as deadline_date
        'deadline_time': data.get('time'),
        'status': 'pending', 
        'created_at': datetime.now()
    })
    return jsonify({'msg': 'Added'})

@app.route('/edit_task/<id>', methods=['PUT'])
@login_required
def edit_task(id): 
    # FIX: Explicitly map fields for update
    data = request.json
    update_data = {
        'title': data.get('title'),
        'description': data.get('description'),
        'priority': data.get('priority'),
        'deadline_date': data.get('date'), 
        'deadline_time': data.get('time')
    }
    mongo.db.TASKS.update_one({'_id': ObjectId(id)}, {'$set': update_data})
    return jsonify({'msg': 'Updated'})

@app.route('/finish_task/<id>', methods=['DELETE'])
@login_required
def finish_task(id):
    item = mongo.db.TASKS.find_one({'_id': ObjectId(id)})
    if item:
        item['status'] = 'finished'; mongo.db.COMPLETED_TASKS.insert_one(item); mongo.db.TASKS.delete_one({'_id': ObjectId(id)})
    return jsonify({'msg': 'Finished'})

@app.route('/delete_task/<id>', methods=['DELETE'])
@login_required
def delete_task(id): 
    mongo.db.TASKS.delete_one({'_id': ObjectId(id)})
    mongo.db.COMPLETED_TASKS.delete_one({'_id': ObjectId(id)})
    return jsonify({'msg': 'Deleted'})

@app.route('/add_routine', methods=['POST'])
@login_required
def add_routine(): 
    mongo.db.ROUTINES.insert_one({**request.json, 'user': session['user_email'], 'status': 'pending'})
    return jsonify({'msg': 'Added'})

@app.route('/edit_routine/<id>', methods=['PUT'])
@login_required
def edit_routine(id): 
    mongo.db.ROUTINES.update_one({'_id': ObjectId(id)}, {'$set': request.json})
    return jsonify({'msg': 'Updated'})

@app.route('/finish_routine/<id>', methods=['POST'])
@login_required
def finish_routine(id): 
    mongo.db.ROUTINES.update_one({'_id': ObjectId(id)}, {'$set': {'status': 'finished', 'last_completed_date': get_today_str()}})
    return jsonify({'msg': 'Finished'})

@app.route('/delete_routine/<id>', methods=['DELETE'])
@login_required
def delete_routine(id): 
    mongo.db.ROUTINES.delete_one({'_id': ObjectId(id)})
    return jsonify({'msg': 'Deleted'})

@app.route('/add_plan', methods=['POST'])
@login_required
def add_plan(): 
    mongo.db.PLANS.insert_one({**request.json, 'user': session['user_email'], 'status': 'pending'})
    return jsonify({'msg': 'Added'})

@app.route('/edit_plan/<id>', methods=['PUT'])
@login_required
def edit_plan(id): 
    mongo.db.PLANS.update_one({'_id': ObjectId(id)}, {'$set': request.json})
    return jsonify({'msg': 'Updated'})

@app.route('/finish_plan/<id>', methods=['DELETE'])
@login_required
def finish_plan(id):
    item = mongo.db.PLANS.find_one({'_id': ObjectId(id)})
    if item: 
        item['status'] = 'finished'
        mongo.db.Plan_completed.insert_one(item)
        mongo.db.PLANS.delete_one({'_id': ObjectId(id)})
    return jsonify({'msg': 'Finished'})

@app.route('/delete_plan/<id>', methods=['DELETE'])
@login_required
def delete_plan(id): 
    mongo.db.PLANS.delete_one({'_id': ObjectId(id)})
    mongo.db.Plan_completed.delete_one({'_id': ObjectId(id)})
    return jsonify({'msg': 'Deleted'})

@app.route('/email_setup')
@login_required
def email_setup(): return render_template('email_setup.html')

if __name__ == '__main__':
    app.run(debug=True, port=5000)