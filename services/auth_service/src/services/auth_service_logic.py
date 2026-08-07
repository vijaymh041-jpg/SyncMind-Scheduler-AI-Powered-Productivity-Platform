import os
import jwt
import smtplib
import random
from datetime import datetime, timedelta
from email.mime.text import MIMEText
from werkzeug.security import generate_password_hash, check_password_hash

class AuthServiceLogic:
    @staticmethod
    def generate_jwt(email, name):
        secret = os.getenv('JWT_SECRET')
        payload = {
            'email': email,
            'name': name,
            'exp': datetime.utcnow() + timedelta(days=1)
        }
        return jwt.encode(payload, secret, algorithm='HS256')

    @staticmethod
    def hash_password(password):
        return generate_password_hash(password)

    @staticmethod
    def check_password(hashed, plain):
        return check_password_hash(hashed, plain)

    @staticmethod
    def generate_otp():
        return str(random.randint(100000, 999999))

    @staticmethod
    def send_otp_email(to_email, otp):
        smtp_server = os.getenv("MAIL_SERVER")
        smtp_port = int(os.getenv("MAIL_PORT", 587))
        mail_user = os.getenv("MAIL_USERNAME")
        mail_pass = os.getenv("MAIL_PASSWORD")
        mail_sender = os.getenv("MAIL_SENDER")

        msg = MIMEText(f"Your OTP: {otp}")
        msg['Subject'] = "Routine Hub Verification"
        msg['From'] = f"Routine Hub <{mail_sender}>"
        msg['To'] = to_email

        try:
            server = smtplib.SMTP(smtp_server, smtp_port)
            server.starttls()
            server.login(mail_user, mail_pass)
            server.sendmail(mail_sender, to_email, msg.as_string())
            server.quit()
            return True, "Sent"
        except Exception as e:
            return False, str(e)