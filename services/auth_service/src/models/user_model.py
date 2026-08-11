class UserModel:
    @staticmethod
    def get_db():
        from app import mongo
        return mongo.db

    @staticmethod
    def find_user_by_email(email):
        return UserModel.get_db().USERS.find_one({'email': email})

    @staticmethod
    def create_user(user_data):
        return UserModel.get_db().USERS.insert_one(user_data)