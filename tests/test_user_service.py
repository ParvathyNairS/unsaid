import pytest
from src.db import reset_db, users_db, following_db, followers_db
from src.models import UserRegister
from src.services.user_service import UserService

@pytest.fixture(autouse=True)
def run_before_and_after_tests():
    reset_db()
    yield
    reset_db()

def test_register_user_success():
    reg = UserRegister(username="john_doe", email="john@example.com", password="password123")
    user = UserService.register_user(reg)

    assert user.user_id.startswith("user-")
    assert user.username == "john_doe"
    assert user.email == "john@example.com"
    assert user.display_name == "john_doe"
    assert user.is_celebrity is False

def test_register_duplicate_username():
    reg1 = UserRegister(username="john_doe", email="john1@example.com", password="password123")
    UserService.register_user(reg1)

    reg2 = UserRegister(username="john_doe", email="john2@example.com", password="password123")
    with pytest.raises(ValueError, match="Username already exists"):
        UserService.register_user(reg2)

def test_register_duplicate_email():
    reg1 = UserRegister(username="john_doe1", email="john@example.com", password="password123")
    UserService.register_user(reg1)

    reg2 = UserRegister(username="john_doe2", email="john@example.com", password="password123")
    with pytest.raises(ValueError, match="Email already exists"):
        UserService.register_user(reg2)

def test_follow_unfollow_user():
    reg_a = UserRegister(username="alice", email="alice@example.com", password="password")
    reg_b = UserRegister(username="bob", email="bob@example.com", password="password")

    alice = UserService.register_user(reg_a)
    bob = UserService.register_user(reg_b)

    # Alice follows Bob
    UserService.follow_user(alice.user_id, bob.user_id)

    assert bob.user_id in UserService.get_following(alice.user_id)
    assert alice.user_id in UserService.get_followers(bob.user_id)

    # Alice unfollows Bob
    UserService.unfollow_user(alice.user_id, bob.user_id)

    assert bob.user_id not in UserService.get_following(alice.user_id)
    assert alice.user_id not in UserService.get_followers(bob.user_id)

def test_follow_self_error():
    reg = UserRegister(username="alice", email="alice@example.com", password="password")
    alice = UserService.register_user(reg)

    with pytest.raises(ValueError, match="You cannot follow yourself"):
        UserService.follow_user(alice.user_id, alice.user_id)
