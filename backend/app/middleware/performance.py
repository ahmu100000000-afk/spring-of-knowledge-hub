"""
Performance Optimization Middleware for FastAPI
Implements caching, response compression, and performance monitoring
"""

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from typing import Callable, Optional, Dict, Any
import time
import hashlib
import json
import asyncio
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)

class ResponseCache:
    """Simple in-memory cache for API responses"""

    def __init__(self, ttl_seconds: int = 300):
        self.cache: Dict[str, Dict[str, Any]] = {}
        self.ttl = ttl_seconds
        self._lock = asyncio.Lock()

    async def get(self, key: str) -> Optional[Dict[str, Any]]:
        """Get cached response if not expired"""
        async with self._lock:
            if key in self.cache:
                entry = self.cache[key]
                if datetime.now() < entry['expires']:
                    return entry['data']
                else:
                    del self.cache[key]
            return None

    async def set(self, key: str, data: Dict[str, Any], ttl: Optional[int] = None):
        """Cache response with expiration"""
        ttl = ttl or self.ttl
        async with self._lock:
            self.cache[key] = {
                'data': data,
                'expires': datetime.now() + timedelta(seconds=ttl)
            }

    async def clear_expired(self):
        """Remove expired entries"""
        async with self._lock:
            now = datetime.now()
            expired_keys = [k for k, v in self.cache.items() if now >= v['expires']]
            for key in expired_keys:
                del self.cache[key]

# Global cache instance
response_cache = ResponseCache()

class PerformanceMiddleware(BaseHTTPMiddleware):
    """
    Middleware for performance optimization:
    - Response caching for GET requests
    - Request/response timing
    - Performance metrics collection
    """

    # Endpoints to cache (with TTL in seconds)
    CACHEABLE_ENDPOINTS = {
        "/students": 300,
        "/teachers": 300,
        "/classes": 300,
        "/grade-levels": 600,
        "/branches": 600,
        "/subjects": 600,
        "/stats/dashboard": 60,
        "/inventory": 300,
        "/academic-calendar": 600,
    }

    # Endpoints that should never be cached
    NEVER_CACHE = {
        "/users/login",
        "/users/logout",
        "/users/register",
        "/payments",
        "/attendance",
        "/exam-results",
    }

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # Start timing
        start_time = time.time()

        # Check if this is a cacheable GET request
        if request.method == "GET" and self._should_cache(request.url.path):
            cache_key = self._get_cache_key(request)

            # Try to get from cache
            cached_response = await response_cache.get(cache_key)
            if cached_response:
                # Add cache headers
                response = JSONResponse(
                    content=cached_response,
                    headers={
                        "X-Cache": "HIT",
                        "X-Response-Time": f"{(time.time() - start_time) * 1000:.2f}ms"
                    }
                )
                return response

        # Process request
        response = await call_next(request)

        # Calculate response time
        response_time = (time.time() - start_time) * 1000

        # Add performance headers
        response.headers["X-Response-Time"] = f"{response_time:.2f}ms"

        # Cache successful GET responses
        if (request.method == "GET" and
            response.status_code == 200 and
            self._should_cache(request.url.path)):

            # Read response body
            body = b""
            async for chunk in response.body_iterator:
                body += chunk

            # Parse and cache
            try:
                data = json.loads(body)
                cache_key = self._get_cache_key(request)
                ttl = self.CACHEABLE_ENDPOINTS.get(request.url.path, 300)
                await response_cache.set(cache_key, data, ttl)

                # Create new response with cache header
                response = JSONResponse(
                    content=data,
                    status_code=response.status_code,
                    headers={
                        **dict(response.headers),
                        "X-Cache": "MISS",
                        "Cache-Control": f"public, max-age={ttl}"
                    }
                )
            except Exception as e:
                logger.error(f"Failed to cache response: {e}")
                # Return original response body
                return Response(
                    content=body,
                    status_code=response.status_code,
                    headers=dict(response.headers),
                    media_type=response.media_type
                )

        # Log slow requests
        if response_time > 500:  # Log requests slower than 500ms
            logger.warning(
                f"Slow request: {request.method} {request.url.path} "
                f"took {response_time:.2f}ms"
            )

        return response

    def _should_cache(self, path: str) -> bool:
        """Check if endpoint should be cached"""
        # Never cache certain endpoints
        for never_cache_path in self.NEVER_CACHE:
            if path.startswith(never_cache_path):
                return False

        # Check if in cacheable list
        for cacheable_path in self.CACHEABLE_ENDPOINTS:
            if path.startswith(cacheable_path):
                return True

        return False

    def _get_cache_key(self, request: Request) -> str:
        """Generate cache key from request"""
        # Include query parameters in cache key
        key_parts = [
            request.url.path,
            str(dict(request.query_params)),
            request.headers.get("authorization", "")[:20]  # Include user context
        ]

        key_string = "|".join(key_parts)
        return hashlib.md5(key_string.encode()).hexdigest()


