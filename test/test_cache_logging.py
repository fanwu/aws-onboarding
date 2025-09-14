#!/usr/bin/env python3
"""
Test script to verify Redis embedding cache logging is working
"""
import asyncio
import logging
import os
from dotenv import load_dotenv
from redis_embedding_cache import RedisEmbeddingCache

# Load environment variables
load_dotenv()

# Configure logging to show INFO level
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

async def test_cache_logging():
    print("=== Testing Redis Embedding Cache Logging ===\n")
    
    cache = RedisEmbeddingCache()
    
    # Check Redis connection
    if not cache.health_check():
        print("❌ Redis connection failed. Make sure Redis is running on localhost:6379")
        return
    
    print("✅ Redis connection healthy\n")
    
    # Test text
    test_text = "What are AWS security best practices for production deployments?"
    
    print("=== Test 1: First Request (Should be CACHE MISS) ===")
    embedding1 = await cache.get_embedding(test_text)
    print(f"✅ Got embedding with {len(embedding1)} dimensions\n")
    
    print("=== Test 2: Second Request (Should be CACHE HIT) ===")
    embedding2 = await cache.get_embedding(test_text)
    print(f"✅ Got embedding with {len(embedding2)} dimensions\n")
    
    print("=== Test 3: Verify Embeddings Match ===")
    embeddings_match = embedding1 == embedding2
    print(f"✅ Embeddings identical: {embeddings_match}\n")
    
    print("=== Test 4: Cache Statistics ===")
    stats = cache.get_cache_stats()
    print(f"📊 Total cached embeddings: {stats['total_cached_embeddings']}")
    print(f"💾 Estimated cache size: {stats['estimated_memory_mb']:.2f} MB\n")
    
    print("=== Test 5: Different Text (Should be CACHE MISS) ===")
    different_text = "How to deploy microservices on AWS ECS?"
    embedding3 = await cache.get_embedding(different_text)
    print(f"✅ Got embedding with {len(embedding3)} dimensions\n")
    
    print("=== Test Complete ===")
    print("🎯 You should see CACHE HIT and CACHE MISS logs above")
    print("If you don't see detailed cache logs, check the logging configuration")

if __name__ == "__main__":
    asyncio.run(test_cache_logging())