from fastapi import BackgroundTasks, FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr
from app.schema.commentUpdate import EmailSchema
from app.utils.sendmail import send_email

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health_check():
    return {"message": "Service is up and running", "data": None, "error": None}

@app.post("/send/comment-update")
async def send_comment_update(email: EmailSchema, background_tasks: BackgroundTasks, response:Response):
    try:
        send_email(email, background_tasks)
        response.status_code = 200
        return {"message": "Email sent successfully", "data": None, "error": None}
    except Exception as e:
        response.status_code = 500
        return {"message": "Failed to send email", "data": None, "error": str(e)}