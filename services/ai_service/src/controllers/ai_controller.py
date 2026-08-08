from flask import Blueprint, request, jsonify
from functools import wraps
import jwt
import os
import google.generativeai as genai

ai_bp = Blueprint('ai_bp', __name__)

JWT_SECRET = os.getenv('JWT_SECRET', 'super-secret-key')
GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')

if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)
    model = genai.GenerativeModel('gemini-pro')
else:
    model = None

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

@ai_bp.route('/chat', methods=['POST'])
@token_required
def chat(current_user_email):
    if not model:
        return jsonify({'error': 'Gemini API key is missing from .env configuration.'}), 500
        
    data = request.json
    user_query = data.get('query')
    
    if not user_query:
        return jsonify({'error': 'Query is required'}), 400

    try:
        db = get_db()
        tasks = list(db.TASKS.find({'user': current_user_email}, {'_id': 0, 'user': 0}))
        routines = list(db.ROUTINES.find({'user': current_user_email}, {'_id': 0, 'user': 0}))
        plans = list(db.PLANS.find({'user': current_user_email}, {'_id': 0, 'user': 0}))
        
        db_context = "--- USER DATABASE CONTEXT ---\n"
        
        db_context += "TASKS:\n"
        for t in tasks:
            status = "Completed" if t.get('completed') else "Pending"
            db_context += f"- {t.get('title')} (Priority: {t.get('priority')}, Due: {t.get('deadline_date')} at {t.get('deadline_time')}) [{status}]\n"
            
        db_context += "\nROUTINES:\n"
        for r in routines:
            status = "Completed" if r.get('completed') else "Pending"
            db_context += f"- {r.get('name')} (Frequency: {r.get('frequency')}, Time: {r.get('time')}) [{status}]\n"
            
        db_context += "\nPLANS:\n"
        for p in plans:
            status = "Completed" if p.get('completed') else "Pending"
            db_context += f"- {p.get('title')} (Target: {p.get('milestone_date')}) [{status}]\n"
            
        system_prompt = (
            "You are SyncMind, an elite AI productivity assistant. "
            "You have direct access to the user's schedule (provided below). "
            "When answering their query, use their database context to give highly specific, actionable advice. "
            "Do not invent tasks that are not in their database. Keep your answers concise, professional, and neatly formatted.\n\n"
        )
        
        full_prompt = f"{system_prompt}{db_context}\n\nUSER QUERY: {user_query}"
        
        response = model.generate_content(full_prompt)
        
        return jsonify({'reply': response.text}), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500