import time
import pytest
from src.db import reset_db, feed_cache
from src.models import UserRegister, PostCreate
from src.services.user_service import UserService
from src.services.post_service import PostService
from src.services.feed_service import FeedService

@pytest.fixture(autouse=True)
def run_before_and_after_tests():
    reset_db()
    yield
    reset_db()

def test_hybrid_feed_push_and_pull():
    # 1. Create users: Alice (regular viewer), Bob (regular author), Charlie (celebrity author)
    alice_reg = UserRegister(username="alice", email="alice@example.com", password="password", is_celebrity=False)
    bob_reg = UserRegister(username="bob", email="bob@example.com", password="password", is_celebrity=False)
    charlie_reg = UserRegister(username="charlie", email="charlie@example.com", password="password", is_celebrity=True)

    alice = UserService.register_user(alice_reg)
    bob = UserService.register_user(bob_reg)
    charlie = UserService.register_user(charlie_reg)

    # 2. Alice follows both Bob and Charlie
    UserService.follow_user(alice.user_id, bob.user_id)
    UserService.follow_user(alice.user_id, charlie.user_id)

    # 3. Bob (regular) publishes a post
    pc_bob = PostCreate(content="Bob's awesome post", media=[])
    post_bob = PostService.create_post(bob.user_id, pc_bob)
    FeedService.fanout_post(post_bob.post_id, bob.user_id)

    # Verify Bob's post was pushed to Alice's feed cache
    pushed_bob_feed = feed_cache.get(alice.user_id, [])
    assert len(pushed_bob_feed) == 1
    assert pushed_bob_feed[0][0] == post_bob.post_id

    # 4. Charlie (celebrity) publishes a post
    pc_charlie = PostCreate(content="Charlie's superstar post", media=[])
    post_charlie = PostService.create_post(charlie.user_id, pc_charlie)
    FeedService.fanout_post(post_charlie.post_id, charlie.user_id)

    # Verify Charlie's post was NOT pushed to Alice's feed cache (To avoid celebrity write amplification)
    pushed_charlie_feed = feed_cache.get(alice.user_id, [])
    assert len(pushed_charlie_feed) == 1  # Still only has Bob's post in push cache!

    # 5. Fetch Alice's Feed (Hybrid Pull-on-read merge)
    feed_response = FeedService.generate_feed(alice.user_id)

    # Both posts should be present in the generated feed!
    assert len(feed_response.posts) == 2
    post_ids = [p.post_id for p in feed_response.posts]
    assert post_bob.post_id in post_ids
    assert post_charlie.post_id in post_ids

    # Charlie's post is newer, so it should be first (reverse chronological order)
    assert feed_response.posts[0].post_id == post_charlie.post_id

def test_feed_pagination():
    # Create regular user Alice and Bob
    alice_reg = UserRegister(username="alice", email="alice@example.com", password="password")
    bob_reg = UserRegister(username="bob", email="bob@example.com", password="password")
    alice = UserService.register_user(alice_reg)
    bob = UserService.register_user(bob_reg)

    UserService.follow_user(alice.user_id, bob.user_id)

    # Publish 5 posts
    posts = []
    for i in range(5):
        pc = PostCreate(content=f"Bob Post #{i}", media=[])
        p = PostService.create_post(bob.user_id, pc)
        FeedService.fanout_post(p.post_id, bob.user_id)
        posts.append(p)
        time.sleep(0.01) # ensure different timestamps

    # Get first page of feed (limit 2)
    page1 = FeedService.generate_feed(alice.user_id, limit=2)
    assert len(page1.posts) == 2
    assert page1.posts[0].content == "Bob Post #4"
    assert page1.posts[1].content == "Bob Post #3"
    assert page1.next_cursor is not None

    # Fetch second page using cursor
    page2 = FeedService.generate_feed(alice.user_id, limit=2, cursor=page1.next_cursor)
    assert len(page2.posts) == 2
    assert page2.posts[0].content == "Bob Post #2"
    assert page2.posts[1].content == "Bob Post #1"
    assert page2.next_cursor is not None

    # Fetch last page
    page3 = FeedService.generate_feed(alice.user_id, limit=2, cursor=page2.next_cursor)
    assert len(page3.posts) == 1
    assert page3.posts[0].content == "Bob Post #0"
    assert page3.next_cursor is None
