from typing import Dict, Set, List
from datetime import datetime

# Mimicking sharded DBs & Redis in-memory storage

# Users Table: user_id -> dict/User
users_db: Dict[str, dict] = {}

# Follows Table (Directed Social Graph):
# following_db[user_id] -> set of user_ids that user_id is following
following_db: Dict[str, Set[str]] = {}
# followers_db[user_id] -> set of user_ids that follow user_id
followers_db: Dict[str, Set[str]] = {}

# Posts Table: post_id -> dict/Post
posts_db: Dict[str, dict] = {}

# Engagement Tables:
# post_likes[post_id] -> set of user_ids who liked the post
post_likes: Dict[str, Set[str]] = {}
# post_comments[post_id] -> list of Comment dicts
post_comments: Dict[str, List[dict]] = {}
# post_shares[post_id] -> set of user_ids who shared the post
post_shares: Dict[str, Set[str]] = {}

# Redis-like Feed Cache: feed_cache[user_id] -> list of (post_id, timestamp)
feed_cache: Dict[str, List[tuple]] = {}

def reset_db():
    """Helper function to reset database state between tests."""
    users_db.clear()
    following_db.clear()
    followers_db.clear()
    posts_db.clear()
    post_likes.clear()
    post_comments.clear()
    post_shares.clear()
    feed_cache.clear()
