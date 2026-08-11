from flask import Blueprint, request, jsonify
from functools import wraps
import jwt
import os
from bson.objectid import ObjectId

task_bp = Blueprint('task_bp', __name__)
JWT_SECRET = os.getenv('JWT_SECRET', 'super-secret-key')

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
    get_db().TASKS.insert_one({
        'user': current_user_email,
        'title': data.get('title'),
        'priority': data.get('priority'),
        'deadline_date': data.get('date'),
        'deadline_time': data.get('time'),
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
    get_db().ROUTINES.insert_one({
        'user': current_user_email,
        'name': data.get('name'),
        'frequency': data.get('frequency'),
        'time': data.get('time'),
        'note': data.get('note', ''),
        'completed': False
    })
    return jsonify({'message': 'Routine added'}), 201

@task_bp.route('/routines/delete/<routine_id>', methods=['DELETE'])
@token_required
def delete_routine(current_user_email, routine_id):
    get_db().ROUTINES.delete_one({'_id': ObjectId(routine_id), 'user': current_user_email})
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