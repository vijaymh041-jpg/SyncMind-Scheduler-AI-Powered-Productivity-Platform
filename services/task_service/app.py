from flask import Flask
from flask_cors import CORS
from pymongo import MongoClient
import os

app = Flask(__name__)
CORS(app)

# Initialize standard PyMongo client
mongo_uri = os.getenv("MONGO_URI", "mongodb://mongodb:27017/routinehub")
client = MongoClient(mongo_uri)

# Create a wrapper so `from app import mongo; mongo.db` works perfectly in your controller
class MongoWrapper:
    def __init__(self):
        # Uses the default database from the URI, or falls back to 'routinehub'
        self.db = client.get_default_database(default='routinehub')

mongo = MongoWrapper()

# Import and register blueprint AFTER mongo is defined to prevent circular imports
from src.controllers.task_controller import task_bp
app.register_blueprint(task_bp, url_prefix='/api/tasks')

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5002))
    app.run(host='0.0.0.0', port=port, debug=True)