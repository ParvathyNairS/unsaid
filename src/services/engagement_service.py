import uuid
from datetime import datetime
from src.db import post_likes, post_comments, post_shares, posts_db
from src.models import Comment, EngagementSummary

class EngagementService:
    @staticmethod
    def like_post(post_id: str, user_id: str):
        if post_id not in posts_db:
            raise KeyError("Post not found")
        post_likes.setdefault(post_id, set()).add(user_id)

    @staticmethod
    def unlike_post(post_id: str, user_id: str):
        if post_id not in posts_db:
            raise KeyError("Post not found")
        if post_id in post_likes and user_id in post_likes[post_id]:
            post_likes[post_id].remove(user_id)

    @staticmethod
    def comment_on_post(post_id: str, user_id: str, content: str) -> Comment:
        if post_id not in posts_db:
            raise KeyError("Post not found")

        comment_id = f"comment-{uuid.uuid4().hex[:8]}"
        comment_data = {
            "comment_id": comment_id,
            "post_id": post_id,
            "user_id": user_id,
            "content": content,
            "created_at": datetime.utcnow()
        }

        post_comments.setdefault(post_id, []).append(comment_data)
        return Comment(**comment_data)

    @staticmethod
    def share_post(post_id: str, user_id: str):
        if post_id not in posts_db:
            raise KeyError("Post not found")
        post_shares.setdefault(post_id, set()).add(user_id)

    @staticmethod
    def get_engagement_summary(post_id: str) -> EngagementSummary:
        # If post deleted, return zeroed summary
        likes_count = len(post_likes.get(post_id, set()))
        comments_count = len(post_comments.get(post_id, []))
        shares_count = len(post_shares.get(post_id, set()))
        return EngagementSummary(likes=likes_count, comments=comments_count, shares=shares_count)

    @staticmethod
    def get_comments(post_id: str) -> list[Comment]:
        raw_comments = post_comments.get(post_id, [])
        return [Comment(**c) for c in raw_comments]
