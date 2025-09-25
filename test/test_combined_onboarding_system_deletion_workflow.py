#!/usr/bin/env python3
"""
Test S3 deletion workflow with real orchestrator - regression tests
"""
import pytest
import asyncio
import os
import time
import uuid
from dotenv import load_dotenv
import sys

# Add parent directory to path so we can import our modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from combined_onboarding_system import OnboardingOrchestrator

load_dotenv()

@pytest.mark.asyncio
@pytest.mark.deletion
async def test_deletion_workflow_real():
    """Test real deletion workflow through the orchestrator conversation"""
    
    if not os.getenv('OPENAI_API_KEY'):
        pytest.skip("OPENAI_API_KEY not set - skipping real deletion workflow test")
    
    orchestrator = OnboardingOrchestrator()
    user_id = "deletion_test_user"
    test_bucket_name = f"deletion-test-bucket-{int(time.time())}-{uuid.uuid4().hex[:8]}"
    
    # Test 1: Initial deletion request
    response1 = await orchestrator.process_user_request(
        f"Delete the S3 bucket named {test_bucket_name}",
        user_id
    )
    
    print(f"Response 1: {response1[:300]}...")
    
    # Should ask for confirmation based on our debug output
    confirmation_keywords = ["CONFIRM DELETE", "confirm", "confirmation"]
    has_confirmation = any(keyword in response1 for keyword in confirmation_keywords)
    assert has_confirmation, f"Should request confirmation. Response: {response1}"
    
    # Test 2: Provide confirmation  
    response2 = await orchestrator.process_user_request(
        "CONFIRM DELETE",
        user_id
    )
    
    print(f"Response 2: {response2[:300]}...")
    
    # Should show final warning based on our debug output
    final_warning_keywords = ["FINAL WARNING", "DELETE IT PERMANENTLY", "permanently", "destructive action"]
    has_final_warning = any(keyword in response2 for keyword in final_warning_keywords)
    assert has_final_warning, f"Should show final warning. Response: {response2}"
    
    # Test 3: Complete the workflow
    response3 = await orchestrator.process_user_request(
        "YES, DELETE IT PERMANENTLY",
        user_id
    )
    
    # Should attempt deletion - either success or failure is fine for test
    execution_keywords = ["deleting", "DELETION", "AWS ACTION", "operation ID", "error", "not found", "failed", "initiated", "permanently"]
    has_execution = any(keyword in response3 for keyword in execution_keywords)
    assert has_execution, f"Should attempt deletion. Response: {response3}"

@pytest.mark.asyncio
@pytest.mark.deletion  
async def test_deletion_workflow_cancellation():
    """Test cancellation behavior in deletion workflow"""
    
    if not os.getenv('OPENAI_API_KEY'):
        pytest.skip("OPENAI_API_KEY not set - skipping cancellation test")
    
    orchestrator = OnboardingOrchestrator()
    user_id = "cancel_test_user"
    test_bucket_name = f"cancel-test-bucket-{int(time.time())}-{uuid.uuid4().hex[:8]}"
    
    # Start deletion
    response1 = await orchestrator.process_user_request(
        f"Delete the S3 bucket named {test_bucket_name}",
        user_id
    )
    
    # Should ask for confirmation
    assert "CONFIRM DELETE" in response1 or "confirm" in response1
    
    # Try to cancel - the LLM might not understand bare "CANCEL"
    response2 = await orchestrator.process_user_request(
        "I want to cancel the deletion",
        user_id
    )
    
    # Should acknowledge cancellation or provide guidance
    cancel_keywords = ["cancel", "not deleted", "safe", "abort"]
    understands_cancel = any(keyword in response2.lower() for keyword in cancel_keywords)
    
    # This is a real test - the LLM should handle cancellation gracefully
    assert understands_cancel, f"Should handle cancellation. Response: {response2}"

@pytest.mark.asyncio
@pytest.mark.deletion
async def test_deletion_missing_identifier():
    """Test deletion request without specific bucket name"""
    
    if not os.getenv('OPENAI_API_KEY'):
        pytest.skip("OPENAI_API_KEY not set - skipping identifier test")
    
    orchestrator = OnboardingOrchestrator()
    user_id = "missing_id_test_user"
    
    # Request deletion without specific bucket
    response = await orchestrator.process_user_request(
        "Delete some S3 bucket",
        user_id
    )
    
    # Should ask for specific bucket name
    identifier_keywords = ["specify", "which bucket", "name", "specific"]
    needs_identifier = any(keyword in response.lower() for keyword in identifier_keywords)
    assert needs_identifier, f"Should ask for specific identifier. Response: {response}"

if __name__ == "__main__":
    pytest.main([__file__, "-v"])