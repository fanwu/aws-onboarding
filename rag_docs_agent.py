# rag_docs_agent.py
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.document_loaders import DirectoryLoader, TextLoader
from langchain_community.document_loaders import PyPDFLoader, UnstructuredWordDocumentLoader
from langchain_community.document_loaders import UnstructuredExcelLoader, UnstructuredImageLoader
from langchain_community.document_loaders import UnstructuredMarkdownLoader
import os
from pathlib import Path
from redis_vector_store import RedisVectorStore
from redis_embedding_cache import RedisEmbeddingCache
import logging

logger = logging.getLogger(__name__)

class DocumentationRAGAgent:
    def __init__(self, docs_directory: str, redis_url: str = None):
        self.docs_directory = docs_directory
        self.redis_url = redis_url or os.getenv('REDIS_URL', 'redis://localhost:6379')
        self.vector_store = RedisVectorStore(self.redis_url, "docs_index")
        self.embedding_cache = RedisEmbeddingCache(self.redis_url)
        
        logger.info(f"📚 DocumentationRAGAgent initialized with docs: {docs_directory}")
        logger.info(f"🔗 Redis URL: {self.redis_url}")
        
        # Note: setup_vectorstore() will be called async later
    
    async def setup_vectorstore(self):
        """Load and index all documentation into Redis"""
        logger.info("🔧 Setting up Redis vector store with documents...")
        
        # Check if we already have documents in Redis
        stats = self.vector_store.get_stats()
        if stats['total_documents'] > 0:
            logger.info(f"📊 Found {stats['total_documents']} existing documents in Redis")
            logger.info("⏭️ Skipping document loading (already indexed)")
            logger.info("💡 To reindex, call clear_and_reindex() method")
            return
        
        # Load different document types
        loaders = []
        
        # Add loaders for each directory with multiple file formats
        doc_dirs = [
            "aws_best_practices",
            "architecture_patterns", 
            "column6_design_docs"
        ]
        
        logger.info(f"📂 Scanning document directories: {doc_dirs}")
        
        for doc_dir in doc_dirs:
            dir_path = f"{self.docs_directory}/{doc_dir}"
            if os.path.exists(dir_path):
                logger.info(f"📁 Processing directory: {dir_path}")
                # Markdown files
                loaders.append(DirectoryLoader(dir_path, glob="**/*.md", loader_cls=UnstructuredMarkdownLoader))
                # PDF files
                loaders.append(DirectoryLoader(dir_path, glob="**/*.pdf", loader_cls=PyPDFLoader))
                # Word documents
                loaders.append(DirectoryLoader(dir_path, glob="**/*.docx", loader_cls=UnstructuredWordDocumentLoader))
                loaders.append(DirectoryLoader(dir_path, glob="**/*.doc", loader_cls=UnstructuredWordDocumentLoader))
                # Excel files
                loaders.append(DirectoryLoader(dir_path, glob="**/*.xlsx", loader_cls=UnstructuredExcelLoader))
                loaders.append(DirectoryLoader(dir_path, glob="**/*.xls", loader_cls=UnstructuredExcelLoader))
                # Image files (temporarily disabled due to complex dependencies)
                # loaders.append(DirectoryLoader(dir_path, glob="**/*.jpg", loader_cls=UnstructuredImageLoader))
                # loaders.append(DirectoryLoader(dir_path, glob="**/*.jpeg", loader_cls=UnstructuredImageLoader))
                # loaders.append(DirectoryLoader(dir_path, glob="**/*.png", loader_cls=UnstructuredImageLoader))
                # Text files
                loaders.append(DirectoryLoader(dir_path, glob="**/*.txt", loader_cls=TextLoader))
            else:
                logger.warning(f"⚠️ Directory does not exist: {dir_path}")
        
        # Load documents
        logger.info(f"📄 Loading documents with {len(loaders)} loaders...")
        documents = []
        for i, loader in enumerate(loaders):
            try:
                loaded_docs = loader.load()
                documents.extend(loaded_docs)
                logger.info(f"✅ Loader {i+1}/{len(loaders)}: loaded {len(loaded_docs)} documents")
            except Exception as e:
                logger.error(f"❌ Loader {i+1}/{len(loaders)} failed: {e}")
                continue
        
        logger.info(f"📚 Total documents loaded: {len(documents)}")
        
        if not documents:
            logger.warning("⚠️ No documents found to index!")
            return
        
        # Split documents into chunks
        logger.info("✂️ Splitting documents into chunks...")
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200,
            separators=["\n\n", "\n", " ", ""]
        )
        
        splits = text_splitter.split_documents(documents)
        logger.info(f"📝 Created {len(splits)} document chunks")
        
        # Convert to format expected by Redis vector store
        redis_docs = []
        for split in splits:
            redis_docs.append({
                "content": split.page_content,
                "source": split.metadata.get('source', 'unknown'),
                "title": split.metadata.get('title', 'untitled')
            })
        
        # Add documents to Redis vector store
        logger.info("🚀 Adding documents to Redis vector store...")
        doc_ids = await self.vector_store.add_documents(redis_docs)
        logger.info(f"✅ Successfully indexed {len(doc_ids)} documents in Redis")
        
        # Show final stats
        self.vector_store.get_stats()
        self.embedding_cache.get_cache_stats()
    
    async def search_documentation(self, query: str, k: int = 5):
        """Search relevant documentation using Redis vector store"""
        logger.info(f"🔍 Searching documentation for: '{query[:100]}...'")
        
        try:
            # Use Redis vector store for similarity search
            docs = await self.vector_store.similarity_search(query, k=k)
            
            logger.info(f"📄 Found {len(docs)} relevant documents")
            
            # Log search results
            for i, doc in enumerate(docs):
                score = doc.get('score', 0.0)
                source = doc.get('source', 'unknown')
                logger.info(f"📋 Result {i+1}: {source} (score: {score:.4f})")
            
            return {
                "success": True,
                "documents": docs,
                "query": query,
                "total_results": len(docs)
            }
            
        except Exception as e:
            logger.error(f"❌ Search failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "query": query
            }
    
    async def get_architectural_guidance(self, app_type: str, requirements: list):
        """Get specific architectural recommendations"""
        
        query = f"architecture patterns for {app_type} applications with requirements: {', '.join(requirements)}"
        
        docs = await self.search_documentation(query)
        
        if docs["success"]:
            return {
                "success": True,
                "recommendations": docs["documents"],
                "summary": self.summarize_architectural_guidance(docs["documents"])
            }
        
        return docs
    
    def summarize_architectural_guidance(self, documents):
        """Summarize multiple documents into actionable guidance"""
        logger.info(f"📝 Summarizing guidance from {len(documents)} documents")
        
        content = "\n".join([doc["content"] for doc in documents])
        
        # You could use Claude here to summarize
        summary = f"Based on {len(documents)} documentation sources, here are the key architectural recommendations..."
        
        logger.info(f"✅ Generated summary ({len(summary)} characters)")
        return summary
    
    async def clear_and_reindex(self):
        """Clear Redis vector store and reindex all documents"""
        logger.info("🗑️ Clearing existing vector store and reindexing...")
        
        # Clear vector store
        self.vector_store.clear_index()
        
        # Clear embedding cache
        self.embedding_cache.clear_cache()
        
        # Reindex documents
        await self.setup_vectorstore()
        
        logger.info("✅ Reindexing completed")
    
    def get_system_stats(self):
        """Get comprehensive system statistics"""
        vector_stats = self.vector_store.get_stats()
        cache_stats = self.embedding_cache.get_cache_stats()
        
        return {
            "vector_store": vector_stats,
            "embedding_cache": cache_stats,
            "docs_directory": self.docs_directory,
            "redis_url": self.redis_url
        }
    
    def health_check(self):
        """Check system health"""
        vector_healthy = self.vector_store.health_check()
        cache_healthy = self.embedding_cache.health_check()
        
        return {
            "vector_store_healthy": vector_healthy,
            "embedding_cache_healthy": cache_healthy,
            "overall_healthy": vector_healthy and cache_healthy
        }