# High-Level Design (HLD) Document: News Feed System

This document outlines the High-Level Design (HLD) for a scalable, highly available, and low-latency News Feed System (similar to Facebook, Twitter, or Instagram). The system is designed to support millions of users, billions of posts, and handle large traffic spikes gracefully.

---

## 1. System Architecture

The News Feed System utilizes a microservices-based architecture to ensure scalability, fault isolation, and independent deployability of services.

### Architecture Diagram (Mermaid)

```mermaid
graph TD
    Client[Web / Mobile Clients] -->|HTTPS| CDN[Content Delivery Network - Cloudflare/CloudFront]
    Client -->|HTTPS / WSS| API_Gateway[API Gateway / Load Balancer]

    CDN -->|Static Assets & Media| Media_Storage[Object Storage - AWS S3]

    subgraph Microservices Layer
        API_Gateway --> User_Service[User & Relationship Service]
        API_Gateway --> Post_Service[Post Service]
        API_Gateway --> Feed_Service[News Feed Generation Service]
        API_Gateway --> Engagement_Service[Engagement Service]
        API_Gateway --> Search_Service[Search & Discovery Service]
    end

    subgraph Messaging & Async Processing
        Post_Service -->|Publish Post Event| MQ[(Message Queue - Apache Kafka)]
        MQ -->|Consume Events| Fanout_Workers[Fanout Workers / Consumers]
        MQ -->|Index Content| Search_Index_Workers[Search Index Workers]
    end

    subgraph Caching & Storage Layer
        User_Service -->|Read/Write| User_DB[(User & Follow DB - PostgreSQL with Sharding)]
        User_Service -->|Cache Profiles| Redis_User_Cache[(Redis - User Cache)]

        Post_Service -->|Read/Write Metadata| Post_DB[(Post DB - MongoDB / Cassandra)]
        Post_Service -->|Cache Posts| Redis_Post_Cache[(Redis - Post Cache)]

        Fanout_Workers -->|Update Active Feeds| Redis_Feed_Cache[(Redis - Feed Cache Cluster)]
        Feed_Service -->|Fetch Warm Feed| Redis_Feed_Cache
        Feed_Service -->|Fetch Celebrity Posts/Fallback| Post_DB
        Feed_Service -->|Fetch Social Graph| User_DB

        Engagement_Service -->|Read/Write Likes & Comments| Engagement_DB[(Engagement DB - Cassandra / DynamoDB)]
        Engagement_Service -->|Cache Counts & Recent Comments| Redis_Engagement_Cache[(Redis - Engagement Cache)]

        Search_Service -->|Query Indexes| ES[(Elasticsearch Cluster)]
        Search_Index_Workers -->|Write| ES
    end
```

---

## 2. Component Descriptions and Responsibilities

| Component | Responsibility |
| :--- | :--- |
| **API Gateway / Load Balancer** | Entry point for all requests. Handles rate limiting, SSL termination, authentication (JWT validation), routing to appropriate microservices, and load balancing (Nginx/HAProxy/Envoy). |
| **User & Relationship Service** | Manages user profiles, authentication, and the social graph (follower/following relationships). Uses relational sharded databases or specialized graph databases (like Neo4j) to optimize social graph lookups. |
| **Post Service** | Handles creation, editing, deletion, and retrieval of posts. It processes metadata (author, tags, media URLs) and stores posts in a horizontally scalable NoSQL database. |
| **News Feed Generation Service** | Generates personalized timelines for users. Orchestrates the hybrid fanout engine by reading pre-computed feeds from the Redis cache and merging them on-the-fly with pulling live updates from highly-followed users (celebrities). |
| **Engagement Service** | Tracks and updates engagement metrics (likes, comments, shares). Employs high-speed in-memory caches to record engagement counts and uses an asynchronous write-back mechanism to persistent storage. |
| **Search & Discovery Service**| Power text search for posts, usernames, and discovery of trending topics based on real-time engagement and post volume. powered by Elasticsearch. |
| **Message Queue (Apache Kafka)** | Decouples services and acts as the event backbone. Events such as `PostCreated`, `UserFollowed`, and `PostEngaged` are published here for async processors (Fanout, Elasticsearch Indexing, Analytics). |
| **Fanout Workers** | Background workers that consume `PostCreated` events and push references of the new posts into the in-memory feed caches (Redis) of the active followers of the author. |
| **Object Storage (AWS S3) & CDN**| Stores raw and optimized image/video files uploaded by users. CDN caches media content close to users to minimize latency. |

