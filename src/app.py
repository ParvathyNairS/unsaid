from fastapi import FastAPI, HTTPException, Header, Query, status
from typing import List, Optional
from src.models import (
    UserRegister, UserResponse, PostCreate, PostUpdate, Post,
    CommentCreate, Comment, FeedResponse, PostFeedResponse, EngagementSummary
)
from src.services.user_service import UserService
from src.services.post_service import PostService
from src.services.feed_service import FeedService
from src.services.engagement_service import EngagementService
from src.services.search_service import SearchService

app = FastAPI(
    title="UnsaidTalks News Feed System API",
    description="High-performance backend API simulating a highly scalable News Feed System using a Hybrid push/pull model.",
    version="1.0.0"
)

# Helper dependency-like validation for authenticated user ID
def get_authenticated_user(x_user_id: Optional[str] = Header(None, alias="X-User-Id")):
    if not x_user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing 'X-User-Id' header for authentication simulation."
        )
    try:
        UserService.get_user(x_user_id)
    except KeyError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated user not found."
        )
    return x_user_id

# --- User Management ---

@app.post("/api/v1/users/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(reg: UserRegister):
    try:
        user = UserService.register_user(reg)
        return user
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@app.get("/api/v1/users/{user_id}", response_model=UserResponse)
def get_profile(user_id: str):
    try:
        return UserService.get_user(user_id)
    except KeyError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

@app.post("/api/v1/users/{user_id}/follow")
def follow(user_id: str, current_user_id: str = Header(..., alias="X-User-Id")):
    get_authenticated_user(current_user_id)
    try:
        UserService.follow_user(current_user_id, user_id)
        return {"status": "success", "message": f"You are now following {user_id}"}
    except KeyError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@app.post("/api/v1/users/{user_id}/unfollow")
def unfollow(user_id: str, current_user_id: str = Header(..., alias="X-User-Id")):
    get_authenticated_user(current_user_id)
    try:
        UserService.unfollow_user(current_user_id, user_id)
        return {"status": "success", "message": f"You have unfollowed {user_id}"}
    except KeyError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

@app.get("/api/v1/users/{user_id}/followers", response_model=List[str])
def get_followers(user_id: str):
    try:
        return UserService.get_followers(user_id)
    except KeyError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

@app.get("/api/v1/users/{user_id}/following", response_model=List[str])
def get_following(user_id: str):
    try:
        return UserService.get_following(user_id)
    except KeyError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")


# --- Content Creation ---

@app.post("/api/v1/posts", response_model=Post, status_code=status.HTTP_201_CREATED)
def create_post(pc: PostCreate, current_user_id: str = Header(..., alias="X-User-Id")):
    get_authenticated_user(current_user_id)
    post = PostService.create_post(current_user_id, pc)
    # Trigger async fanout simulation
    FeedService.fanout_post(post.post_id, current_user_id)
    return post

@app.get("/api/v1/posts/{post_id}", response_model=Post)
def get_post(post_id: str):
    try:
        return PostService.get_post(post_id)
    except KeyError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")

@app.put("/api/v1/posts/{post_id}", response_model=Post)
def update_post(post_id: str, pu: PostUpdate, current_user_id: str = Header(..., alias="X-User-Id")):
    get_authenticated_user(current_user_id)
    try:
        return PostService.update_post(current_user_id, post_id, pu)
    except KeyError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))

@app.delete("/api/v1/posts/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_post(post_id: str, current_user_id: str = Header(..., alias="X-User-Id")):
    get_authenticated_user(current_user_id)
    try:
        PostService.delete_post(current_user_id, post_id)
    except KeyError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))


# --- News Feed Generation ---

@app.get("/api/v1/feed", response_model=FeedResponse)
def get_news_feed(
    current_user_id: str = Header(..., alias="X-User-Id"),
    limit: int = Query(20, ge=1, le=100),
    cursor: Optional[str] = None
):
    get_authenticated_user(current_user_id)
    try:
        return FeedService.generate_feed(current_user_id, limit=limit, cursor=cursor)
    except KeyError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


# --- Engagement Features ---

@app.post("/api/v1/posts/{post_id}/like")
def like_post(post_id: str, action: dict, current_user_id: str = Header(..., alias="X-User-Id")):
    get_authenticated_user(current_user_id)
    act = action.get("action", "like")
    try:
        if act == "like":
            EngagementService.like_post(post_id, current_user_id)
            msg = "Post liked successfully"
        elif act == "unlike":
            EngagementService.unlike_post(post_id, current_user_id)
            msg = "Post unliked successfully"
        else:
            raise HTTPException(status_code=400, detail="Invalid action. Use 'like' or 'unlike'.")

        summary = EngagementService.get_engagement_summary(post_id)
        return {"status": "success", "message": msg, "likes_count": summary.likes}
    except KeyError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")

@app.post("/api/v1/posts/{post_id}/comments", response_model=Comment, status_code=status.HTTP_201_CREATED)
def comment_on_post(post_id: str, cc: CommentCreate, current_user_id: str = Header(..., alias="X-User-Id")):
    get_authenticated_user(current_user_id)
    try:
        return EngagementService.comment_on_post(post_id, current_user_id, cc.content)
    except KeyError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")

@app.get("/api/v1/posts/{post_id}/comments", response_model=List[Comment])
def get_post_comments(post_id: str):
    try:
        return EngagementService.get_comments(post_id)
    except KeyError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")

@app.post("/api/v1/posts/{post_id}/share")
def share_post(post_id: str, current_user_id: str = Header(..., alias="X-User-Id")):
    get_authenticated_user(current_user_id)
    try:
        EngagementService.share_post(post_id, current_user_id)
        summary = EngagementService.get_engagement_summary(post_id)
        return {"status": "success", "message": "Post shared successfully", "shares_count": summary.shares}
    except KeyError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")


# --- Search & Discovery ---

@app.get("/api/v1/search/users", response_model=List[UserResponse])
def search_users(q: str = Query(..., min_length=1)):
    return SearchService.search_users(q)

@app.get("/api/v1/search/posts", response_model=List[PostFeedResponse])
def search_posts(q: str = Query(..., min_length=1)):
    return SearchService.search_posts(q)

@app.get("/api/v1/trending", response_model=List[PostFeedResponse])
def get_trending(limit: int = Query(10, ge=1, le=50)):
    return SearchService.get_trending_posts(limit=limit)
