from pydantic import BaseModel, EmailStr

class EmailSchema(BaseModel):
    user_id:str
    post_title: str
    comment: str
    link: str