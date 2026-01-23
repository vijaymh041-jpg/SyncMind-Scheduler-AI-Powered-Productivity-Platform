import os
from dotenv import load_dotenv
from flask import Flask, render_template, request, jsonify, redirect, url_for
from flask_pymongo import PyMongo
from bson.objectid import ObjectId
from datetime import datetime
import certifi

# Load environment variables
load_dotenv()

app = Flask(__name__)

# ==============================================================================
# 1. FETCH FROM .ENV
# ==============================================================================
user_uri = os.getenv("MONGO_URI")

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
# ROUTES
# ==============================================================================

@app.route('/')
def dashboard():
    if not user_uri: return "Error: Missing MONGO_URI in .env", 500
    try:
        p_tasks = mongo.db.TASKS.count_documents({})
        p_routines = mongo.db.ROUTINES.count_documents({'status': 'pending'})
        p_plans = mongo.db.PLANS.count_documents({'status': 'pending'})
        total_pending = p_tasks + p_routines + p_plans

        c_tasks = mongo.db.COMPLETED_TASKS.count_documents({})
        c_routines = mongo.db.Routine_completed.count_documents({})
        c_plans = mongo.db.Plan_completed.count_documents({})
        total_completed = c_tasks + c_routines + c_plans

        start_day = get_start_of_day()
        def count_today(col, query={}):
            q = query.copy()
            q['created_at'] = {'$gte': start_day}
            return col.count_documents(q)

        t_today = count_today(mongo.db.TASKS) + count_today(mongo.db.COMPLETED_TASKS)
        r_today = count_today(mongo.db.ROUTINES) + count_today(mongo.db.Routine_completed)
        p_today = count_today(mongo.db.PLANS) + count_today(mongo.db.Plan_completed)
        total_created = t_today + r_today + p_today

        tasks = list(mongo.db.TASKS.find().sort('priority', 1).limit(5))
        routines = list(mongo.db.ROUTINES.find({'status': 'pending'}).sort('priority', 1).limit(5))
        plans = list(mongo.db.PLANS.find({'status': 'pending'}).sort('priority', 1).limit(5))
        
        return render_template('dashboard.html', 
                               created_today=total_created,
                               total_completed=total_completed,
                               total_pending=total_pending,
                               tasks=tasks, top_routines=routines, top_plans=plans)
    except Exception as e:
        return f"Database Error: {e}", 500

@app.route('/info')
def info_page():
    return render_template('info.html')

@app.route('/get_schedule', methods=['POST'])
def get_schedule():
    selected_date = request.json.get('date')
    t_active = list(mongo.db.TASKS.find({'deadline_date': selected_date}))
    t_done = list(mongo.db.COMPLETED_TASKS.find({'deadline_date': selected_date}))
    tasks = t_active + t_done

    p_active = list(mongo.db.PLANS.find({'date': selected_date}))
    p_done = list(mongo.db.Plan_completed.find({'date': selected_date}))
    plans = p_active + p_done

    routines = list(mongo.db.ROUTINES.find({'status': 'pending'}))

    for item in tasks + plans + routines: 
        item['_id'] = str(item['_id'])
        
    return jsonify({'tasks': tasks, 'plans': plans, 'routines': routines})

# --- TASKS ---
@app.route('/tasks')
def tasks():
    pending_items = list(mongo.db.TASKS.find())
    completed_items = list(mongo.db.COMPLETED_TASKS.find())
    all_tasks = pending_items + completed_items
    all_tasks.sort(key=lambda x: x.get('created_at', datetime.min), reverse=True)

    return render_template('tasks.html', 
                           tasks=all_tasks,
                           todays_count=mongo.db.TASKS.count_documents({'created_at': {'$gte': get_start_of_day()}}),
                           completed_count=mongo.db.COMPLETED_TASKS.count_documents({}),
                           pending_count=mongo.db.TASKS.count_documents({}))

@app.route('/add_task', methods=['POST'])
def add_task():
    data = request.json
    mongo.db.TASKS.insert_one({
        'title': data.get('title'),
        'description': data.get('description'),
        'priority': data.get('priority'),
        'deadline_date': data.get('date'), 
        'deadline_time': data.get('time'),
        'status': 'pending', 
        'created_at': datetime.now()
    })
    return jsonify({'msg': 'Task Added'}), 200

@app.route('/edit_task/<id>', methods=['PUT'])
def edit_task(id):
    data = request.json
    mongo.db.TASKS.update_one({'_id': ObjectId(id)}, {'$set': {
        'title': data.get('title'),
        'description': data.get('description'),
        'priority': data.get('priority'),
        'deadline_date': data.get('date'),
        'deadline_time': data.get('time')
    }})
    return jsonify({'msg': 'Updated'}), 200

@app.route('/finish_task/<id>', methods=['DELETE'])
def finish_task(id):
    item = mongo.db.TASKS.find_one({'_id': ObjectId(id)})
    if item:
        item['finished_at'] = datetime.now()
        item['status'] = 'finished'
        mongo.db.COMPLETED_TASKS.insert_one(item)
        mongo.db.TASKS.delete_one({'_id': ObjectId(id)})
        return jsonify({'msg': 'Moved'}), 200
    return jsonify({'msg': 'Not Found'}), 404

