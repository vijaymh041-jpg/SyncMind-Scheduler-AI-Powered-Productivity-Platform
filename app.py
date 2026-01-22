from flask import Flask, render_template, request, jsonify, redirect, url_for
from flask_pymongo import PyMongo
from bson.objectid import ObjectId
from datetime import datetime

app = Flask(__name__)

# 1. CONNECT TO MONGODB
# FIX: Changed 'localhost' to '127.0.0.1' to force IPv4 connection
app.config["MONGO_URI"] = "mongodb://127.0.0.1:27017/RoutineHubDB"
mongo = PyMongo(app)

# Helper function to get start of today
def get_start_of_day():
    return datetime.combine(datetime.today(), datetime.min.time())

# --- DASHBOARD ---
@app.route('/')
def dashboard():
    # Counts are based on how many documents are in the ACTIVE collections
    tasks_count = mongo.db.TASKS.count_documents({})
    routines_count = mongo.db.ROUTINES.count_documents({})
    plans_count = mongo.db.PLANS.count_documents({})

    # Fetch top 5 (Active items only)
    tasks = list(mongo.db.TASKS.find().sort('priority', 1).limit(5))
    routines = list(mongo.db.ROUTINES.find().sort('priority', 1).limit(5))
    plans = list(mongo.db.PLANS.find().sort('priority', 1).limit(5))

    return render_template('dashboard.html', 
                           total_tasks=tasks_count, 
                           total_routines=routines_count, 
                           total_plans=plans_count,
                           tasks=tasks, 
                           top_tasks=tasks, 
                           top_routines=routines, 
                           top_plans=plans)

# --- TASKS ---
@app.route('/tasks')
def tasks():
    todays_count = mongo.db.TASKS.count_documents({'created_at': {'$gte': get_start_of_day()}})
    completed_count = mongo.db.COMPLETED_TASKS.count_documents({})
    pending_count = mongo.db.TASKS.count_documents({})
    
    all_tasks = list(mongo.db.TASKS.find())
    
    return render_template('tasks.html', 
                           tasks=all_tasks, 
                           todays_count=todays_count, 
                           completed_count=completed_count, 
                           pending_count=pending_count)

@app.route('/add_task', methods=['POST'])
def add_task():
    data = request.json
    mongo.db.TASKS.insert_one({
        'title': data.get('title'),
        'priority': data.get('priority'),
        'deadline_date': data.get('date'),
        'deadline_time': data.get('time'),
        'created_at': datetime.now()
    })
    return jsonify({'msg': 'Task Added'}), 200

@app.route('/finish_task/<id>', methods=['DELETE'])
def finish_task(id):
    item = mongo.db.TASKS.find_one({'_id': ObjectId(id)})
    if item:
        item['finished_at'] = datetime.now()
        mongo.db.COMPLETED_TASKS.insert_one(item)
        mongo.db.TASKS.delete_one({'_id': ObjectId(id)})
    return jsonify({'msg': 'Moved to Completed'}), 200

@app.route('/delete_task/<id>', methods=['DELETE'])
def delete_task(id):
    mongo.db.TASKS.delete_one({'_id': ObjectId(id)})
    return jsonify({'msg': 'Deleted'}), 200

# --- ROUTINES ---
@app.route('/routines')
def routines():
    todays_count = mongo.db.ROUTINES.count_documents({'created_at': {'$gte': get_start_of_day()}})
    completed_count = mongo.db.COMPLETED_ROUTINES.count_documents({})
    pending_count = mongo.db.ROUTINES.count_documents({})
    all_routines = list(mongo.db.ROUTINES.find())
    
    return render_template('routines.html', 
                           routines=all_routines,
                           todays_count=todays_count, 
                           completed_count=completed_count, 
                           pending_count=pending_count)

@app.route('/add_routine', methods=['POST'])
def add_routine():
    data = request.json
    mongo.db.ROUTINES.insert_one({
        'name': data.get('title'),
        'priority': data.get('priority'),
        'start_time': data.get('start_time'),
        'end_time': data.get('end_time'),
        'created_at': datetime.now()
    })
    return jsonify({'msg': 'Routine Added'}), 200

@app.route('/finish_routine/<id>', methods=['DELETE'])
def finish_routine(id):
    item = mongo.db.ROUTINES.find_one({'_id': ObjectId(id)})
    if item:
        item['finished_at'] = datetime.now()
        mongo.db.COMPLETED_ROUTINES.insert_one(item)
        mongo.db.ROUTINES.delete_one({'_id': ObjectId(id)})
    return jsonify({'msg': 'Moved to Completed'}), 200

@app.route('/delete_routine/<id>', methods=['DELETE'])
def delete_routine(id):
    mongo.db.ROUTINES.delete_one({'_id': ObjectId(id)})
    return jsonify({'msg': 'Deleted'}), 200

# --- PLANS ---
@app.route('/plan')
def plan():
    todays_count = mongo.db.PLANS.count_documents({'created_at': {'$gte': get_start_of_day()}})
    completed_count = mongo.db.COMPLETED_PLANS.count_documents({})
    pending_count = mongo.db.PLANS.count_documents({})
    all_plans = list(mongo.db.PLANS.find())
    
    return render_template('plan.html', 
                           plans=all_plans,
                           todays_count=todays_count, 
                           completed_count=completed_count, 
                           pending_count=pending_count)

@app.route('/add_plan', methods=['POST'])
def add_plan():
    data = request.json
    mongo.db.PLANS.insert_one({
        'title': data.get('title'),
        'priority': data.get('priority'),
        'date': data.get('date'),
        'time': data.get('time'),
        'created_at': datetime.now()
    })
    return jsonify({'msg': 'Plan Added'}), 200

@app.route('/finish_plan/<id>', methods=['DELETE'])
def finish_plan(id):
    item = mongo.db.PLANS.find_one({'_id': ObjectId(id)})
    if item:
        item['finished_at'] = datetime.now()
        mongo.db.COMPLETED_PLANS.insert_one(item)
        mongo.db.PLANS.delete_one({'_id': ObjectId(id)})
    return jsonify({'msg': 'Moved to Completed'}), 200

@app.route('/delete_plan/<id>', methods=['DELETE'])
def delete_plan(id):
    mongo.db.PLANS.delete_one({'_id': ObjectId(id)})
    return jsonify({'msg': 'Deleted'}), 200

@app.route('/logout')
def logout():
    return redirect(url_for('dashboard'))

if __name__ == '__main__':
    app.run(debug=True, port=5000)