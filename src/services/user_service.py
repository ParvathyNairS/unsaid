import uuid
from datetime import datetime
from src.db import users_db, following_db, followers_db
from src.models import User, UserRegister

class UserService:
    @staticmethod
    def register_user(reg: UserRegister) -> User:
        # Check if username or email already exists
        for u in users_db.values():
            if u["username"] == reg.username:
                raise ValueError("Username already exists")
            if u["email"] == reg.email:
                raise ValueError("Email already exists")

        user_id = f"user-{uuid.uuid4().hex[:8]}"
        user_data = {
            "user_id": user_id,
            "username": reg.username,
            "email": reg.email,
            "display_name": reg.display_name or reg.username,
            "profile_picture_url": f"https://cdn.unsaidtalks.com/profiles/{user_id}.png",
            "is_celebrity": reg.is_celebrity,
            "created_at": datetime.utcnow()
        }

        users_db[user_id] = user_data
        following_db[user_id] = set()
        followers_db[user_id] = set()

        return User(**user_data)

    @staticmethod
    def get_user(user_id: str) -> User:
        if user_id not in users_db:
            raise KeyError("User not found")
        return User(**users_db[user_id])

    @staticmethod
    def get_user_by_username(username: str) -> User:
        for u in users_db.values():
            if u["username"] == username:
                return User(**u)
        raise KeyError("User not found")

    @staticmethod
    def follow_user(follower_id: str, following_id: str):
        if follower_id not in users_db or following_id not in users_db:
            raise KeyError("User not found")
        if follower_id == following_id:
            raise ValueError("You cannot follow yourself")

        following_db.setdefault(follower_id, set()).add(following_id)
        followers_db.setdefault(following_id, set()).add(follower_id)

    @staticmethod
    def unfollow_user(follower_id: str, following_id: str):
        if follower_id not in users_db or following_id not in users_db:
            raise KeyError("User not found")

        if following_id in following_db.get(follower_id, set()):
            following_db[follower_id].remove(following_id)
        if follower_id in followers_db.get(following_id, set()):
            followers_db[following_id].remove(follower_id)

    @staticmethod
    def get_following(user_id: str) -> list[str]:
        if user_id not in users_db:
            raise KeyError("User not found")
        return list(following_db.get(user_id, set()))

    @staticmethod
    def get_followers(user_id: str) -> list[str]:
        if user_id not in users_db:
            raise KeyError("User not found")
        return list(followers_db.get(user_id, set()))
