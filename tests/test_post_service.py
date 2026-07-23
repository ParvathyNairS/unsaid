import pytest
from src.db import reset_db
from src.models import UserRegister, PostCreate, PostUpdate, Media
from src.services.user_service import UserService
from src.services.post_service import PostService

@pytest.fixture(autouse=True)
def run_before_and_after_tests():
    reset_db()
    yield
    reset_db()

def test_create_and_get_post():
    reg = UserRegister(username="writer", email="writer@example.com", password="password")
    user = UserService.register_user(reg)

    media_item = Media(media_id="m1", media_type="image", url="https://cdn.com/pic.jpg")
    pc = PostCreate(content="Check out this pic!", media=[media_item])

    post = PostService.create_post(user.user_id, pc)

    assert post.post_id.startswith("post-")
    assert post.author_id == user.user_id
    assert post.content == "Check out this pic!"
    assert len(post.media) == 1
    assert post.media[0].media_id == "m1"

    # Retrieve post
    retrieved = PostService.get_post(post.post_id)
    assert retrieved.content == post.content

def test_update_post():
    reg = UserRegister(username="writer", email="writer@example.com", password="password")
    user = UserService.register_user(reg)

    pc = PostCreate(content="Original Content", media=[])
    post = PostService.create_post(user.user_id, pc)

    pu = PostUpdate(content="Updated Content!")
    updated = PostService.update_post(user.user_id, post.post_id, pu)

    assert updated.content == "Updated Content!"

    # Attempt to update from another user (should fail)
    reg2 = UserRegister(username="hacker", email="hacker@example.com", password="password")
    user2 = UserService.register_user(reg2)

    with pytest.raises(PermissionError):
        PostService.update_post(user2.user_id, post.post_id, pu)

def test_delete_post():
    reg = UserRegister(username="writer", email="writer@example.com", password="password")
    user = UserService.register_user(reg)

    pc = PostCreate(content="To be deleted", media=[])
    post = PostService.create_post(user.user_id, pc)

    # Retrieve first to make sure it exists
    assert PostService.get_post(post.post_id) is not None

    # Delete post
    PostService.delete_post(user.user_id, post.post_id)

    with pytest.raises(KeyError):
        PostService.get_post(post.post_id)
