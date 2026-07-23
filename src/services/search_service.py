from typing import List
from src.db import users_db, posts_db
from src.models import User, Post, PostFeedResponse
from src.services.engagement_service import EngagementService

class SearchService:
    @staticmethod
    def search_users(query: str) -> List[User]:
        """Search users by username or display name substring."""
        results = []
        if not query:
            return results
        query_lower = query.lower()
        for u_data in users_db.values():
            username = u_data.get("username", "").lower()
            display_name = u_data.get("display_name", "").lower()
            if query_lower in username or query_lower in display_name:
                results.append(User(**u_data))
        return results

    @staticmethod
    def search_posts(query: str) -> List[PostFeedResponse]:
        """Search posts by text query."""
        results = []
        if not query:
            return results
        query_lower = query.lower()
        for p_data in posts_db.values():
            content = p_data.get("content", "").lower()
            if query_lower in content:
                post = Post(**p_data)
                # Hydrate engagement
                eng = EngagementService.get_engagement_summary(post.post_id)
                results.append(PostFeedResponse(
                    post_id=post.post_id,
                    author_id=post.author_id,
                    content=post.content,
                    media=post.media,
                    created_at=post.created_at,
                    updated_at=post.updated_at,
                    engagement_summary=eng
                ))
        # Sort search results by timestamp (newest first)
        results.sort(key=lambda x: x.created_at, reverse=True)
        return results

    @staticmethod
    def get_trending_posts(limit: int = 10) -> List[PostFeedResponse]:
        """
        Dynamically calculates trending posts based on engagement weight.
        Trending score = Likes * 1 + Comments * 3 + Shares * 5
        """
        scored_posts = []
        for post_id, p_data in posts_db.items():
            post = Post(**p_data)
            eng = EngagementService.get_engagement_summary(post_id)
            score = (eng.likes * 1) + (eng.comments * 3) + (eng.shares * 5)

            p_response = PostFeedResponse(
                post_id=post.post_id,
                author_id=post.author_id,
                content=post.content,
                media=post.media,
                created_at=post.created_at,
                updated_at=post.updated_at,
                engagement_summary=eng
            )
            scored_posts.append((p_response, score))

        # Sort by trending score descending, then timestamp descending
        scored_posts.sort(key=lambda x: (x[1], x[0].created_at.timestamp()), reverse=True)
        return [item[0] for item in scored_posts[:limit]]
