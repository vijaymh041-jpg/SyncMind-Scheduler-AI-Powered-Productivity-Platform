from flask import Flask
from pymongo import MongoClient
import os

app = Flask(__name__)
# Nginx handles CORS globally now, so we do not use CORS(app) here

# Initialize standard PyMongo client without forced TLS/SSL
mongo_uri = os.getenv("MONGO_URI", "mongodb://mongodb:27017/routinehub")
client = MongoClient(mongo_uri)

# Create a wrapper so `from app import mongo; mongo.db` works perfectly
class MongoWrapper:
    def __init__(self):
        self.db = client.get_default_database(default='routinehub')

mongo = MongoWrapper()

# Import and register blueprint AFTER mongo is defined to prevent circular imports
from src.controllers.auth_controller import auth_bp
app.register_blueprint(auth_bp, url_prefix='/api/auth')

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5001))
    app.run(host='0.0.0.0', port=port, debug=True)