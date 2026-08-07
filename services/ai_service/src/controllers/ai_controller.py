from flask import Blueprint, request, jsonify
import requests
import json
import os
from src.db import mongo
from src.middleware.auth_middleware import token_required

ai_bp = Blueprint('ai', __name__)
GEMINI_API_URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"

def ask_gemini_json(prompt):
    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key: return None
    headers = {'Content-Type': 'application/json'}
    payload = { "contents": [{ "parts": [{"text": prompt + " Respond strictly in JSON format. Do not use Markdown blocks."}] }] }
    try:
        response = requests.post(f"{GEMINI_API_URL}?key={api_key}", headers=headers, json=payload)
        if response.status_code != 200: return None
        text = response.json()['candidates'][0]['content']['parts'][0]['text']
        return json.loads(text.replace("```json", "").replace("```", "").strip())
    except Exception as e:
        print(f"AI Error: {e}")
        return None

def ask_gemini_text(prompt):
    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key: return "AI Error: Configuration missing."
    headers = {'Content-Type': 'application/json'}
    payload = { "contents": [{ "parts": [{"text": prompt}] }] }
    try:
        response = requests.post(f"{GEMINI_API_URL}?key={api_key}", headers=headers, json=payload)
        if response.status_code == 200:
            return response.json()['candidates'][0]['content']['parts'][0]['text']
        return f"AI Error: {response.text}"
    except Exception as e: 
        return f"AI Connection Error: {str(e)}"

@ai_bp.route('/chat', methods=['POST'])
@token_required
def ai_chat(current_user_email):
    user_query = request.json.get('query')
    tasks = list(mongo.db.TASKS.find({'user': current_user_email}, {'_id': 0, 'title': 1, 'deadline_date': 1}))
    routines = list(mongo.db.ROUTINES.find({'user': current_user_email}, {'_id': 0, 'name': 1, 'start_time': 1}))
    
    prompt = f"User Data: Tasks={tasks}, Routines={routines}. Question: {user_query}. Answer simply."
    reply = ask_gemini_text(prompt)
    return jsonify({'reply': reply})

@ai_bp.route('/parse', methods=['POST'])
@token_required
def ai_parse(current_user_email):
    text = request.json.get('text')
    prompt = f"""
    Parse this task: "{text}".
    Return strictly JSON: {{ "title": "...", "description": "...", "priority": "High/Medium/Low", "date": "YYYY-MM-DD", "time": "HH:MM" }}
    """
    data = ask_gemini_json(prompt)
    if data: return jsonify(data)
    return jsonify({'error': 'AI Parse Failed'}), 500