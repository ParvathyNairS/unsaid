import pytest
from src.db import reset_db
from src.models import UserRegister, PostCreate
from src.services.user_service import UserService
from src.services.post_service import PostService
from src.services.engagement_service import EngagementService

@pytest.fixture(autouse=True)
def run_before_and_after_tests():
    reset_db()
    yield
    reset_db()

def test_likes_engagement():
    user_reg = UserRegister(username="viewer", email="viewer@example.com", password="password")
    user = UserService.register_user(user_reg)

    post_reg = UserRegister(username="poster", email="poster@example.com", password="password")
    poster = UserService.register_user(post_reg)

    pc = PostCreate(content="Interactive Post", media=[])
    post = PostService.create_post(poster.user_id, pc)

    # 1. Like post
    EngagementService.like_post(post.post_id, user.user_id)
    summary = EngagementService.get_engagement_summary(post.post_id)
    assert summary.likes == 1

    # 2. Unlike post
    EngagementService.unlike_post(post.post_id, user.user_id)
    summary2 = EngagementService.get_engagement_summary(post.post_id)
    assert summary2.likes == 0

def test_comments_engagement():
    user_reg = UserRegister(username="commenter", email="commenter@example.com", password="password")
    user = UserService.register_user(user_reg)

    poster_reg = UserRegister(username="poster", email="poster@example.com", password="password")
    poster = UserService.register_user(poster_reg)

    pc = PostCreate(content="Discussion Thread", media=[])
    post = PostService.create_post(poster.user_id, pc)

    # Add comment
    comment = EngagementService.comment_on_post(post.post_id, user.user_id, "Highly insightful!")

    assert comment.comment_id.startswith("comment-")
    assert comment.content == "Highly insightful!"
    assert comment.user_id == user.user_id

    summary = EngagementService.get_engagement_summary(post.post_id)
    assert summary.comments == 1

    comments_list = EngagementService.get_comments(post.post_id)
    assert len(comments_list) == 1
    assert comments_list[0].content == "Highly insightful!"

def test_share_engagement():
    user_reg = UserRegister(username="sharer", email="sharer@example.com", password="password")
    user = UserService.register_user(user_reg)

    poster_reg = UserRegister(username="poster", email="poster@example.com", password="password")
    poster = UserService.register_user(poster_reg)

    pc = PostCreate(content="Viral material", media=[])
    post = PostService.create_post(poster.user_id, pc)

    EngagementService.share_post(post.post_id, user.user_id)
    summary = EngagementService.get_engagement_summary(post.post_id)
    assert summary.shares == 1
