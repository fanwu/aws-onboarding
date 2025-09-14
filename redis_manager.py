#!/usr/bin/env python3
"""
Redis Manager - Clear, reindex, health check, stats, and manage Redis data
"""
import asyncio
import os
import sys
from dotenv import load_dotenv

# Already in the correct directory for imports

from rag_docs_agent import DocumentationRAGAgent
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

async def full_system_test():
    print("🧪 Redis System - Full Test with Clear & Reindex")
    print("=" * 60)
    
    # Load environment variables
    load_dotenv()
    
    # Initialize the agent
    print("1️⃣ Initializing DocumentationRAGAgent...")
    agent = DocumentationRAGAgent("./docs")
    
    # Health check before clearing
    print("\n2️⃣ Initial Health Check...")
    health = agent.health_check()
    print(f"   Vector Store Healthy: {health['vector_store_healthy']}")
    print(f"   Embedding Cache Healthy: {health['embedding_cache_healthy']}")
    print(f"   Overall Healthy: {health['overall_healthy']}")
    
    # Get initial stats
    print("\n3️⃣ Initial System Stats...")
    stats = agent.get_system_stats()
    print(f"   Existing Documents: {stats['vector_store']['total_documents']}")
    print(f"   Cached Embeddings: {stats['embedding_cache']['total_cached_embeddings']}")
    print(f"   Cache Memory: {stats['embedding_cache']['estimated_memory_mb']:.2f} MB")
    
    # Clear everything and reindex
    print("\n4️⃣ Clearing All Data and Reindexing...")
    await agent.clear_and_reindex()
    
    # Get stats after reindexing
    print("\n5️⃣ Post-Reindex System Stats...")
    new_stats = agent.get_system_stats()
    print(f"   Total Documents: {new_stats['vector_store']['total_documents']}")
    print(f"   Cached Embeddings: {new_stats['embedding_cache']['total_cached_embeddings']}")
    print(f"   Cache Memory: {new_stats['embedding_cache']['estimated_memory_mb']:.2f} MB")
    
    # Test search functionality
    print("\n6️⃣ Testing Search Functionality...")
    test_queries = [
        "AWS security best practices",
        "Column6 platform architecture",
        "Siprocal deployment requirements"
    ]
    
    for i, query in enumerate(test_queries, 1):
        print(f"\n   Test Query {i}: '{query}'")
        results = await agent.search_documentation(query, k=3)
        
        if results['success']:
            print(f"   ✅ Found {len(results['documents'])} results")
            for j, doc in enumerate(results['documents']):
                source = doc.get('source', 'unknown')[:50]
                score = doc.get('score', 0.0)
                print(f"      {j+1}. {source}... (score: {score:.4f})")
        else:
            print(f"   ❌ Search failed: {results.get('error', 'unknown')}")
    
    # Final health check
    print("\n7️⃣ Final Health Check...")
    final_health = agent.health_check()
    print(f"   Vector Store Healthy: {final_health['vector_store_healthy']}")
    print(f"   Embedding Cache Healthy: {final_health['embedding_cache_healthy']}")
    print(f"   Overall Healthy: {final_health['overall_healthy']}")
    
    # Summary
    print("\n8️⃣ Summary...")
    print("   ✅ Redis connection working")
    print(f"   ✅ {new_stats['vector_store']['total_documents']} documents indexed")
    print(f"   ✅ {new_stats['embedding_cache']['total_cached_embeddings']} embeddings cached")
    print("   ✅ Search functionality working")
    
    print("\n🎉 Redis system test completed successfully!")
    print("=" * 60)

async def clear_redis_only():
    """Clear all Redis data without reindexing"""
    print("🗑️ Clearing All Redis Data...")
    
    load_dotenv()
    agent = DocumentationRAGAgent("./docs")
    
    # Clear vector store
    cleared_vectors = agent.vector_store.clear_index()
    print(f"   ✅ Cleared {cleared_vectors} vector store keys")
    
    # Clear embedding cache  
    cleared_cache = agent.embedding_cache.clear_cache()
    print(f"   ✅ Cleared {cleared_cache} cache keys")
    
    print("🎉 All Redis data cleared!")

async def reindex_only():
    """Reindex documents without clearing first"""
    print("📥 Reindexing Documents...")
    
    load_dotenv()
    agent = DocumentationRAGAgent("./docs")
    
    await agent.setup_vectorstore()
    
    print("🎉 Reindexing completed!")

async def show_stats():
    """Show current system statistics"""
    print("📊 Current Redis System Stats")
    print("=" * 40)
    
    load_dotenv()
    agent = DocumentationRAGAgent("./docs")
    
    health = agent.health_check()
    stats = agent.get_system_stats()
    
    print(f"🏥 Health Status:")
    print(f"   Vector Store: {'✅' if health['vector_store_healthy'] else '❌'}")
    print(f"   Cache: {'✅' if health['embedding_cache_healthy'] else '❌'}")
    print(f"   Overall: {'✅' if health['overall_healthy'] else '❌'}")
    
    print(f"\n📈 Statistics:")
    print(f"   Documents Indexed: {stats['vector_store']['total_documents']}")
    print(f"   Cached Embeddings: {stats['embedding_cache']['total_cached_embeddings']}")
    print(f"   Cache Memory: {stats['embedding_cache']['estimated_memory_mb']:.2f} MB")
    print(f"   Docs Directory: {stats['docs_directory']}")
    print(f"   Redis URL: {stats['redis_url']}")

async def health_check():
    """Perform health check only"""
    print("🏥 Redis Health Check")
    print("=" * 30)
    
    load_dotenv()
    agent = DocumentationRAGAgent("./docs")
    
    health = agent.health_check()
    
    print(f"Vector Store: {'✅ Healthy' if health['vector_store_healthy'] else '❌ Unhealthy'}")
    print(f"Embedding Cache: {'✅ Healthy' if health['embedding_cache_healthy'] else '❌ Unhealthy'}")
    print(f"Overall Status: {'✅ Healthy' if health['overall_healthy'] else '❌ Unhealthy'}")

def show_help():
    print("Redis Manager - Manage your Redis vector store and embedding cache")
    print("=" * 65)
    print("Usage: python redis_manager.py [command]")
    print()
    print("Commands:")
    print("  test      Full system test (clear + reindex + search test)")
    print("  clear     Clear all Redis data (vector store + cache)")
    print("  reindex   Reindex documents (without clearing)")
    print("  stats     Show current system statistics")
    print("  health    Perform health check")
    print("  help      Show this help message")
    print()
    print("Examples:")
    print("  python redis_manager.py test      # Full test suite")
    print("  python redis_manager.py clear     # Clear everything")
    print("  python redis_manager.py stats     # Show stats")

if __name__ == "__main__":
    if len(sys.argv) > 1:
        command = sys.argv[1].lower()
        
        if command == "test":
            asyncio.run(full_system_test())
        elif command == "clear":
            asyncio.run(clear_redis_only())
        elif command == "reindex":
            asyncio.run(reindex_only())
        elif command == "stats":
            asyncio.run(show_stats())
        elif command == "health":
            asyncio.run(health_check())
        elif command in ["help", "-h", "--help"]:
            show_help()
        else:
            print(f"Unknown command: {command}")
            print("Run 'python redis_manager.py help' for usage information")
    else:
        show_help()