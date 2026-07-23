import uuid
from datetime import datetime
from src.db import posts_db, users_db, post_likes, post_comments, post_shares
from src.models import Post, PostCreate, PostUpdate, Media

class PostService:
    @staticmethod
    def create_post(author_id: str, pc: PostCreate) -> Post:
        if author_id not in users_db:
            raise KeyError("Author user not found")

        post_id = f"post-{uuid.uuid4().hex[:8]}"
        now = datetime.utcnow()

        post_data = {
            "post_id": post_id,
            "author_id": author_id,
            "content": pc.content,
            "media": [m.model_dump() for m in pc.media],
            "created_at": now,
            "updated_at": now
        }

        posts_db[post_id] = post_data

        # Initialize engagement metrics tables
        post_likes[post_id] = set()
        post_comments[post_id] = []
        post_shares[post_id] = set()

        return Post(**post_data)

    @staticmethod
    def get_post(post_id: str) -> Post:
        if post_id not in posts_db:
            raise KeyError("Post not found")
        return Post(**posts_db[post_id])

    @staticmethod
    def update_post(author_id: str, post_id: str, pu: PostUpdate) -> Post:
        if post_id not in posts_db:
            raise KeyError("Post not found")

        post_data = posts_db[post_id]
        if post_data["author_id"] != author_id:
            raise PermissionError("You can only edit your own posts")

        if pu.content is not None:
            post_data["content"] = pu.content
        if pu.media is not None:
            post_data["media"] = [m.model_dump() for m in pu.media]

        post_data["updated_at"] = datetime.utcnow()
        posts_db[post_id] = post_data

        return Post(**post_data)

    @staticmethod
    def delete_post(author_id: str, post_id: str):
        if post_id not in posts_db:
            raise KeyError("Post not found")

        post_data = posts_db[post_id]
        if post_data["author_id"] != author_id:
            raise PermissionError("You can only delete your own posts")

        del posts_db[post_id]

        # Clean up engagement tables
        if post_id in post_likes:
            del post_likes[post_id]
        if post_id in post_comments:
            del post_comments[post_id]
        if post_id in post_shares:
            del post_shares[post_id]

    @staticmethod
    def get_posts_by_author(author_id: str) -> list[Post]:
        posts = []
        for post_id, p in posts_db.items():
            if p["author_id"] == author_id:
                posts.append(Post(**p))
        # Sort in reverse chronological order
        posts.sort(key=lambda x: x.created_at, reverse=True)
        return posts
