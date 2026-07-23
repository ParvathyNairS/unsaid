# News Feed System: High-Level Design (HLD) & Implementation

This repository contains the **High-Level Design (HLD)**, **Technical Design**, and a **Production-Grade Simulation Implementation** for a highly scalable, low-latency **News Feed System** (similar to Facebook, Instagram, or Twitter).

The system is designed to support millions of users, billions of posts, and deliver personalized feeds with sub-500ms latency under high traffic.

---

## 🚀 Key Documents

- **[High-Level Design Document (HLD.md)](HLD.md)**: Contains the system architecture, component roles, sharded SQL & NoSQL schemas, RESTful API endpoints, and data flow diagrams.
- **[Technical Design Document (TECHNICAL_DESIGN.md)](TECHNICAL_DESIGN.md)**: Deep dive into the Hybrid Push/Pull feed model, caching hierarchy (Redis + CDN), Kafka message brokers, security measures, and fault-tolerance patterns.

---

## 🛠️ System Overview

The system architecture utilizes a decoupled microservices design:
- **User Service:** Manages users and the directed social graph.
- **Post Service:** Manages text, images, videos, and post lifecycles.
- **Engagement Service:** Handles high-throughput likes, comments, and shares.
- **News Feed Service:** Employs a **Hybrid (Push/Pull)** mechanism:
  - **Regular Authors:** Push posts directly to active followers' cache list (**Fanout-on-Write**).
  - **Celebrities (>=10,000 followers):** Keep posts in DB, pulling them only when a follower reads their feed (**Fanout-on-Read**), resolving the write amplification / celebrity bottle-neck.
- **Search & Discovery Service:** Provides full-text searching and ranks **Trending Topics/Posts** dynamically using weighted engagement (`Score = Likes * 1 + Comments * 3 + Shares * 5`).

---

## 📁 Project Structure

```
.
├── HLD.md                   # Complete High-Level Design document
├── TECHNICAL_DESIGN.md       # Technical Design, caching, and scalability
├── README.md                 # Project overview, instructions, and structure
├── src/
│   ├── __init__.py
│   ├── app.py                # FastAPI Application routing all REST API endpoints
│   ├── db.py                 # Mock database simulating sharded relational/NoSQL DBs and Redis cache
│   ├── models.py             # Pydantic schemas for domain objects and API validations
│   └── services/
│       ├── __init__.py
│       ├── user_service.py   # Handles social graph and users
│       ├── post_service.py   # Handles creation, updates, deletes of posts
│       ├── feed_service.py   # Hybrid Push/Pull generator and cursor-based pagination
│       ├── engagement_service.py # Track comment threads, likes, shares
│       └── search_service.py # Handles searching users/posts and dynamic trending ranking
└── tests/
    ├── test_api.py           # REST API Endpoint Test Cases using FastAPI TestClient
    ├── test_user_service.py  # User and social relationship Unit Tests
    ├── test_post_service.py  # Post CRUD and Media Unit Tests
    ├── test_feed_service.py  # Hybrid Feed push/pull & pagination logic tests
    └── test_engagement_service.py # Likes, comments, and shares Unit Tests
```

---

## ⚙️ Installation & Setup

Ensure you have **Python 3.10+** installed.

### 1. Clone the repository
```bash
git clone <repository_link>
cd <repository_directory>
```

### 2. Install dependencies
```bash
pip install fastapi uvicorn pydantic email-validator pytest httpx
```

---

## 🧪 Running the Unit & Integration Tests

A comprehensive test suite of **18 test cases** has been written using `pytest` to fully verify the correctness of the database, service logic, hybrid feed, pagination, and API responses.

To run all tests, execute:
```bash
PYTHONPATH=. pytest -v
```

### Expected Output
```
tests/test_api.py::test_api_user_registration_and_profile PASSED
tests/test_api.py::test_api_following PASSED
tests/test_api.py::test_api_post_creation_and_feed PASSED
tests/test_api.py::test_api_engagement PASSED
tests/test_api.py::test_api_search_and_trending PASSED
tests/test_engagement_service.py::test_likes_engagement PASSED
tests/test_engagement_service.py::test_comments_engagement PASSED
tests/test_engagement_service.py::test_share_engagement PASSED
tests/test_feed_service.py::test_hybrid_feed_push_and_pull PASSED
tests/test_feed_service.py::test_feed_pagination PASSED
tests/test_post_service.py::test_create_and_get_post PASSED
tests/test_post_service.py::test_update_post PASSED
tests/test_post_service.py::test_delete_post PASSED
tests/test_user_service.py::test_register_user_success PASSED
tests/test_user_service.py::test_register_duplicate_username PASSED
tests/test_user_service.py::test_register_duplicate_email PASSED
tests/test_user_service.py::test_follow_unfollow_user PASSED
tests/test_user_service.py::test_follow_self_error PASSED

======================= 18 passed in 0.86s =======================
```

---

## 🖥️ Running the FastAPI Server

To start the mock API server and explore the Interactive Swagger UI:

```bash
PYTHONPATH=. uvicorn src.app:app --reload
```

Once started, navigate to:
- **Interactive OpenAPI/Swagger Documentation:** [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- **Alternative Redoc Documentation:** [http://127.0.0.1:8000/redoc](http://127.0.0.1:8000/redoc)

---

## 🎯 Submission Guidelines Checklist

- [x] **HLD Document (`HLD.md`):** Included system architecture diagram, component descriptions, database schema design, RESTful API endpoints, and data flows.
- [x] **Technical Design Document (`TECHNICAL_DESIGN.md`):** Included scaling/sharding details, hybrid feed generation logic, caching/CDN strategies, message queues, and reliability/fault tolerance design.
- [x] **Implementation:** Completed core FastAPI backend application simulating the exact hybrid database/cache engine.
- [x] **Unit & API Testing:** Built 18 fully passing unit and integration tests.
- [x] **Mandatory `README.md`:** Overview, structure, setup instructions, and execution details are present.
