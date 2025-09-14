# AWS Deployment Assistant

## Setup

1. Install Redis Stack (required for vector storage and caching):

**Why Redis Stack?** Redis Stack includes RediSearch for optimized vector similarity search, providing significantly better performance than manual search. It also includes RedisJSON, RedisGraph, and other useful modules.

```bash
# Recommended: Redis Stack with Docker
docker run -d --name redis-stack \
  -p 6379:6379 \
  -p 8001:8001 \
  -v redis-data:/data \
  redis/redis-stack:latest

# Alternative: Regular Redis (will use slower manual search)
docker run -d --name redis -p 6379:6379 -v redis-data:/data redis:latest
```

**Redis Stack Features:**
- ✅ **RediSearch**: Fast vector similarity search
- ✅ **RedisJSON**: JSON document storage  
- ✅ **RedisGraph**: Graph database capabilities
- ✅ **Web UI**: Management interface at http://localhost:8001

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Set up environment variables:
```bash
cp .env.example .env
# Edit .env with your API keys and Redis URL
```

4. Run the application:
```bash
streamlit run chat_ui.py
```

## Redis Management

Use `redis_manager.py` to manage your Redis vector store and embedding cache:

```bash
# Show help and available commands
python redis_manager.py help

# Check system status and statistics
python redis_manager.py stats

# Health check (verify Redis connection)
python redis_manager.py health

# Clear all data and start fresh
python redis_manager.py clear

# Reindex documents (without clearing cache)
python redis_manager.py reindex

# Full system test (clear + reindex + search test)
python redis_manager.py test
```

**Redis Manager Commands:**
- `stats` - Show document count, cache size, memory usage
- `health` - Verify Redis connections are working
- `clear` - Delete all vectors and cached embeddings  
- `reindex` - Reload documents from files
- `test` - Complete system validation

## Requirements

- **OpenAI API key** for document embeddings
- **Anthropic API key** for chat interface  
- **Redis server** for vector storage and embedding cache

## Features

- Interactive chat interface for AWS deployment questions
- RAG-based documentation search
- Architecture guidance and best practices
- Support for multiple file formats (PDF, Word, Excel, images)

## Document Structure

Place your company documents in:
```
docs/
├── aws_best_practices/     # AWS security, best practices
├── architecture_patterns/  # Design patterns, scalability
└── column6_design_docs/    # Company-specific documents (not committed)
```

Supported formats: .md, .pdf, .docx, .doc, .xlsx, .xls, .jpg, .jpeg, .png, .txt