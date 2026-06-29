import smtplib
from email.mime.text import MIMEText
import random
import json
import os
import sys

passwords_letters_collection = [
    'a', 'b', 'c', 'd', 'e', 'f', 'g', 'h', 'i', 'j', 'k', 'l', 'm', 'n', 'o', 'p', 'q', 'r', 's', 't', 'u', 'v', 'w', 'x', 'y', 'z',
    'A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'I', 'J', 'K', 'L', 'M', 'N', 'O', 'P', 'Q', 'R', 'S', 'T', 'U', 'V', 'W', 'X', 'Y', 'Z',
    '0', '1', '2', '3', '4', '5', '6', '7', '8', '9',
    '!', '@', '#', '$', '%', '^', '&', '*'
]

subject = 'Today YouTube password'


def _load_secrets():
    if getattr(sys, 'frozen', False):
        base = os.path.dirname(sys.executable)
    else:
        base = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(base, "secrets.json"), encoding="utf-8") as f:
        return json.load(f)


def send():
    password = " ".join(random.sample(passwords_letters_collection, 5))
    try:
        secrets = _load_secrets()
        gmail_user = secrets["gmail_user"]
        app_password = secrets["app_password"]
        to = secrets["recipient"]

        body = f"Password Is: {password}"
        msg = MIMEText(body, 'plain', 'utf-8')
        msg['Subject'] = subject
        msg['From'] = gmail_user
        msg['To'] = to

        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as smtp:
            smtp.login(gmail_user, app_password)
            smtp.send_message(msg)
        print('Email sent successfully')
        return password
    except Exception as e:
        import traceback
        print('Error:', e)
        traceback.print_exc()
        return None
