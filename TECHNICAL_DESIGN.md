# Technical Design Document: News Feed System

This document outlines the detailed engineering designs, architectural justifications, caching/CDN configurations, message queue workflows, security frameworks, and reliability patterns designed to guarantee the functional and non-functional requirements of the News Feed System under heavy production load.

---

## 1. Design Justification

### Selected Strategy: Hybrid Feed Generation
To support millions of users and billions of posts with low latency (under 500ms), we implement a hybrid pull/push model:
1. **Regular Users (< 10,000 followers):** We use a **Fanout-on-Write (Push)** strategy. When a regular user publishes a post, background Fanout Workers append the `post_id` to the feed lists (Redis) of all active followers. This ensures immediate availability and extremely fast reads (under 50ms) for the feed consumer.
2. **Highly Followed Users/Celebrities (>= 10,000 followers):** We use a **Fanout-on-Read (Pull)** strategy. When a celebrity creates a post, we do *not* push the post ID to their millions of followers. Instead, the post is saved solely in the Post Database.
3. **Feed Retrieval Merging:** When a user requests their news feed:
   - The system retrieves the user's pre-computed push feed from Redis (containing posts from regular users they follow).
   - The system retrieves the list of celebrities/highly-followed users they follow from the Social Graph.
   - The system queries the Post DB (or celebrity post caches) to pull the latest posts from these followed celebrities.
   - The system merges the two sets of posts, sorts them in reverse chronological order (or applies a ranking model), hydrates the post content, and returns the paginated response to the user.

---

## 2. Scalability and Performance Strategies

### Sharding & Replication Strategy
- **User Database (PostgreSQL):** Sharded horizontally using a hash of the `user_id`. Each shard has a primary node for writes and multiple read replicas across availability zones (AZs) to balance read-heavy queries. Consistent hashing prevents massive data migration during shard rebalancing.
- **Post & Metadata Database (MongoDB / Cassandra):** Partitioned by `author_id`. In Cassandra, the partition key is `author_id` and the clustering key is `created_at DESC`. This ensures all posts written by a specific user are collocated, allowing ultra-fast sequential disk reads when pulling celebrity posts.

### Read-Heavy vs. Write-Heavy Workload Optimization
- The News Feed System exhibits a typical read-to-write ratio of roughly **100:1**.
- To reduce read latency:
  - All read requests are served via CDN, Redis Caches, or read replicas.
  - Social Graph queries (like "who is this user following?") are heavily cached in-memory with a Graph cache format (Redis Sets).
  - All post details are fully cached in a distributed Redis hash map (`post_id` -> post JSON), meaning the database is rarely queried directly for post retrieval.

### Handling Traffic Spikes & Viral Content
- **Hot-key Protection:** If a post goes viral, thousands of concurrent requests will query the same Redis cache entry for the post or its engagement counts. To avoid cache stampedes or overloading single Redis nodes:
  - We employ **Local Caching (In-Memory)** at the application service level (with a 2-second TTL) for extremely active posts.
  - We utilize a **Distributed Lock / Single-Flight** mechanism: if a cache miss occurs, only one request fetches the post from the database and updates the cache, while other concurrent requests wait for the cache to hydrate.

---

## 3. Caching and CDN Strategy

```
[User] ---> CDN (Cloudflare Edge Node) ---> API Gateway ---> Application Cache (Local L1) ---> Redis (Distributed L2) ---> Database (L3)
```

### Cache Hierarchy

1. **Edge Cache (CDN - Content Delivery Network):**
   - Media content (images, videos, profile avatars) is cached globally at CDN edge nodes with long TTLs.
   - Media queries use Signed URLs to ensure secure access.
2. **Distributed L2 Cache (Redis Cluster):**
   - **User Feed Cache:** Redis Sorted Sets (`ZSET`) where the key is `feed:<user_id>`, values are `post_id`, and scores are `timestamp`. We cap the set size to the most recent 500 posts per active user to save memory.
   - **User Profile Cache:** Redis String (`user:<user_id>`) with a TTL of 24 hours.
   - **Post Metadata Cache:** Redis String (`post:<post_id>`) with a TTL of 7 days.
   - **Social Graph Cache:** Redis Sets (`following:<user_id>` and `followers:<user_id>`) to quickly determine relationships during hybrid merge.
