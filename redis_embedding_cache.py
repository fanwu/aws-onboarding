# redis_embedding_cache.py
import redis
import json
import hashlib
import numpy as np
from typing import List, Optional, Dict, Any
import os
from langchain_openai import OpenAIEmbeddings
import logging

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class RedisEmbeddingCache:
    def __init__(self, redis_url: str = None):
        """Initialize Redis embedding cache"""
        if redis_url is None:
            redis_url = os.getenv('REDIS_URL', 'redis://localhost:6379')
        
        self.redis_client = redis.from_url(redis_url, decode_responses=True)
        self.embedding_model = OpenAIEmbeddings()
        self.cache_prefix = "embedding_cache:"
        self.ttl = 7 * 24 * 60 * 60  # 7 days in seconds
        
        logger.info(f"Redis embedding cache initialized with URL: {redis_url}")
    
    def _generate_cache_key(self, text: str) -> str:
        """Generate consistent cache key for text"""
        # Use SHA-256 hash of the text as cache key
        text_hash = hashlib.sha256(text.encode('utf-8')).hexdigest()
        cache_key = f"{self.cache_prefix}{text_hash}"
        logger.debug(f"Generated cache key: {cache_key} for text: {text[:50]}...")
        return cache_key
    
    def _serialize_embedding(self, embedding: List[float]) -> str:
        """Serialize embedding vector for Redis storage"""
        return json.dumps(embedding)
    
    def _deserialize_embedding(self, data: str) -> List[float]:
        """Deserialize embedding vector from Redis"""
        return json.loads(data)
    
    async def get_embedding(self, text: str) -> List[float]:
        """Get embedding with caching"""
        cache_key = self._generate_cache_key(text)
        
        # Try to get from cache first
        try:
            cached_embedding = self.redis_client.get(cache_key)
            if cached_embedding:
                logger.info(f"🎯 CACHE HIT: Found cached embedding for key: {cache_key}")
                logger.info(f"📄 Text preview: {text[:100]}...")
                return self._deserialize_embedding(cached_embedding)
            else:
                logger.info(f"❌ CACHE MISS: No cached embedding found for key: {cache_key}")
                logger.info(f"📄 Text preview: {text[:100]}...")
        except Exception as e:
            logger.error(f"Cache read error for key {cache_key}: {e}")
        
        # If not in cache, compute embedding
        logger.info(f"🔄 Computing new embedding for text: {text[:100]}...")
        embedding = await self.embedding_model.aembed_query(text)
        
        # Store in cache
        try:
            serialized = self._serialize_embedding(embedding)
            self.redis_client.setex(cache_key, self.ttl, serialized)
            logger.info(f"💾 CACHE STORED: Saved embedding to key: {cache_key}")
        except Exception as e:
            logger.error(f"Cache write error for key {cache_key}: {e}")
        
        return embedding
    
    async def get_embeddings_batch(self, texts: List[str]) -> List[List[float]]:
        """Get multiple embeddings with batch caching"""
        logger.info(f"🔢 Processing batch of {len(texts)} texts for embeddings")
        
        embeddings = []
        uncached_texts = []
        uncached_indices = []
        cache_hits = 0
        cache_misses = 0
        
        # Check cache for each text
        for i, text in enumerate(texts):
            cache_key = self._generate_cache_key(text)
            try:
                cached_embedding = self.redis_client.get(cache_key)
                if cached_embedding:
                    embeddings.append(self._deserialize_embedding(cached_embedding))
                    cache_hits += 1
                    logger.info(f"🎯 BATCH CACHE HIT [{i+1}/{len(texts)}]: {cache_key}")
                else:
                    embeddings.append(None)
                    uncached_texts.append(text)
                    uncached_indices.append(i)
                    cache_misses += 1
                    logger.info(f"❌ BATCH CACHE MISS [{i+1}/{len(texts)}]: {cache_key}")
            except Exception as e:
                logger.error(f"Cache read error for batch item {i}: {e}")
                embeddings.append(None)
                uncached_texts.append(text)
                uncached_indices.append(i)
                cache_misses += 1
        
        logger.info(f"📊 BATCH CACHE STATS: {cache_hits} hits, {cache_misses} misses")
        
        # Compute embeddings for uncached texts
        if uncached_texts:
            logger.info(f"🔄 Computing {len(uncached_texts)} new embeddings...")
            new_embeddings = await self.embedding_model.aembed_documents(uncached_texts)
            
            # Store new embeddings in cache and update results
            for idx, embedding in zip(uncached_indices, new_embeddings):
                embeddings[idx] = embedding
                
                # Cache the new embedding
                try:
                    cache_key = self._generate_cache_key(texts[idx])
                    serialized = self._serialize_embedding(embedding)
                    self.redis_client.setex(cache_key, self.ttl, serialized)
                    logger.info(f"💾 BATCH CACHE STORED: {cache_key}")
                except Exception as e:
                    logger.error(f"Cache write error for batch item {idx}: {e}")
        
        return embeddings
    
    def clear_cache(self) -> int:
        """Clear all cached embeddings"""
        keys = self.redis_client.keys(f"{self.cache_prefix}*")
        if keys:
            deleted = self.redis_client.delete(*keys)
            logger.info(f"🗑️ CACHE CLEARED: Deleted {deleted} cached embeddings")
            return deleted
        else:
            logger.info("🗑️ CACHE CLEAR: No cached embeddings to delete")
            return 0
    
    def get_cache_stats(self) -> Dict[str, Any]:
        """Get cache statistics"""
        keys = self.redis_client.keys(f"{self.cache_prefix}*")
        total_keys = len(keys)
        
        # Sample a few keys to estimate memory usage
        sample_size = min(10, total_keys)
        total_memory = 0
        
        if sample_size > 0:
            sample_keys = keys[:sample_size]
            for key in sample_keys:
                try:
                    memory = self.redis_client.memory_usage(key)
                    if memory:
                        total_memory += memory
                except:
                    pass
            
            avg_memory = total_memory / sample_size if sample_size > 0 else 0
            estimated_total = avg_memory * total_keys
        else:
            estimated_total = 0
        
        stats = {
            "total_cached_embeddings": total_keys,
            "estimated_memory_bytes": estimated_total,
            "estimated_memory_mb": estimated_total / (1024 * 1024) if estimated_total > 0 else 0,
            "cache_prefix": self.cache_prefix,
            "ttl_seconds": self.ttl
        }
        
        logger.info(f"📈 CACHE STATS: {stats}")
        return stats
    
    def health_check(self) -> bool:
        """Check if Redis connection is healthy"""
        try:
            self.redis_client.ping()
            logger.info("✅ Redis connection healthy")
            return True
        except Exception as e:
            logger.error(f"❌ Redis connection failed: {e}")
            return False