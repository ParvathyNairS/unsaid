from datetime import datetime
from typing import List, Optional, Tuple
from src.db import feed_cache, posts_db, users_db, following_db, followers_db
from src.models import Post, PostFeedResponse, FeedResponse, EngagementSummary
from src.services.user_service import UserService
from src.services.post_service import PostService
from src.services.engagement_service import EngagementService

class FeedService:
    @staticmethod
    def fanout_post(post_id: str, author_id: str):
        """
        Write path (Push model):
        Appends the post to followers' feed cache ONLY if author is not a celebrity.
        """
        try:
            author = UserService.get_user(author_id)
        except KeyError:
            return

        if author.is_celebrity:
            # Skip Fanout-on-Write for celebrities (Avoid Celebrity Problem / Write Amplification)
            return

        # Fetch followers
        followers = UserService.get_followers(author_id)
        post = PostService.get_post(post_id)

        # Simulating pushing to followers' Redis feed cache
        for follower_id in followers:
            feed_list = feed_cache.setdefault(follower_id, [])
            # Store as tuple (post_id, timestamp)
            feed_list.append((post_id, post.created_at.timestamp()))
            # Cap the feed cache to latest 500 items to conserve memory (L2 Redis Best Practice)
            feed_list.sort(key=lambda x: x[1], reverse=True)
            if len(feed_list) > 500:
                feed_cache[follower_id] = feed_list[:500]

    @staticmethod
    def generate_feed(user_id: str, limit: int = 20, cursor: Optional[str] = None) -> FeedResponse:
        """
        Read path (Hybrid Model):
        Merges pre-computed non-celebrity feed with pulled celebrity posts on-the-fly.
        """
        if user_id not in users_db:
            raise KeyError("User not found")

        # 1. Fetch pre-computed feed from push cache
        pushed_items = feed_cache.get(user_id, [])
        pushed_post_ids = {item[0] for item in pushed_items}

        # 2. Fetch followed users
        followed_ids = UserService.get_following(user_id)

        # 3. Pull celebrity posts on-the-fly (Fanout-on-Read)
        celebrity_posts: List[Post] = []
        for fid in followed_ids:
            try:
                followed_user = UserService.get_user(fid)
                if followed_user.is_celebrity:
                    # Pull recent posts
                    posts = PostService.get_posts_by_author(fid)
                    celebrity_posts.extend(posts)
            except KeyError:
                continue

        # 4. Resolve pushed post objects
        pushed_posts: List[Post] = []
        for pid in pushed_post_ids:
            try:
                pushed_posts.append(PostService.get_post(pid))
            except KeyError:
                continue

        # Also, include the user's own posts in their feed (standard platform behavior)
        own_posts = PostService.get_posts_by_author(user_id)

        # 5. Merge all posts
        all_posts: List[Post] = []
        seen_post_ids = set()

        for post in (pushed_posts + celebrity_posts + own_posts):
            if post.post_id not in seen_post_ids:
                all_posts.append(post)
                seen_post_ids.add(post.post_id)

        # Sort in reverse chronological order (most recent first)
        all_posts.sort(key=lambda x: x.created_at, reverse=True)

        # 6. Apply cursor-based pagination
        # If cursor (timestamp in string) is provided, filter out newer or equal posts
        start_idx = 0
        if cursor:
            try:
                cursor_ts = float(cursor)
                # Find first post whose timestamp is strictly less than the cursor
                for idx, post in enumerate(all_posts):
                    if post.created_at.timestamp() < cursor_ts:
                        start_idx = idx
                        break
                else:
                    # If none found, return empty feed
                    return FeedResponse(posts=[], next_cursor=None)
            except ValueError:
                pass

        paginated_posts = all_posts[start_idx:start_idx + limit]

        # 7. Hydrate with engagement metrics
        hydrated_posts: List[PostFeedResponse] = []
        for post in paginated_posts:
            eng_summary = EngagementService.get_engagement_summary(post.post_id)
            hydrated_posts.append(PostFeedResponse(
                post_id=post.post_id,
                author_id=post.author_id,
                content=post.content,
                media=post.media,
                created_at=post.created_at,
                updated_at=post.updated_at,
                engagement_summary=eng_summary
            ))

        # 8. Set next cursor
        next_cursor = None
        if len(all_posts) > start_idx + limit:
            last_post = paginated_posts[-1]
            next_cursor = str(last_post.created_at.timestamp())

        return FeedResponse(posts=hydrated_posts, next_cursor=next_cursor)
