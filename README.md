# AWS Deployment Assistant

## Setup

1. Install Redis (required for vector storage and caching):
```bash
# macOS
brew install redis
brew services start redis

# Ubuntu/Debian
sudo apt-get install redis-server
sudo systemctl start redis-server

# Or use Docker
docker run -d -p 6379:6379 redis:latest
```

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