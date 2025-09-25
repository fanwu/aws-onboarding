# Testing Guide

This document explains how to run tests for the AWS Onboarding System using pytest.

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Run all tests
python run_tests.py

# Or use pytest directly
pytest test/ -v
```

## Test Categories

### 🎭 Orchestrator Tests (`test_combined_onboarding_system.py`)
Tests the main system integration including:
- LLM intent analysis
- End-to-end conversation flow  
- MCP integration
- Fallback behavior

```bash
pytest test/test_combined_onboarding_system.py -v
```

### 🗑️ Deletion Workflow Tests (`test_combined_onboarding_system_deletion_*.py`)
Tests safe S3 bucket deletion workflow:
- Multi-step confirmation process
- User confirmation handling
- Cancellation options
- UI integration for deletion

```bash
pytest test/test_combined_onboarding_system_deletion_workflow.py -v
pytest -m deletion  # Run all deletion tests
```

### 🔌 MCP Server Tests (`test_aws_mcp_server.py`)  
Tests AWS Cloud Control API integration:
- AWS credentials validation
- S3 bucket listing
- EC2 instance listing
- MCP tool registration and execution

```bash
pytest test/test_aws_mcp_server.py -v
```

### 📡 MCP Client Tests (`test_aws_mcp_client.py`)
Tests client-server communication:
- MCP client creation
- JSON-RPC communication
- Server lifecycle management

```bash
pytest test/test_aws_mcp_client.py -v
```

### 💾 Redis Cache Tests (`test_redis_embedding_cache.py`)
Tests Redis embedding cache functionality:
- Cache hit/miss logging
- Embedding storage and retrieval
- Cache statistics

```bash
pytest test/test_redis_embedding_cache.py -v
```

### 🖥️ UI Tests (`test_chat_ui.py`)
Tests Streamlit interface (requires browser):
- UI loading and interaction
- Synchronization between requests
- Real-time conversation flow

```bash
pytest test/test_chat_ui.py -v -m ui
```

## Test Runners

### Simple Test Runner
```bash
# Run all tests with nice output
python run_tests.py

# Run only fast tests (skip slow integration tests)
python run_tests.py --fast

# Run only AWS integration tests
python run_tests.py --aws

# Run only UI tests
python run_tests.py --ui

# Run orchestrator tests
python run_tests.py --orchestrator

# Run MCP tests
python run_tests.py --mcp

# Run deletion workflow tests
python run_tests.py --deletion
```

### Direct Pytest Usage
```bash
# Basic usage
pytest test/ -v                    # All tests, verbose
pytest test/ -x                    # Stop on first failure  
pytest test/ --tb=short           # Shorter error traces

# Filter by test name
pytest -k "intent"                # Tests with "intent" in name
pytest -k "not slow"              # Skip slow tests

# Filter by markers
pytest -m aws                     # Only AWS integration tests
pytest -m "not slow"              # Skip slow tests
pytest -m ui                      # Only UI tests
pytest -m deletion                # Only deletion workflow tests

# Specific test files
pytest test/test_combined_onboarding_system.py  # Orchestrator tests
pytest test/test_redis_embedding_cache.py       # Redis cache tests
pytest test/test_combined_onboarding_system.py::test_llm_intent_analysis  # Single test

# Debug options
pytest -s                         # Don't capture output (see prints)
pytest -v --tb=long              # Verbose with full tracebacks
pytest --lf                       # Run only last failed tests
pytest --ff                       # Run failed tests first
```

## Test Results and Output

### Pytest Output Example
```
$ pytest test/ -v

test/test_combined_onboarding_system.py::test_llm_intent_analysis PASSED  [20%]
test/test_combined_onboarding_system.py::test_end_to_end_conversation PASSED  [40%]
test/test_aws_mcp_server.py::test_aws_credentials PASSED  [60%]
test/test_aws_mcp_server.py::test_list_s3_buckets PASSED  [80%]
test/test_redis_embedding_cache.py::test_cache_logging PASSED  [100%]

======================= 5 passed in 15.23s =======================
```

### Test Markers
Tests are marked with categories for easy filtering:

- `@pytest.mark.slow` - Slow tests that can be skipped for quick runs
- `@pytest.mark.aws` - Tests requiring AWS credentials
- `@pytest.mark.ui` - Tests requiring browser/UI components  
- `@pytest.mark.integration` - Integration tests
- `@pytest.mark.deletion` - Deletion workflow tests

## Environment Setup

### Required Environment Variables
```bash
# AWS credentials
AWS_ACCESS_KEY_ID=your_access_key
AWS_SECRET_ACCESS_KEY=your_secret_key
AWS_DEFAULT_REGION=us-east-1

# API keys
ANTHROPIC_API_KEY=your_anthropic_key
OPENAI_API_KEY=your_openai_key

# Redis (for document tests)
REDIS_URL=redis://localhost:6379
```

### Required Services
1. **Redis Server** - For document indexing tests
   ```bash
   # macOS
   brew install redis
   brew services start redis
   
   # Ubuntu/Debian
   sudo apt install redis-server
   sudo systemctl start redis
   ```

2. **Chrome/Chromedriver** - For UI tests
   ```bash
   # macOS
   brew install chromedriver
   
   # Ubuntu/Debian  
   sudo apt install chromium-browser chromium-chromedriver
   ```

## Troubleshooting

### Common Issues

1. **Import Errors**
   ```bash
   # Make sure you're in the project root and using virtual environment
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. **AWS Credential Errors**
   ```bash
   # Check environment variables
   env | grep AWS
   
   # Or test AWS CLI
   aws s3 ls
   ```

3. **Redis Connection Errors**
   ```bash
   # Check if Redis is running
   redis-cli ping
   
   # Should return "PONG"
   ```

4. **UI Test Browser Errors**
   ```bash
   # Check chromedriver
   chromedriver --version
   
   # Skip UI tests if not needed
   pytest -m "not ui"
   ```

### Test Debugging

1. **Enable Debug Logging**
   ```bash
   pytest -s --log-cli-level=DEBUG test/
   ```

2. **Run Single Test with Full Output**
   ```bash
   pytest test/test_combined_onboarding_system.py::test_llm_intent_analysis -v -s --tb=long
   ```

3. **Check Test Setup**
   ```bash
   pytest --collect-only test/  # See what tests would run
   ```

## CI/CD Integration

For automated testing, use:

```bash
# Fast tests only (for quick feedback)
pytest -m "not slow and not ui" test/ --tb=short

# Full test suite (for comprehensive validation)  
pytest test/ --tb=short --maxfail=3
```

## Adding New Tests

1. **Create test file**: `test/test_your_feature.py`
2. **Use pytest conventions**:
   ```python
   import pytest
   
   @pytest.mark.asyncio
   async def test_your_async_feature():
       # Your test code
       assert True
   
   def test_your_sync_feature():
       # Your test code  
       assert True
   ```

3. **Add appropriate markers**:
   ```python
   @pytest.mark.slow
   @pytest.mark.aws
   async def test_slow_aws_feature():
       pass
   ```

4. **Run your tests**:
   ```bash
   pytest test/test_your_feature.py -v
   ```