# redis_vector_store.py
import redis
import json
import numpy as np
from typing import List, Dict, Any, Optional, Tuple
import os
import logging
from redis_embedding_cache import RedisEmbeddingCache

logger = logging.getLogger(__name__)

class RedisVectorStore:
    def __init__(self, redis_url: str = None, index_name: str = "document_vectors"):
        """Initialize Redis vector store"""
        if redis_url is None:
            redis_url = os.getenv('REDIS_URL', 'redis://localhost:6379')
        
        self.redis_client = redis.from_url(redis_url, decode_responses=False)  # Binary mode for vectors
        self.embedding_cache = RedisEmbeddingCache(redis_url)
        self.index_name = index_name
        self.vector_prefix = f"{index_name}:vector:"
        self.metadata_prefix = f"{index_name}:metadata:"
        self.index_prefix = f"{index_name}:index"
        
        logger.info(f"Redis vector store initialized: {index_name}")
        
        # Initialize Redis search index if not exists
        self._ensure_search_index()
    
    def _ensure_search_index(self):
        """Ensure Redis search index exists"""
        try:
            # Check if index exists
            try:
                self.redis_client.ft(self.index_name).info()
                logger.info(f"✅ Redis search index '{self.index_name}' already exists")
            except:
                # Create index if it doesn't exist
                logger.info(f"🔧 Creating Redis search index '{self.index_name}'...")
                
                # Use raw Redis commands to avoid import issues
                try:
                    from redis.commands.search.field import VectorField, TextField
                    from redis.commands.search.index_definition import IndexDefinition, IndexType
                    logger.info("✅ Using Redis Stack search (redis.commands.search)")
                except ImportError as e1:
                    try:
                        # Alternative import path for some Redis versions
                        from redis.commands.search import VectorField, TextField, IndexDefinition, IndexType
                        logger.info("✅ Using Redis Stack search (direct import)")
                    except ImportError as e2:
                        logger.error(f"❌ Redis Search imports failed:")
                        logger.error(f"   - Method 1: {e1}")
                        logger.error(f"   - Method 2: {e2}")
                        logger.error("💡 Solution: Make sure you're using Redis Stack, not regular Redis")
                        logger.error("   Run: docker run -d --name redis-stack -p 6379:6379 redis/redis-stack:latest")
                        raise ImportError("Redis Search not available - need Redis Stack")
                
                schema = [
                    TextField("content", weight=1.0),
                    TextField("source", weight=0.5),
                    TextField("title", weight=0.8),
                    VectorField("embedding",
                               "HNSW", {
                                   "TYPE": "FLOAT32",
                                   "DIM": 1536,  # OpenAI embedding dimension
                                   "DISTANCE_METRIC": "COSINE"
                               })
                ]
                
                # Create index definition based on available version
                if IndexType is not None:
                    definition = IndexDefinition(
                        prefix=[f"{self.vector_prefix}"],
                        index_type=IndexType.HASH
                    )
                    self.redis_client.ft(self.index_name).create_index(schema, definition=definition)
                    logger.info(f"✅ Created Redis search index '{self.index_name}' with IndexDefinition")
                else:
                    # Fallback for older versions
                    self.redis_client.ft(self.index_name).create_index(schema)
                    logger.info(f"✅ Created Redis search index '{self.index_name}' (legacy mode)")
                
        except Exception as e:
            logger.warning(f"⚠️ Could not create Redis search index: {e}")
            logger.info("📝 Note: Vector search will use basic similarity matching")
    
    async def add_documents(self, documents: List[Dict[str, Any]]) -> List[str]:
        """Add documents to vector store"""
        logger.info(f"📥 Adding {len(documents)} documents to vector store")
        
        doc_ids = []
        texts = [doc["content"] for doc in documents]
        
        # Get embeddings (with caching)
        embeddings = await self.embedding_cache.get_embeddings_batch(texts)
        
        # Store documents
        for i, (doc, embedding) in enumerate(zip(documents, embeddings)):
            doc_id = f"doc_{hash(doc['content'])}_{i}"
            doc_ids.append(doc_id)
            
            # Store vector and metadata
            vector_key = f"{self.vector_prefix}{doc_id}"
            metadata_key = f"{self.metadata_prefix}{doc_id}"
            
            # Prepare document data
            doc_data = {
                "content": doc["content"],
                "source": doc.get("source", "unknown"),
                "title": doc.get("title", "untitled"),
                "embedding": np.array(embedding, dtype=np.float32).tobytes()
            }
            
            # Store in Redis
            self.redis_client.hset(vector_key, mapping=doc_data)
            
            # Store additional metadata separately
            metadata = {
                "doc_id": doc_id,
                "content_length": len(doc["content"]),
                "embedding_dim": len(embedding)
            }
            self.redis_client.hset(metadata_key, mapping={
                k: json.dumps(v) if isinstance(v, (dict, list)) else str(v) 
                for k, v in metadata.items()
            })
            
            logger.debug(f"📄 Stored document: {doc_id}")
        
        logger.info(f"✅ Successfully added {len(doc_ids)} documents")
        return doc_ids
    
    async def similarity_search(self, query: str, k: int = 5) -> List[Dict[str, Any]]:
        """Search for similar documents"""
        logger.info(f"🔍 Searching for similar documents: '{query[:50]}...' (k={k})")
        
        # Get query embedding
        query_embedding = await self.embedding_cache.get_embedding(query)
        query_vector = np.array(query_embedding, dtype=np.float32)
        
        try:
            # Try Redis search first (if available)
            return await self._redis_search(query_vector, k)
        except Exception as e:
            logger.warning(f"⚠️ Redis search failed: {e}, falling back to manual search")
            return await self._manual_search(query_vector, k)
    
    async def _redis_search(self, query_vector: np.ndarray, k: int) -> List[Dict[str, Any]]:
        """Use Redis search for vector similarity"""
        from redis.commands.search.query import Query
        
        # Prepare vector query
        vector_bytes = query_vector.tobytes()
        
        # Create KNN query
        query = (
            Query(f"*=>[KNN {k} @embedding $vector AS score]")
            .sort_by("score")
            .return_fields("content", "source", "title", "score")
            .dialect(2)
        )
        
        # Execute search
        results = self.redis_client.ft(self.index_name).search(
            query, 
            query_params={"vector": vector_bytes}
        )
        
        # Format results
        documents = []
        for doc in results.docs:
            documents.append({
                "content": doc.content,
                "source": doc.source,
                "title": doc.title,
                "score": float(doc.score) if hasattr(doc, 'score') else 0.0
            })
        
        logger.info(f"🎯 Redis search returned {len(documents)} results")
        return documents
    
    async def _manual_search(self, query_vector: np.ndarray, k: int) -> List[Dict[str, Any]]:
        """Manual similarity search using cosine similarity"""
        logger.info("🔄 Performing manual similarity search")
        
        # Get all document keys
        vector_keys = self.redis_client.keys(f"{self.vector_prefix}*")
        
        similarities = []
        for key in vector_keys:
            try:
                # Get document data
                doc_data = self.redis_client.hgetall(key)
                if b'embedding' in doc_data:
                    # Deserialize embedding
                    doc_embedding = np.frombuffer(doc_data[b'embedding'], dtype=np.float32)
                    
                    # Calculate cosine similarity
                    similarity = self._cosine_similarity(query_vector, doc_embedding)
                    
                    similarities.append({
                        "key": key.decode('utf-8'),
                        "similarity": similarity,
                        "content": doc_data[b'content'].decode('utf-8'),
                        "source": doc_data[b'source'].decode('utf-8'),
                        "title": doc_data[b'title'].decode('utf-8')
                    })
            except Exception as e:
                logger.error(f"Error processing document {key}: {e}")
                continue
        
        # Sort by similarity and return top k
        similarities.sort(key=lambda x: x['similarity'], reverse=True)
        top_results = similarities[:k]
        
        # Format results
        documents = []
        for result in top_results:
            documents.append({
                "content": result["content"],
                "source": result["source"],
                "title": result["title"],
                "score": result["similarity"]
            })
        
        logger.info(f"🎯 Manual search returned {len(documents)} results")
        return documents
    
    def _cosine_similarity(self, a: np.ndarray, b: np.ndarray) -> float:
        """Calculate cosine similarity between two vectors"""
        return np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b))
    
    def get_stats(self) -> Dict[str, Any]:
        """Get vector store statistics"""
        vector_keys = self.redis_client.keys(f"{self.vector_prefix}*")
        metadata_keys = self.redis_client.keys(f"{self.metadata_prefix}*")
        
        stats = {
            "total_documents": len(vector_keys),
            "total_metadata": len(metadata_keys),
            "index_name": self.index_name,
            "vector_prefix": self.vector_prefix,
            "metadata_prefix": self.metadata_prefix
        }
        
        logger.info(f"📊 Vector store stats: {stats}")
        return stats
    
    def clear_index(self) -> int:
        """Clear all documents from the index"""
        vector_keys = self.redis_client.keys(f"{self.vector_prefix}*")
        metadata_keys = self.redis_client.keys(f"{self.metadata_prefix}*")
        
        total_deleted = 0
        if vector_keys:
            total_deleted += self.redis_client.delete(*vector_keys)
        if metadata_keys:
            total_deleted += self.redis_client.delete(*metadata_keys)
        
        logger.info(f"🗑️ Cleared vector index: deleted {total_deleted} keys")
        return total_deleted
    
    def health_check(self) -> bool:
        """Check if Redis vector store is healthy"""
        try:
            self.redis_client.ping()
            cache_healthy = self.embedding_cache.health_check()
            
            if cache_healthy:
                logger.info("✅ Redis vector store healthy")
                return True
            else:
                logger.error("❌ Redis vector store unhealthy (cache issue)")
                return False
                
        except Exception as e:
            logger.error(f"❌ Redis vector store unhealthy: {e}")
            return False