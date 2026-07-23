from pydantic import BaseModel, EmailStr, Field
from typing import List, Optional
from datetime import datetime

# Media metadata model
class Media(BaseModel):
    media_id: str
    media_type: str  # "image" or "video"
    url: str

# User domain model
class User(BaseModel):
    user_id: str
    username: str
    email: EmailStr
    display_name: Optional[str] = None
    profile_picture_url: Optional[str] = None
    is_celebrity: bool = False
    created_at: datetime = Field(default_factory=datetime.utcnow)

# Post domain model
class Post(BaseModel):
    post_id: str
    author_id: str
    content: str
    media: List[Media] = []
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

# Comment domain model
class Comment(BaseModel):
    comment_id: str
    post_id: str
    user_id: str
    content: str
    created_at: datetime = Field(default_factory=datetime.utcnow)

# API Request/Response Schemas

class UserRegister(BaseModel):
    username: str
    email: EmailStr
    password: str
    display_name: Optional[str] = None
    is_celebrity: bool = False

class UserResponse(BaseModel):
    user_id: str
    username: str
    email: str
    display_name: Optional[str] = None
    profile_picture_url: Optional[str] = None
    is_celebrity: bool = False
    created_at: datetime

class PostCreate(BaseModel):
    content: str
    media: List[Media] = []

class PostUpdate(BaseModel):
    content: Optional[str] = None
    media: Optional[List[Media]] = None

class CommentCreate(BaseModel):
    content: str

class EngagementSummary(BaseModel):
    likes: int = 0
    comments: int = 0
    shares: int = 0

class PostFeedResponse(BaseModel):
    post_id: str
    author_id: str
    content: str
    media: List[Media]
    created_at: datetime
    updated_at: datetime
    engagement_summary: EngagementSummary

class FeedResponse(BaseModel):
    posts: List[PostFeedResponse]
    next_cursor: Optional[str] = None
