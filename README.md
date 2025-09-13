# AWS Deployment Assistant

## Setup

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Set up environment variables:
```bash
cp .env.example .env
# Edit .env with your API keys
```

3. Run the application:
```bash
streamlit run chat_ui.py
```

## API Keys Required

- OpenAI API key for document embeddings
- Anthropic API key for chat interface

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