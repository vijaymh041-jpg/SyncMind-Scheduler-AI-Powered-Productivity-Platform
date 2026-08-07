from flask import Flask
import certifi
import dns.resolver
import os
from src.db import mongo
from src.controllers.task_controller import task_bp

dns.resolver.default_resolver = dns.resolver.Resolver(configure=False)
dns.resolver.default_resolver.nameservers = ['8.8.8.8']

def create_app():
    app = Flask(__name__)
    app.config["MONGO_URI"] = os.getenv("MONGO_URI")
    
    try:
        mongo.init_app(app, tlsCAFile=certifi.where())
        print("Task Service: MongoDB Connected.")
    except Exception as e:
        print(f"Init Error: {e}")

    app.register_blueprint(task_bp, url_prefix='/api/tasks')
    return app

if __name__ == '__main__':
    app = create_app()
    app.run(host='0.0.0.0', port=5002)