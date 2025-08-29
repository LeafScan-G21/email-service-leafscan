import smtplib
import os
from dotenv import load_dotenv
from email.message import EmailMessage
from fastapi import BackgroundTasks
from fastapi_mail import FastMail, MessageSchema, ConnectionConfig, MessageType
from jinja2 import Environment, FileSystemLoader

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


def send_email(data: EmailSchema, background_tasks: BackgroundTasks):
    env = Environment(loader=FileSystemLoader("templates"))
    files = env.list_templates()
    for file in files:
        print("Template found:", file)

    if files is None or len(files) == 0:
        raise FileNotFoundError("No templates found in the 'templates' directory.")
    
    template = env.get_template("comment-update.html")

    # Render template with dynamic values
    html_content = template.render(
        user_name=data.user_name,
        post_title=data.post_title,
        comment=data.comment,
        link=data.link
    )
    message = MessageSchema(
        subject="New Comment on Your Post 🌱",
        recipients=[data.email],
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