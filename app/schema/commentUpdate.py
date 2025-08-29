from pydantic import BaseModel, EmailStr

class EmailSchema(BaseModel):
    email: EmailStr
    user_name: str
    post_title: str
    comment: str
    link: str