3. **Cache Eviction & Invalidation Policies:**
   - **Eviction:** Least Recently Used (LRU) is set on Redis cluster nodes (`volatile-lru`).
   - **Invalidation:** When a post is edited or deleted, the Post Service issues a delete command to Redis (`post:<post_id>`) and publishes a cache invalidation event via Pub/Sub to clean up local L1 application caches.

---

## 4. Message Queue (MQ) Usage

We utilize **Apache Kafka** to handle asynchronous tasks and absorb write spikes.

### Key Event Topics & Message Formats

#### 1. Topic: `post-events`
Triggered when a post is created, updated, or deleted.
- **Partition Key:** `author_id` (ensures order of operations per author is maintained)
- **Payload Example:**
  ```json
  {
    "event_id": "evt-77123",
    "event_type": "POST_CREATED",
    "timestamp": 1698149100000,
    "data": {
      "post_id": "post-9988",
      "author_id": "user-123",
      "is_celebrity": false
    }
  }
  ```

#### 2. Topic: `engagement-events`
Triggered when comments or likes are added/removed.
- **Partition Key:** `post_id` (ensures sequential processing of likes and comments per post to prevent race conditions on aggregation counters)
- **Payload Example:**
  ```json
  {
    "event_id": "evt-77124",
    "event_type": "LIKE_ADDED",
    "timestamp": 1698149105000,
    "data": {
      "post_id": "post-9988",
      "user_id": "user-456"
    }
  }
  ```

### Async Workflows

1. **Feed Fanout Workflow:**
   - Fanout Workers consume `POST_CREATED` events.
   - If `is_celebrity` is false:
     - Worker queries User Service to get the list of active followers for `author_id`.
     - Worker issues pipelined Redis commands to append `post_id` to `feed:<follower_id>` with score = timestamp.
2. **Search Indexing Workflow:**
   - Search Index Workers consume `POST_CREATED` and `POST_UPDATED` events.
   - Post content is extracted and indexed into the Elasticsearch cluster.
3. **Analytics Workflow:**
   - Stream processing engines (e.g., Apache Flink) consume engagement events to compute real-time trending scores of topics.

---

## 5. Security Considerations

- **Authentication & Authorization:** Secure, stateless JWT (JSON Web Tokens) are generated upon login/registration. The API Gateway validates tokens, extracts the `user_id`, and injects it into downstream request headers.
- **Rate Limiting:** Implemented at the API Gateway level using the Token Bucket algorithm (e.g., Redis-backed rate limiting). Limits are set to protect endpoints (e.g., Max 5 post creations per minute per user, Max 1000 feed requests per hour per user).
- **Data Encryption:**
  - **In Transit:** Mandatory TLS 1.3 across all client-to-server and internal service-to-service communications.
  - **At Rest:** Databases and S3 buckets are encrypted using AES-256. Cryptographic salting and bcrypt or Argon2id are utilized to hash user passwords.
- **Input Validation & Sanitization:** Strict request payload validation using Pydantic schemas. Text outputs are sanitized to prevent Cross-Site Scripting (XSS) and SQL/NoSQL Injection vulnerabilities.

---

## 6. Fault Tolerance, Reliability, and High Availability

- **No Single Point of Failure (SPOF):** Every single component is deployed in multi-region, multi-AZ active-active or active-passive configurations with automated failover policies.
- **Database Backups:** Daily snapshots of the sharded PostgreSQL database and Cassandra data directories are encrypted and shipped to remote cold storage (AWS S3 Glacier).
- **Graceful Degradation (Circuit Breakers):**
  - If the News Feed Generation Service experiences database connection timeouts, it falls back to serving stale cached feeds from Redis rather than failing completely.
  - If the Engagement Service is down, users can still view posts and feeds; only the count of likes and comments is temporarily frozen or hidden.
- **Data Durability:** Apache Kafka is configured with `acks=all` and replication factor of 3 to guarantee that events are safely written to multiple brokers before returning acknowledgment.