---

## 3. Database Schema Design

To achieve high scale and low latency, we use a hybrid database approach: relational databases for strong consistency (relationships and billing/user credentials) and NoSQL databases for horizontal write scalability (posts, engagements, search indexes).

### User & Follow Database (Relational - PostgreSQL with Sharding by `user_id`)

#### Users Table
Stores essential user profile and credential metadata.
```sql
CREATE TABLE users (
    user_id VARCHAR(64) PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    display_name VARCHAR(100),
    profile_picture_url VARCHAR(512),
    is_celebrity BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);
```

#### Follows Table
Stores directed follower-following relationships. Indexing on both columns is crucial.
```sql
CREATE TABLE follows (
    follower_id VARCHAR(64) NOT NULL,
    following_id VARCHAR(64) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (follower_id, following_id)
);

CREATE INDEX idx_follows_following_id ON follows (following_id);
```

### Post & Media Database (NoSQL - Cassandra or MongoDB, Sharded by `author_id`)

#### Posts Table
Document-based or Wide-column store. Optimized for fast reads by author.
```json
{
  "post_id": "string (UUID)",
  "author_id": "string",
  "content": "string (text)",
  "media": [
    {
      "media_id": "string",
      "media_type": "string (image/video)",
      "url": "string"
    }
  ],
  "created_at": "timestamp",
  "updated_at": "timestamp"
}
```

### Engagement Database (NoSQL - Wide-column Cassandra or DynamoDB)

#### Likes Table
Sharded by `post_id`.
```sql
CREATE TABLE post_likes (
    post_id VARCHAR(64),
    user_id VARCHAR(64),
    created_at TIMESTAMP,
    PRIMARY KEY (post_id, user_id)
);
```

#### Comments Table
Sharded by `post_id`. Supports nested threads or chronological views.
```sql
CREATE TABLE post_comments (
    comment_id VARCHAR(64),
    post_id VARCHAR(64),
    user_id VARCHAR(64),
    content TEXT,
    created_at TIMESTAMP,
    PRIMARY KEY (post_id, comment_id)
);
```

#### Shares Table
Sharded by `post_id`.
```sql
CREATE TABLE post_shares (
    post_id VARCHAR(64),
    user_id VARCHAR(64),
    created_at TIMESTAMP,
    PRIMARY KEY (post_id, user_id)
);
```

---

## 4. API Design (RESTful)

### Post Management

#### 1. Create a Post
* **Endpoint:** `POST /api/v1/posts`
* **Request Header:** `Authorization: Bearer <token>`
* **Request Body:**
  ```json
  {
    "content": "Hello, world!",
    "media": [
      {
        "media_type": "image",
        "url": "https://cdn.unsaidtalks.com/media/xyz123.jpg"
      }
    ]
  }
  ```
* **Response:** `201 Created`
  ```json
  {
    "post_id": "post-9988",
    "author_id": "user-123",
    "content": "Hello, world!",
    "media": [
      {
        "media_type": "image",
        "url": "https://cdn.unsaidtalks.com/media/xyz123.jpg"
      }
    ],
    "created_at": "2023-10-24T12:00:00Z"
  }
  ```

#### 2. Get a Post
* **Endpoint:** `GET /api/v1/posts/{post_id}`
* **Response:** `200 OK`
  ```json
  {
    "post_id": "post-9988",
    "author_id": "user-123",
    "content": "Hello, world!",
    "media": [...],
    "created_at": "2023-10-24T12:00:00Z"
  }
  ```

#### 3. Delete a Post
* **Endpoint:** `DELETE /api/v1/posts/{post_id}`
* **Response:** `204 No Content`

---

### User Feed

#### Get Personalized Feed (With Pagination)
* **Endpoint:** `GET /api/v1/feed`
* **Query Parameters:**
  * `limit` (default: 20): Number of posts to retrieve.
  * `cursor` (optional): Anchor timestamp/id for key-based pagination (Infinite Scroll).
* **Response:** `200 OK`
  ```json
  {
    "posts": [
      {
        "post_id": "post-5544",
        "author_id": "user-456",
        "content": "Excited for this design!",
        "media": [],
        "created_at": "2023-10-24T11:58:00Z",
        "engagement_summary": {
          "likes": 42,
          "comments": 3,
          "shares": 1
        }
      }
    ],
    "next_cursor": "1698148680000"
  }
  ```