@app.route('/delete_task/<id>', methods=['DELETE'])
def delete_task(id):
    res = mongo.db.TASKS.delete_one({'_id': ObjectId(id)})
    if res.deleted_count == 0:
        mongo.db.COMPLETED_TASKS.delete_one({'_id': ObjectId(id)})
    return jsonify({'msg': 'Deleted'}), 200

# --- ROUTINES ---
@app.route('/routines')
def routines():
    pending_items = list(mongo.db.ROUTINES.find({'status': 'pending'}))
    completed_items = list(mongo.db.Routine_completed.find())
    all_routines = pending_items + completed_items
    all_routines.sort(key=lambda x: x.get('created_at', datetime.min), reverse=True)

    return render_template('routines.html', 
                           routines=all_routines,
                           todays_count=mongo.db.ROUTINES.count_documents({'created_at': {'$gte': get_start_of_day()}}),
                           completed_count=mongo.db.Routine_completed.count_documents({}),
                           pending_count=mongo.db.ROUTINES.count_documents({'status': 'pending'}))

@app.route('/add_routine', methods=['POST'])
def add_routine():
    data = request.json
    mongo.db.ROUTINES.insert_one({
        'name': data.get('title'),
        'description': data.get('description'),
        'priority': data.get('priority'),
        'start_time': data.get('start_time'), 
        'end_time': data.get('end_time'),
        'status': 'pending', 
        'created_at': datetime.now()
    })
    return jsonify({'msg': 'Routine Added'}), 200

@app.route('/edit_routine/<id>', methods=['PUT'])
def edit_routine(id):
    data = request.json
    mongo.db.ROUTINES.update_one({'_id': ObjectId(id)}, {'$set': {
        'name': data.get('title'),
        'description': data.get('description'),
        'priority': data.get('priority'),
        'start_time': data.get('start_time'),
        'end_time': data.get('end_time')
    }})
    return jsonify({'msg': 'Updated'}), 200

@app.route('/finish_routine/<id>', methods=['DELETE'])
def finish_routine(id):
    item = mongo.db.ROUTINES.find_one({'_id': ObjectId(id)})
    if item:
        item['finished_at'] = datetime.now()
        item['status'] = 'finished'
        mongo.db.Routine_completed.insert_one(item)
        mongo.db.ROUTINES.delete_one({'_id': ObjectId(id)})
        return jsonify({'msg': 'Moved'}), 200
    return jsonify({'msg': 'Not Found'}), 404

@app.route('/delete_routine/<id>', methods=['DELETE'])
def delete_routine(id):
    res = mongo.db.ROUTINES.delete_one({'_id': ObjectId(id)})
    if res.deleted_count == 0:
        mongo.db.Routine_completed.delete_one({'_id': ObjectId(id)})
    return jsonify({'msg': 'Deleted'}), 200

# --- PLANS ---
@app.route('/plan')
def plan():
    pending_items = list(mongo.db.PLANS.find({'status': 'pending'}))
    completed_items = list(mongo.db.Plan_completed.find())
    all_plans = pending_items + completed_items
    all_plans.sort(key=lambda x: x.get('created_at', datetime.min), reverse=True)

    return render_template('plan.html', 
                           plans=all_plans,
                           todays_count=mongo.db.PLANS.count_documents({'created_at': {'$gte': get_start_of_day()}}),
                           completed_count=mongo.db.Plan_completed.count_documents({}),
                           pending_count=mongo.db.PLANS.count_documents({'status': 'pending'}))

@app.route('/add_plan', methods=['POST'])
def add_plan():
    data = request.json
    mongo.db.PLANS.insert_one({
        'title': data.get('title'),
        'description': data.get('description'),
        'priority': data.get('priority'),
        'date': data.get('date'), 
        'time': data.get('time'),
        'status': 'pending', 
        'created_at': datetime.now()
    })
    return jsonify({'msg': 'Plan Added'}), 200

@app.route('/edit_plan/<id>', methods=['PUT'])
def edit_plan(id):
    data = request.json
    mongo.db.PLANS.update_one({'_id': ObjectId(id)}, {'$set': {
        'title': data.get('title'),
        'description': data.get('description'),
        'priority': data.get('priority'),
        'date': data.get('date'),
        'time': data.get('time')
    }})
    return jsonify({'msg': 'Updated'}), 200

@app.route('/finish_plan/<id>', methods=['DELETE'])
def finish_plan(id):
    item = mongo.db.PLANS.find_one({'_id': ObjectId(id)})
    if item:
        item['finished_at'] = datetime.now()
        item['status'] = 'finished'
        mongo.db.Plan_completed.insert_one(item)
        mongo.db.PLANS.delete_one({'_id': ObjectId(id)})
        return jsonify({'msg': 'Moved'}), 200
    return jsonify({'msg': 'Not Found'}), 404

@app.route('/delete_plan/<id>', methods=['DELETE'])
def delete_plan(id):
    res = mongo.db.PLANS.delete_one({'_id': ObjectId(id)})
    if res.deleted_count == 0:
        mongo.db.Plan_completed.delete_one({'_id': ObjectId(id)})
    return jsonify({'msg': 'Deleted'}), 200

@app.route('/logout')
def logout():
    return redirect(url_for('dashboard'))

if __name__ == '__main__':
    app.run(debug=True, port=5000)