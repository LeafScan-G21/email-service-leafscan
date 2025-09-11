import smtplib
import os
from dotenv import load_dotenv
from email.message import EmailMessage
from fastapi import BackgroundTasks
from fastapi_mail import FastMail, MessageSchema, ConnectionConfig, MessageType
from jinja2 import Environment, FileSystemLoader
import requests
from app.schema.commentUpdate import EmailSchema




load_dotenv()
conf = ConnectionConfig(
    MAIL_USERNAME=os.getenv("MAIL_USERNAME"),
    MAIL_PASSWORD=os.getenv("MAIL_PASSWORD"),
    MAIL_FROM=os.getenv("MAIL_FROM"),
    MAIL_PORT=int(os.getenv("MAIL_PORT")),
    MAIL_SERVER=os.getenv("MAIL_SERVER"),
    MAIL_STARTTLS=True,  
    MAIL_SSL_TLS=False,   
    USE_CREDENTIALS=True,
)

AUTH_SERVICE_URL = os.getenv("AUTH_SERVICE_URL")


def send_email(data: EmailSchema, background_tasks: BackgroundTasks):
    #print("Preparing to send email...",data)
    env = Environment(loader=FileSystemLoader("templates"))
    files = env.list_templates()

    if files is None or len(files) == 0:
        raise FileNotFoundError("No templates found in the 'templates' directory.")
    
    template = env.get_template("comment-update.html")

    #print("fetching user data from auth service...")
    try:
        user_data = requests.post(f"{AUTH_SERVICE_URL}/get-user", json={"user_id": data.user_id})
        if user_data.status_code != 200:
            raise Exception("Failed to fetch user data from auth service.")
        user_info = user_data.json().get("user", {}).get("user_metadata", {})
        email = user_info.get("email", "")
        name = user_info.get("name", "User")
        #print("Fetched user data:", user_info)
    except Exception as e:
        #print("Error fetching user data:", str(e))
        raise

    html_content = template.render(
        user_name=name, # need to fetch from auth service
        post_title=data.post_title,
        comment=data.comment,
        link=data.link
    )
    message = MessageSchema(
        subject="New Comment on Your Post 🌱",
        recipients=[email], #need to fetch from auth service
        body=html_content,
        subtype=MessageType.html,
        headers={
            "Reply-To": "no-reply@leafscan.com",
            "Auto-Submitted": "auto-generated",
            "X-Auto-Response-Suppress": "All"
        }
    )

    fm = FastMail(conf)
    background_tasks.add_task(fm.send_message, message)

    return {"status": "Email sent successfully"}