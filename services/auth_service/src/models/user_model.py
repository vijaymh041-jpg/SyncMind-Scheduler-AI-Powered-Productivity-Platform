import datetime

class UserModel:
    @staticmethod
    def get_db():
        from app import mongo
        return mongo.db

    @staticmethod
    def find_user_by_email(email):
        return UserModel.get_db().USERS.find_one({'email': email})

    @staticmethod
    def create_user(name, email, password):
        # Package the three arguments into a single database record
        user_data = {
            'name': name,
            'email': email,
            'password': password,
            'createdAt': datetime.datetime.utcnow()
        }
        return UserModel.get_db().USERS.insert_one(user_data)
    @staticmethod
    def store_temp_otp(email, otp, purpose='register'):
        UserModel.get_db().OTPS.update_one(
            {'email': email, 'purpose': purpose},
            {'$set': {'otp': str(otp), 'createdAt': datetime.datetime.utcnow()}},
            upsert=True
        )

    @staticmethod
    def verify_and_delete_otp(email, otp, purpose='register'):
        # 1. Check if the exact OTP exists for this email
        record = UserModel.get_db().OTPS.find_one({'email': email, 'otp': str(otp), 'purpose': purpose})
        
        # 2. If it is valid, delete it so it cannot be reused, and return True
        if record:
            UserModel.get_db().OTPS.delete_many({'email': email, 'purpose': purpose})
            return True
            
        # 3. If it doesn't match, return False
        return False