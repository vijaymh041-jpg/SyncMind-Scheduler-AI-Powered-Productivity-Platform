import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import os
from dotenv import load_dotenv

load_dotenv()

# Brevo SMTP settings
BREVO_SMTP_SERVER = 'smtp-relay.brevo.com'
BREVO_SMTP_PORT = 587
# Use the SMTP login Brevo shows (example: a09aa0001@smtp-brevo.com)
BREVO_SMTP_USERNAME = os.getenv('BREVO_SMTP_LOGIN', os.getenv('SENDER_EMAIL', '777jay7vijay777@gmail.com'))
# Use SMTP key (preferred) or fall back to old variable if needed
BREVO_SMTP_PASSWORD = os.getenv('BREVO_SMTP_KEY', os.getenv('BREVO_API_KEY'))
# Verified/display sender to use in From/envelope
BREVO_SENDER = os.getenv('SENDER_EMAIL', BREVO_SMTP_USERNAME)

def test_send_email():
    to_email = input("Enter your email to send test to: ")
    subject = "Test Email from Routine Hub"
    html_content = "<p>This is a test email to check SMTP setup.</p>"

    msg = MIMEMultipart('alternative')
    msg['Subject'] = subject
    msg['From'] = f"Routine Hub <{BREVO_SENDER}>"
    msg['To'] = to_email

    part = MIMEText(html_content, 'html')
    msg.attach(part)

    try:
        print(f"Connecting to {BREVO_SMTP_SERVER}:{BREVO_SMTP_PORT}")
        server = smtplib.SMTP(BREVO_SMTP_SERVER, BREVO_SMTP_PORT, timeout=10)
        # enable debug output from smtplib (shows SMTP protocol exchange)
        server.set_debuglevel(1)
        server.ehlo()
        server.starttls()
        server.ehlo()

        # Check whether password/env var loaded
        pwd_present = 'YES' if (BREVO_SMTP_PASSWORD and len(BREVO_SMTP_PASSWORD) > 0) else 'NO'
        print(f"Using username (auth): {BREVO_SMTP_USERNAME}")
        print(f"Password present: {pwd_present}")

        try:
            server.login(BREVO_SMTP_USERNAME, BREVO_SMTP_PASSWORD)
            used_username = BREVO_SMTP_USERNAME
        except smtplib.SMTPAuthenticationError as auth_err:
            print(f"Auth with sender email failed: {auth_err}")
            print("Retrying with username 'apikey'...")
            # reconnect and retry with 'apikey' as username
            server.quit()
            server = smtplib.SMTP(BREVO_SMTP_SERVER, BREVO_SMTP_PORT, timeout=10)
            server.set_debuglevel(1)
            server.ehlo()
            server.starttls()
            server.ehlo()
            try:
                server.login('apikey', BREVO_SMTP_PASSWORD)
                used_username = 'apikey'
            except Exception as e:
                raise e

        print(f"Authenticated using username: {used_username}")
        # Use verified sender as the envelope sender
        server.sendmail(BREVO_SENDER, to_email, msg.as_string())
        server.quit()
        print("Email sent successfully")
    except smtplib.SMTPAuthenticationError as e:
        print(f"SMTP Authentication Error: {e}")
    except Exception as e:
        print(f"General Error: {e}")

if __name__ == '__main__':
    test_send_email()