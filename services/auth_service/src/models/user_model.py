from src.db import mongo
from datetime import datetime

class UserModel:
    @staticmethod
    def find_user_by_email(email):
        return mongo.db.USERS.find_one({'email': email})

    @staticmethod
    def create_user(name, email, hashed_password):
        return mongo.db.USERS.insert_one({
            'name': name,
            'email': email,
            'password': hashed_password,
            'created_at': datetime.now()
        })

    @staticmethod
    def update_password(email, hashed_password):
        return mongo.db.USERS.update_one(
            {'email': email}, 
            {'$set': {'password': hashed_password}}
        )

    @staticmethod
    def store_temp_otp(email, otp, context):
        mongo.db.OTPS.update_one(
            {'email': email, 'context': context},
            {'$set': {'otp': otp, 'created_at': datetime.now()}},
            upsert=True
        )

    @staticmethod
    def verify_and_delete_otp(email, otp, context):
        record = mongo.db.OTPS.find_one({'email': email, 'otp': otp, 'context': context})
        if record:
            mongo.db.OTPS.delete_one({'_id': record['_id']})
            return True
        return False