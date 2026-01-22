import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import os
from dotenv import load_dotenv

load_dotenv()

# Brevo SMTP settings
BREVO_SMTP_SERVER = 'smtp-relay.brevo.com'
BREVO_SMTP_PORT = 587
BREVO_SMTP_USERNAME = os.getenv('SENDER_EMAIL', '777jay7vijay777@gmail.com')
BREVO_SMTP_PASSWORD = os.getenv('BREVO_API_KEY')

def test_send_email():
    to_email = input("Enter your email to send test to: ")
    subject = "Test Email from Routine Hub"
    html_content = "<p>This is a test email to check SMTP setup.</p>"

    msg = MIMEMultipart('alternative')
    msg['Subject'] = subject
    msg['From'] = BREVO_SMTP_USERNAME
    msg['To'] = to_email

    part = MIMEText(html_content, 'html')
    msg.attach(part)

    try:
        print(f"Connecting to {BREVO_SMTP_SERVER}:{BREVO_SMTP_PORT}")
        server = smtplib.SMTP(BREVO_SMTP_SERVER, BREVO_SMTP_PORT)
        server.starttls()
        print("Starting TLS...")
        server.login(BREVO_SMTP_USERNAME, BREVO_SMTP_PASSWORD)
        print("Logged in successfully")
        server.sendmail(BREVO_SMTP_USERNAME, to_email, msg.as_string())
        print("Email sent successfully!")
        server.quit()
    except smtplib.SMTPAuthenticationError as e:
        print(f"Authentication Error: {e}")
    except smtplib.SMTPConnectError as e:
        print(f"Connection Error: {e}")
    except Exception as e:
        print(f"Other Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == '__main__':
    test_send_email()