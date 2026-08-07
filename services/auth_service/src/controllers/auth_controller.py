from flask import Blueprint, request, jsonify
from src.models.user_model import UserModel
from src.services.auth_service_logic import AuthServiceLogic

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/login', methods=['POST'])
def login():
    data = request.json
    email = data.get('email')
    password = data.get('password')

    user = UserModel.find_user_by_email(email)
    if user and AuthServiceLogic.check_password(user['password'], password):
        token = AuthServiceLogic.generate_jwt(email, user['name'])
        return jsonify({'msg': 'Login Successful', 'token': token}), 200
    
    return jsonify({'error': 'Invalid Credentials'}), 401

@auth_bp.route('/send_otp', methods=['POST'])
def send_otp():
    data = request.json
    email = data.get('email')
    
    if UserModel.find_user_by_email(email):
        return jsonify({'error': 'Email already registered'}), 400
        
    otp = AuthServiceLogic.generate_otp()
    UserModel.store_temp_otp(email, otp, 'register')
    
    success, err = AuthServiceLogic.send_otp_email(email, otp)
    if success:
        return jsonify({'msg': 'OTP Sent'}), 200
    return jsonify({'error': err}), 500

@auth_bp.route('/verify_register', methods=['POST'])
def verify_register():
    data = request.json
    email = data.get('email')
    
    if UserModel.verify_and_delete_otp(email, data.get('otp'), 'register'):
        hashed_pw = AuthServiceLogic.hash_password(data.get('password'))
        UserModel.create_user(data.get('name'), email, hashed_pw)
        return jsonify({'msg': 'Registered successfully'}), 201
        
    return jsonify({'error': 'Invalid OTP'}), 400   