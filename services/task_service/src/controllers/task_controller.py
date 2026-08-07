from flask import Blueprint, request, jsonify
from src.models.task_model import TaskModel
from src.middleware.auth_middleware import token_required

task_bp = Blueprint('task', __name__)

@task_bp.route('/', methods=['GET'])
@token_required
def get_tasks(current_user_email):
    tasks = TaskModel.get_user_tasks(current_user_email)
    
    # MongoDB ObjectIds must be converted to strings before returning JSON
    for t in tasks:
        t['_id'] = str(t['_id'])
        
    return jsonify({'tasks': tasks}), 200

@task_bp.route('/add', methods=['POST'])
@token_required
def add_task(current_user_email):
    data = request.json
    TaskModel.create_task(current_user_email, data)
    return jsonify({'msg': 'Task Added'}), 201

@task_bp.route('/edit/<id>', methods=['PUT'])
@token_required
def edit_task(current_user_email, id):
    data = request.json
    TaskModel.update_task(id, data)
    return jsonify({'msg': 'Task Updated'}), 200

@task_bp.route('/finish/<id>', methods=['DELETE'])
@token_required
def finish_task(current_user_email, id):
    if TaskModel.finish_task(id):
        return jsonify({'msg': 'Task Finished'}), 200
    return jsonify({'error': 'Task not found'}), 404

@task_bp.route('/delete/<id>', methods=['DELETE'])
@token_required
def delete_task(current_user_email, id):
    TaskModel.delete_task(id)
    return jsonify({'msg': 'Task Deleted'}), 200
# --- ROUTINES ENDPOINTS ---

@task_bp.route('/routines/', methods=['GET'])
@token_required
def get_routines(current_user_email):
    try:
        routines = list(mongo.db.ROUTINES.find({'user': current_user_email}))
        for r in routines:
            r['_id'] = str(r['_id'])
        return jsonify({'routines': routines}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@task_bp.route('/routines/add', methods=['POST'])
@token_required
def add_routine(current_user_email):
    data = request.json
    try:
        mongo.db.ROUTINES.insert_one({
            'user': current_user_email,
            'name': data.get('name'),
            'frequency': data.get('frequency'),
            'time': data.get('time')
        })
        return jsonify({'message': 'Routine added successfully'}), 201
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@task_bp.route('/routines/delete/<routine_id>', methods=['DELETE'])
@token_required
def delete_routine(current_user_email, routine_id):
    from bson.objectid import ObjectId
    try:
        mongo.db.ROUTINES.delete_one({'_id': ObjectId(routine_id), 'user': current_user_email})
        return jsonify({'message': 'Routine deleted'}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# --- PLANS ENDPOINTS ---

@task_bp.route('/plans/', methods=['GET'])
@token_required
def get_plans(current_user_email):
    try:
        plans = list(mongo.db.PLANS.find({'user': current_user_email}))
        for p in plans:
            p['_id'] = str(p['_id'])
        return jsonify({'plans': plans}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@task_bp.route('/plans/add', methods=['POST'])
@token_required
def add_plan(current_user_email):
    data = request.json
    try:
        mongo.db.PLANS.insert_one({
            'user': current_user_email,
            'title': data.get('title'),
            'milestone_date': data.get('milestone_date')
        })
        return jsonify({'message': 'Plan added successfully'}), 201
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@task_bp.route('/plans/delete/<plan_id>', methods=['DELETE'])
@token_required
def delete_plan(current_user_email, plan_id):
    from bson.objectid import ObjectId
    try:
        mongo.db.PLANS.delete_one({'_id': ObjectId(plan_id), 'user': current_user_email})
        return jsonify({'message': 'Plan deleted'}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500