from fastapi import BackgroundTasks, FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from app.schema.emails import CommentEmailSchema, PredictionEmailSchema
from app.controllers.email import send_comment_email, send_prediction_email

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
async def send_comment_update(email: CommentEmailSchema, background_tasks: BackgroundTasks, response:Response):
    return await send_comment_email(email, background_tasks)
    
@app.post("/send/prediction-update")
async def send_prediction_update(email: PredictionEmailSchema, background_tasks: BackgroundTasks, response:Response):
    return await send_prediction_email(email, background_tasks)