class BulkOperationOptimizer:
    """Optimize bulk operations with batching and parallel processing"""

    @staticmethod
    async def process_in_batches(items: list, processor: Callable, batch_size: int = 100):
        """Process items in batches for better performance"""
        results = []

        for i in range(0, len(items), batch_size):
            batch = items[i:i + batch_size]

            # Process batch in parallel
            batch_tasks = [processor(item) for item in batch]
            batch_results = await asyncio.gather(*batch_tasks, return_exceptions=True)

            # Filter out exceptions and add successful results
            for result in batch_results:
                if not isinstance(result, Exception):
                    results.append(result)
                else:
                    logger.error(f"Batch processing error: {result}")

        return results

    @staticmethod
    async def bulk_insert_optimized(collection, documents: list, batch_size: int = 500):
        """Optimized bulk insert with batching"""
        total = len(documents)
        inserted = 0

        for i in range(0, total, batch_size):
            batch = documents[i:i + batch_size]

            try:
                result = await collection.insert_many(batch)
                inserted += len(result.inserted_ids)
            except Exception as e:
                logger.error(f"Bulk insert error: {e}")
                # Try inserting one by one for this batch
                for doc in batch:
                    try:
                        await collection.insert_one(doc)
                        inserted += 1
                    except Exception as inner_e:
                        logger.error(f"Single insert error: {inner_e}")

        return inserted


class DatabaseQueryOptimizer:
    """Optimize database queries with indexing hints and query optimization"""

    @staticmethod
    def optimize_student_query(query: dict, projection: dict = None) -> tuple:
        """Optimize student collection queries"""
        optimized_query = query.copy()

        # Suggest index usage for common queries
        if "branch_id" in query and "is_active" in query:
            # Compound index on branch_id and is_active
            hint = {"branch_id": 1, "is_active": 1}
        elif "branch_id" in query:
            hint = {"branch_id": 1}
        elif "student_code" in query:
            hint = {"student_code": 1}
        else:
            hint = None

        # Optimize projection
        if not projection:
            # Default projection excludes large fields if not needed
            projection = {
                "medical_history": 0,
                "disciplinary_records": 0,
                "additional_notes": 0
            }

        return optimized_query, projection, hint

    @staticmethod
    def optimize_pagination(skip: int, limit: int) -> tuple:
        """Optimize pagination parameters"""
        # Limit maximum page size for performance
        max_limit = 100
        optimized_limit = min(limit, max_limit)

        # Warn about deep pagination
        if skip > 10000:
            logger.warning(f"Deep pagination detected: skip={skip}. Consider using cursor-based pagination.")

        return skip, optimized_limit


# Background task to clean expired cache entries
async def cache_cleanup_task():
    """Periodic task to clean expired cache entries"""
    while True:
        await asyncio.sleep(300)  # Run every 5 minutes
        await response_cache.clear_expired()
        logger.info(f"Cache cleanup: {len(response_cache.cache)} entries remaining")