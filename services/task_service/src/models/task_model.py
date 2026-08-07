from src.db import mongo
from datetime import datetime
from bson.objectid import ObjectId

class TaskModel:
    @staticmethod
    def get_user_tasks(email):
        return list(mongo.db.TASKS.find({'user': email}))

    @staticmethod
    def create_task(email, data):
        return mongo.db.TASKS.insert_one({
            'user': email,
            'title': data.get('title'),
            'description': data.get('description'),
            'priority': data.get('priority'),
            'deadline_date': data.get('date'),
            'deadline_time': data.get('time'),
            'status': 'pending',
            'created_at': datetime.now()
        })

    @staticmethod
    def update_task(task_id, data):
        return mongo.db.TASKS.update_one(
            {'_id': ObjectId(task_id)},
            {'$set': {
                'title': data.get('title'),
                'description': data.get('description'),
                'priority': data.get('priority'),
                'deadline_date': data.get('date'),
                'deadline_time': data.get('time')
            }}
        )

    @staticmethod
    def finish_task(task_id):
        item = mongo.db.TASKS.find_one({'_id': ObjectId(task_id)})
        if item:
            item['status'] = 'finished'
            mongo.db.COMPLETED_TASKS.insert_one(item)
            mongo.db.TASKS.delete_one({'_id': ObjectId(task_id)})
            return True
        return False

    @staticmethod
    def delete_task(task_id):
        mongo.db.TASKS.delete_one({'_id': ObjectId(task_id)})
        mongo.db.COMPLETED_TASKS.delete_one({'_id': ObjectId(task_id)})