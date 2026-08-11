from flask import Flask
from pymongo import MongoClient
import os

app = Flask(__name__)
# REMOVED: CORS(app) - Nginx handles this globally now!

# Initialize standard PyMongo client
mongo_uri = os.getenv("MONGO_URI", "mongodb://mongodb:27017/routinehub")
client = MongoClient(mongo_uri)

# Create a wrapper so `from app import mongo; mongo.db` works perfectly
class MongoWrapper:
    def __init__(self):
        self.db = client.get_default_database(default='routinehub')

mongo = MongoWrapper()

# Import and register blueprint AFTER mongo is defined to prevent circular imports
from src.controllers.task_controller import task_bp
app.register_blueprint(task_bp, url_prefix='/api/tasks')

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5002))
    app.run(host='0.0.0.0', port=port, debug=True)