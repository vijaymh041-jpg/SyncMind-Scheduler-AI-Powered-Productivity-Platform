from flask import Flask
import certifi
import dns.resolver
import os

# Import mongo from the new db file BEFORE the controller
from src.db import mongo
from src.controllers.auth_controller import auth_bp

# Fix for DNS Timeout
dns.resolver.default_resolver = dns.resolver.Resolver(configure=False)
dns.resolver.default_resolver.nameservers = ['8.8.8.8']

def create_app():
    app = Flask(__name__)
    app.config["MONGO_URI"] = os.getenv("MONGO_URI")
    
    try:
        # Bind the app to the mongo instance here
        mongo.init_app(app, tlsCAFile=certifi.where())
        print("Auth Service: MongoDB Connected.")
    except Exception as e:
        print(f"Init Error: {e}")

    # Register the Controller
    app.register_blueprint(auth_bp, url_prefix='/api/auth')
    return app

if __name__ == '__main__':
    app = create_app()
    app.run(host='0.0.0.0', port=5001)