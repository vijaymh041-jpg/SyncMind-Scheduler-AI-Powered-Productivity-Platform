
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

# Google Generative AI
import google.generativeai as genai

load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'a_very_secret_key') # Needed for Flask-Login and session management
app.config['MONGO_URI'] = os.getenv('MONGO_URI', 'mongodb://localhost:27017/routinehub')
mongo = MongoClient(app.config['MONGO_URI'])
db = mongo.get_database('ROUTINEHUB') # Get the database instance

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

# Configure Google Generative AI
genai.configure(api_key=os.getenv('GOOGLE_API_KEY'))

def send_email(to_email, subject, html_content):
    msg = MIMEMultipart('alternative')
    msg['Subject'] = subject
    msg['From'] = f"Routine Hub <{BREVO_SENDER}>"
    msg['To'] = to_email

    part = MIMEText(html_content, 'html')
    msg.attach(part)

    try:
        print(f"Attempting to send email to {to_email} from {BREVO_SMTP_USERNAME}")
        server = smtplib.SMTP(BREVO_SMTP_SERVER, BREVO_SMTP_PORT, timeout=10)
        server.set_debuglevel(1)
        server.ehlo()
        server.starttls()
        server.ehlo()

        pwd_present = 'YES' if (BREVO_SMTP_PASSWORD and len(BREVO_SMTP_PASSWORD) > 0) else 'NO'
        print(f"SMTP auth username: {BREVO_SMTP_USERNAME}")
        print(f"SMTP envelope sender (BREVO_SENDER): {BREVO_SENDER}")
        print(f"SMTP password present: {pwd_present}")

        server.login(BREVO_SMTP_USERNAME, BREVO_SMTP_PASSWORD)
        # Use the verified sender email as the envelope sender
        server.sendmail(BREVO_SENDER, to_email, msg.as_string())
        server.quit()
        print("Email sent successfully")
        return True
    except smtplib.SMTPAuthenticationError as e:
        print(f"SMTP Authentication Error: {e}")
        return False
    except smtplib.SMTPConnectError as e:
        print(f"SMTP Connect Error: {e}")
        return False
    except Exception as e:
        print(f"General Error sending email: {e}")
        import traceback
        traceback.print_exc()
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
    # For now, just render the dashboard template.
    # Later, we will pass user-specific routine and task data.
    return render_template('dashboard.html', user=current_user)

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

        hashed_password = generate_password_hash(password)
        verification_token = str(uuid.uuid4())
        token_expiration = datetime.datetime.utcnow() + datetime.timedelta(hours=24) # 24 hour expiration

        user_data = {
            'username': username,
            'email': email,
            'password_hash': hashed_password,
            'is_verified': False,
            'verification_token': verification_token,
            'token_expiration': token_expiration
        }
        try:
            db.users.insert_one(user_data)
        except Exception as e:
            flash('Database connection error. Please ensure MongoDB is running.')
            return redirect(url_for('register'))

        # Send verification email
        html_content = render_template('email/verify_email.html', username=username, token=verification_token)

        if send_email(email, "Verify Your Routine Hub Account", html_content):
            flash('A verification email has been sent to your email address.')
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

@app.route('/verify_email/<token>')
def verify_email(token):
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
            db.users.delete_one({'_id': user['_id']}) # Optionally delete expired unverified accounts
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
    routine_name = data.get('name')
    start_time = data.get('start_time')
    end_time = data.get('end_time')

    if not routine_name or not start_time or not end_time:
        return jsonify({'success': False, 'message': 'Missing routine data.'}), 400

    new_routine = {
        '_id': ObjectId(),
        'name': routine_name,
        'start_time': start_time,
        'end_time': end_time,
        'type': 'routine',
        'status': 'pending' # Routines are pending by default
    }

    try:
        db.users.update_one(
            {'_id': current_user.id},
            {'$push': {'routines': new_routine}}
        )
    except Exception as e:
        return jsonify({'success': False, 'message': 'Database connection error.'}), 500
    return jsonify({'success': True, 'message': 'Routine added successfully.', 'routine': str(new_routine['_id'])}), 201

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
            {'_id': current_user.id, 'routines._id': ObjectId(routine_id)},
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
            {'_id': current_user.id},
            {'$pull': {'routines': {'_id': ObjectId(routine_id)}}}
        )
    except Exception as e:
        return jsonify({'success': False, 'message': 'Database connection error.'}), 500
    return jsonify({'success': True, 'message': 'Routine deleted successfully.'}), 200

@app.route('/add_task', methods=['POST'])
@login_required
def add_task():
    data = request.get_json()
    task_name = data.get('name')
    deadline_date = data.get('deadline_date')
    deadline_time = data.get('deadline_time')

    if not task_name or not deadline_date:
        return jsonify({'success': False, 'message': 'Missing task data.'}), 400

    new_task = {
        '_id': ObjectId(),
        'name': task_name,
        'deadline_date': deadline_date,
        'deadline_time': deadline_time,
        'type': 'task',
        'status': 'pending'
    }

    try:
        db.users.update_one(
            {'_id': current_user.id},
            {'$push': {'tasks': new_task}}
        )
    except Exception as e:
        return jsonify({'success': False, 'message': 'Database connection error.'}), 500
    return jsonify({'success': True, 'message': 'Task added successfully.', 'task': str(new_task['_id'])}), 201

@app.route('/edit_task/<task_id>', methods=['PUT'])
@login_required
def edit_task(task_id):
    data = request.get_json()
    task_name = data.get('name')
    deadline_date = data.get('deadline_date')
    deadline_time = data.get('deadline_time')
    status = data.get('status')

    if not task_name or not deadline_date:
        return jsonify({'success': False, 'message': 'Missing task data.'}), 400

    update_fields = {
        'tasks.$.name': task_name,
        'tasks.$.deadline_date': deadline_date,
        'tasks.$.deadline_time': deadline_time
    }
    if status:
        update_fields['tasks.$.status'] = status

    try:
        db.users.update_one(
            {'_id': current_user.id, 'tasks._id': ObjectId(task_id)},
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
            {'_id': current_user.id},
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