---

### Relationship Management

#### Follow User
* **Endpoint:** `POST /api/v1/users/{user_id}/follow`
* **Response:** `200 OK`
  ```json
  {
    "status": "success",
    "message": "You are now following user-xyz"
  }
  ```

#### Unfollow User
* **Endpoint:** `POST /api/v1/users/{user_id}/unfollow`
* **Response:** `200 OK`
  ```json
  {
    "status": "success",
    "message": "You have unfollowed user-xyz"
  }
  ```

---

### Engagement Actions

#### Like/Unlike Post
* **Endpoint:** `POST /api/v1/posts/{post_id}/like`
* **Request Body:**
  ```json
  { "action": "like" } // or "unlike"
  ```
* **Response:** `200 OK`
  ```json
  {
    "post_id": "post-5544",
    "likes_count": 43
  }
  ```

#### Comment on Post
* **Endpoint:** `POST /api/v1/posts/{post_id}/comments`
* **Request Body:**
  ```json
  {
    "content": "This is awesome!"
  }
  ```
* **Response:** `201 Created`
  ```json
  {
    "comment_id": "comment-789",
    "post_id": "post-5544",
    "user_id": "user-123",
    "content": "This is awesome!",
    "created_at": "2023-10-24T12:05:00Z"
  }
  ```

---

## 5. Data Flow Diagrams

### 1. Post Creation and Fanout Data Flow (Write Path)

```
[Client] ---> Post_Service (Writes to Post_DB)
               |
               v (Publishes "PostCreated" Event)
         [Kafka Topic: post-events]
               |
               +---> [Fanout Workers]
               |       |
               |       +---> Lookup Active Followers in User_DB/Cache
               |       |
               |       +---> Append Post_ID to Followers' Feed Caches in Redis
               |
               +---> [Search Index Workers]
                       |
                       +---> Index Post Content in Elasticsearch
```

### 2. News Feed Generation Data Flow (Read Path)

```
[Client] ---> Feed_Service
               |
               +---> 1. Fetch Followed Celebrities from User Graph DB/Cache
               +---> 2. Fetch Pre-computed Feed (Post_IDs) from Redis Feed Cache
               +---> 3. Fetch Recent Posts of Celebrities from Post_DB/Cache
               |
               +---> 4. Merge & Sort (Chronological/Hybrid Ranking)
               +---> 5. Hydrate Post Content from Post Cache/DB
               +---> 6. Fetch Engagement Counts from Engagement Cache
               |
               v
         [Return JSON Feed to Client]
```

---

## 6. Design Decisions and Trade-off Analysis

### Feed Generation Strategies

| Strategy | Pros | Cons | Decision/Recommendation |
| :--- | :--- | :--- | :--- |
| **Fanout-on-Write** (Push) | - Extremely fast reads (`O(1)` from Redis cache).<br>- Low-latency feed delivery. | - Write amplification is huge (a user with 10M followers requires 10M Redis writes).<br>- High memory footprint. | Perfect for regular users (users with < 10,000 followers). |
| **Fanout-on-Read** (Pull) | - Extremely cheap writes (only write post to Post_DB once).<br>- Save massive memory & storage. | - High read latency (requires fetching posts from all followed users and merging on-the-fly, `O(N)` where N is followed count). | Best for highly followed users (celebrities) and inactive users. |
| **Hybrid Approach** | - Balanced performance.<br>- Mitigates the "Celebrity Problem" completely.<br>- Highly cost-effective and scalable. | - Increased system complexity in routing and merging logic. | **Selected Strategy.** Detailed in the Technical Design Document. |

### Database Selection: SQL vs NoSQL
- **Social Graph & Users (PostgreSQL):** Relationships are highly structured. Relational mapping guarantees transaction correctness, preventing edge cases like double-following. PostgreSQL handles high-throughput primary-key reads easily when sharded.
- **Posts & Engagement (Cassandra/MongoDB):** High-volume write-heavy workload with horizontal scaling requirements. Cassandra’s wide-column architecture handles write spikes effortlessly.

### Caching Strategy
- **Redis Cache Clusters:** High-availability sentinel/cluster setup. Holds hot user profiles, warm news feeds (pre-computed post IDs), and real-time engagement counts.
- **Cache Invalidation:** Utilizes Write-through or Cache-aside with Time-to-Live (TTL) eviction. When posts are edited or deleted, cache invalidation events are published to keep caches synchronized.
