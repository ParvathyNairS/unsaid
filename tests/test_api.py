import pytest
from fastapi.testclient import TestClient
from src.app import app
from src.db import reset_db

client = TestClient(app)

@pytest.fixture(autouse=True)
def run_before_and_after_tests():
    reset_db()
    yield
    reset_db()

def test_api_user_registration_and_profile():
    payload = {
        "username": "api_user",
        "email": "api_user@example.com",
        "password": "securepassword",
        "display_name": "API User Profile"
    }
    response = client.post("/api/v1/users/register", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["username"] == "api_user"
    assert "user_id" in data

    user_id = data["user_id"]

    # Fetch profile
    profile_response = client.get(f"/api/v1/users/{user_id}")
    assert profile_response.status_code == 200
    assert profile_response.json()["display_name"] == "API User Profile"

def test_api_following():
    # Register Alice and Bob
    res_a = client.post("/api/v1/users/register", json={"username": "alice", "email": "alice@example.com", "password": "123"})
    res_b = client.post("/api/v1/users/register", json={"username": "bob", "email": "bob@example.com", "password": "123"})

    alice_id = res_a.json()["user_id"]
    bob_id = res_b.json()["user_id"]

    # Alice follows Bob
    follow_res = client.post(f"/api/v1/users/{bob_id}/follow", headers={"X-User-Id": alice_id})
    assert follow_res.status_code == 200
    assert "You are now following" in follow_res.json()["message"]

    # Verify followers / following
    followers_res = client.get(f"/api/v1/users/{bob_id}/followers")
    assert alice_id in followers_res.json()

    following_res = client.get(f"/api/v1/users/{alice_id}/following")
    assert bob_id in following_res.json()

def test_api_post_creation_and_feed():
    # Register Alice and Bob
    res_a = client.post("/api/v1/users/register", json={"username": "alice", "email": "alice@example.com", "password": "123"})
    res_b = client.post("/api/v1/users/register", json={"username": "bob", "email": "bob@example.com", "password": "123"})

    alice_id = res_a.json()["user_id"]
    bob_id = res_b.json()["user_id"]

    # Alice follows Bob
    client.post(f"/api/v1/users/{bob_id}/follow", headers={"X-User-Id": alice_id})

    # Bob creates a post
    post_payload = {
        "content": "Excited to share my first API post!",
        "media": [{"media_id": "img-01", "media_type": "image", "url": "http://img.com/a.png"}]
    }
    post_res = client.post("/api/v1/posts", json=post_payload, headers={"X-User-Id": bob_id})
    assert post_res.status_code == 201
    post_id = post_res.json()["post_id"]

    # Retrieve Alice's Feed
    feed_res = client.get("/api/v1/feed", headers={"X-User-Id": alice_id})
    assert feed_res.status_code == 200
    feed_data = feed_res.json()
    assert len(feed_data["posts"]) == 1
    assert feed_data["posts"][0]["post_id"] == post_id
    assert feed_data["posts"][0]["content"] == "Excited to share my first API post!"

def test_api_engagement():
    # Register Poster and Liker
    res_p = client.post("/api/v1/users/register", json={"username": "poster", "email": "poster@example.com", "password": "123"})
    res_l = client.post("/api/v1/users/register", json={"username": "liker", "email": "liker@example.com", "password": "123"})

    poster_id = res_p.json()["user_id"]
    liker_id = res_l.json()["user_id"]

    # Create Post
    post_res = client.post("/api/v1/posts", json={"content": "Interact with me", "media": []}, headers={"X-User-Id": poster_id})
    post_id = post_res.json()["post_id"]

    # Liker likes post
    like_res = client.post(f"/api/v1/posts/{post_id}/like", json={"action": "like"}, headers={"X-User-Id": liker_id})
    assert like_res.status_code == 200
    assert like_res.json()["likes_count"] == 1

    # Comment on post
    comment_res = client.post(f"/api/v1/posts/{post_id}/comments", json={"content": "Excellent post!"}, headers={"X-User-Id": liker_id})
    assert comment_res.status_code == 201
    assert comment_res.json()["content"] == "Excellent post!"

    # Retrieve comments
    get_comm_res = client.get(f"/api/v1/posts/{post_id}/comments")
    assert len(get_comm_res.json()) == 1
    assert get_comm_res.json()[0]["content"] == "Excellent post!"

def test_api_search_and_trending():
    # Register user and post
    res_u = client.post("/api/v1/users/register", json={"username": "cool_kid", "email": "cool@gmail.com", "password": "abc"})
    user_id = res_u.json()["user_id"]

    client.post("/api/v1/posts", json={"content": "Today was a marvelous day!", "media": []}, headers={"X-User-Id": user_id})

    # Search User
    search_u_res = client.get("/api/v1/search/users?q=cool")
    assert len(search_u_res.json()) == 1
    assert search_u_res.json()[0]["username"] == "cool_kid"

    # Search Post
    search_p_res = client.get("/api/v1/search/posts?q=marvelous")
    assert len(search_p_res.json()) == 1
    assert "marvelous" in search_p_res.json()[0]["content"]

    # Trending
    trending_res = client.get("/api/v1/trending")
    assert len(trending_res.json()) == 1
