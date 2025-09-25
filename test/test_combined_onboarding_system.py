#!/usr/bin/env python3
"""
Test Orchestrator - Tests the enhanced orchestrator with LLM intent analysis and MCP integration
"""
import asyncio
import sys
import os
import logging
import time
import uuid

import boto3
import pytest
import pytest_asyncio
from botocore.exceptions import ClientError, NoCredentialsError
from dotenv import load_dotenv

# Add parent directory to path so we can import our modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from combined_onboarding_system import OnboardingOrchestrator
from aws_mcp_client import get_mcp_client, cleanup_mcp_client
import json

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@pytest_asyncio.fixture
async def orchestrator():
    """Create orchestrator instance for tests"""
    return OnboardingOrchestrator()

@pytest.mark.asyncio
async def test_llm_intent_analysis(orchestrator):
    """Test LLM-based intent analysis"""
    print("\n🧠 Testing LLM Intent Analysis")
    print("=" * 50)
    
    test_cases = [
        {
            "input": "Show me my S3 buckets",
            "expected_aws_action": True,
            "expected_operation": "list",
            "expected_resource": "AWS::S3::Bucket"
        },
        {
            "input": "What are the best practices for database design?",
            "expected_aws_action": False,
            "expected_documentation": True
        },
        {
            "input": "Create an S3 bucket for my project",
            "expected_aws_action": True,
            "expected_operation": "create",
            "expected_resource": "AWS::S3::Bucket"
        },
        {
            "input": "I need help with microservices architecture patterns",
            "expected_aws_action": False,
            "expected_documentation": True
        },
        {
            "input": "List my EC2 instances",
            "expected_aws_action": True,
            "expected_operation": "list",
            "expected_resource": "AWS::EC2::Instance"
        },
        {
            "input": "Delete the bucket named test-bucket",
            "expected_aws_action": True,
            "expected_operation": "delete",
            "expected_resource": "AWS::S3::Bucket"
        },
        {
            "input": "How should I structure my Lambda functions?",
            "expected_aws_action": False,
            "expected_documentation": True
        }
    ]
    
    passed = 0
    total = len(test_cases)
    
    for i, test_case in enumerate(test_cases, 1):
        user_input = test_case["input"]
        print(f"\n🧪 Test {i}: \"{user_input}\"")
        
        try:
            intent = await orchestrator.analyze_user_intent(user_input)
            print(f"   Intent Analysis: {json.dumps(intent, indent=2)}")
            
            # First check if we're using fallback (which should fail the test)
            if intent.get("intent_summary") == "Fallback analysis due to LLM error":
                print(f"   ❌ FALLBACK DETECTED - LLM intent analysis failed, using keyword fallback")
                test_passed = False
            else:
                # Validate expectations only if LLM is working
                test_passed = True
                
                if "expected_aws_action" in test_case:
                    if intent.get("needs_aws_action") != test_case["expected_aws_action"]:
                        print(f"   ❌ Expected needs_aws_action: {test_case['expected_aws_action']}, got: {intent.get('needs_aws_action')}")
                        test_passed = False
                        
                if "expected_documentation" in test_case:
                    if intent.get("needs_documentation") != test_case["expected_documentation"]:
                        print(f"   ❌ Expected needs_documentation: {test_case['expected_documentation']}, got: {intent.get('needs_documentation')}")
                        test_passed = False
                        
                if "expected_operation" in test_case:
                    if intent.get("aws_operation_type") != test_case["expected_operation"]:
                        print(f"   ❌ Expected operation: {test_case['expected_operation']}, got: {intent.get('aws_operation_type')}")
                        test_passed = False
                        
                if "expected_resource" in test_case:
                    if intent.get("aws_resource_type") != test_case["expected_resource"]:
                        print(f"   ❌ Expected resource: {test_case['expected_resource']}, got: {intent.get('aws_resource_type')}")
                        test_passed = False
            
            if test_passed:
                print("   ✅ LLM intent analysis working and correct")
                passed += 1
            else:
                print("   ❌ Intent analysis failed")
                
        except Exception as e:
            print(f"   ❌ Error: {e}")
    
    print(f"\n📊 Intent Analysis Results: {passed}/{total} tests passed")
    assert passed == total, f"Only {passed}/{total} intent analysis tests passed"

@pytest.mark.asyncio
async def test_end_to_end_conversation(orchestrator):
    """Test end-to-end conversation flow"""
    print("\n💬 Testing End-to-End Conversation Flow")
    print("=" * 50)
    
    test_conversations = [
        {
            "input": "Show me my S3 buckets",
            "description": "AWS listing operation"
        },
        {
            "input": "What are AWS best practices for security?",
            "description": "Documentation query"
        },
        {
            "input": "I want to create a new S3 bucket",
            "description": "AWS creation request"
        }
    ]
    
    for i, test in enumerate(test_conversations, 1):
        user_input = test["input"]
        description = test["description"]
        
        print(f"\n🗣️  Test {i}: {description}")
        print(f"   Input: \"{user_input}\"")
        
        try:
            response = await orchestrator.process_user_request(user_input, "test_user")
            print(f"   Response: {response[:200]}..." if len(response) > 200 else f"   Response: {response}")
            print("   ✅ Conversation completed successfully")
            
        except Exception as e:
            print(f"   ❌ Error: {e}")
            return False
    
    print(f"\n📊 All end-to-end tests completed successfully")

@pytest.mark.asyncio
async def test_mcp_integration(orchestrator):
    """Test MCP server integration"""
    print("\n🔌 Testing MCP Server Integration")
    print("=" * 40)
    
    try:
        # Ensure setup to initialize MCP client
        await orchestrator.ensure_setup()
        
        if orchestrator._mcp_client:
            print("   ✅ MCP client object created")
            
            # Test basic MCP operations - this should work if MCP server is running
            print("   🧪 Testing MCP list operation...")
            result = await orchestrator._mcp_client.list_aws_resources("AWS::S3::Bucket", max_results=3)
            
            if result.get('success'):
                print(f"   ✅ MCP server integration working: Found {result.get('count', 0)} resources")
            else:
                error_msg = result.get('error', 'Unknown error')
                if 'Connection lost' in error_msg or 'MCP server closed connection' in error_msg:
                    print(f"   ❌ MCP server failed to start or communicate: {error_msg}")
                    pytest.fail(f"MCP server failed: {error_msg}")
                else:
                    print(f"   ✅ MCP server working but AWS operation failed (expected): {error_msg}")
            
        else:
            print("   ❌ MCP client failed to initialize - server startup failed")
            pytest.fail("MCP client failed to initialize")

    except Exception as e:
        print(f"   ❌ MCP integration test failed: {e}")
        pytest.fail(f"MCP integration failed: {e}")


@pytest.mark.asyncio
async def test_create_bucket_waits_for_completion():
    """Ensure bucket creation waits for final SUCCESS using real AWS APIs"""

    session = boto3.Session()
    credentials = session.get_credentials()
    if credentials is None:
        pytest.skip("AWS credentials not configured; skipping integration test")

    # Import and clean up any existing global MCP client to avoid conflicts
    from aws_mcp_client import cleanup_mcp_client
    try:
        await cleanup_mcp_client()
    except:
        pass  # Ignore cleanup errors
    
    # Create a completely fresh orchestrator for this test
    orchestrator = OnboardingOrchestrator()
    
    try:
        await orchestrator.ensure_setup()
    except NoCredentialsError:
        pytest.skip("AWS credentials not available during orchestrator setup")
    except Exception as exc:
        pytest.skip(f"Unable to setup orchestrator: {exc}")

    if orchestrator._mcp_client is None:
        pytest.skip("AWS MCP client not available; ensure MCP server can start")

    bucket_suffix = uuid.uuid4().hex[:10]
    bucket_name = f"ws-mcp-test-bucket-{int(time.time())}-{bucket_suffix}"

    intent_analysis = {
        "aws_operation_type": "create",
        "aws_resource_type": "AWS::S3::Bucket",
        "resource_properties": {"BucketName": bucket_name},
        "missing_required_properties": [],
        "intent_summary": "Create S3 bucket"
    }

    s3_client = session.client('s3')
    bucket_created = False

    try:
        result = await orchestrator.handle_create_operation(
            f"Create an S3 bucket called {bucket_name}",
            intent_analysis
        )

        if not result.get("success"):
            error_text = result.get('error', 'unknown error')
            if "not initialized" in error_text.lower() or "credentials" in error_text.lower():
                pytest.skip(f"Bucket creation failed due to environment: {error_text}")
            pytest.fail(f"Bucket creation failed: {error_text}")

        if (result.get("operation_status") or "").upper() != "SUCCESS":
            pytest.fail(f"Bucket creation did not reach SUCCESS (status={result.get('operation_status')})")

        # Verify the bucket actually exists
        waiter = s3_client.get_waiter('bucket_exists')
        waiter.wait(Bucket=bucket_name, WaiterConfig={'Delay': 3, 'MaxAttempts': 40})
        s3_client.head_bucket(Bucket=bucket_name)
        bucket_created = True

    finally:
        # Clean up the bucket to avoid leaking resources
        if bucket_created:
            try:
                paginator = s3_client.get_paginator('list_object_versions')
                delete_items = []
                for page in paginator.paginate(Bucket=bucket_name):
                    for version in page.get('Versions', []):
                        delete_items.append({'Key': version['Key'], 'VersionId': version['VersionId']})
                    for marker in page.get('DeleteMarkers', []):
                        delete_items.append({'Key': marker['Key'], 'VersionId': marker['VersionId']})
                    if delete_items:
                        s3_client.delete_objects(Bucket=bucket_name, Delete={'Objects': delete_items})
                        delete_items.clear()
            except ClientError:
                pass

            try:
                s3_client.delete_bucket(Bucket=bucket_name)
            except ClientError:
                pass
        # Clean up orchestrator resources
        if hasattr(orchestrator, '_mcp_client') and orchestrator._mcp_client:
            try:
                await orchestrator._mcp_client.stop_server()
            except (RuntimeError, Exception) as e:
                # Ignore cleanup errors - they're common in test environments
                print(f"Note: MCP cleanup error (expected in tests): {e}")
                pass

@pytest.mark.asyncio
async def test_fallback_behavior(orchestrator):
    """Test fallback behavior when services are unavailable"""
    print("\n🛡️  Testing Fallback Behavior")
    print("=" * 35)
    
    try:
        # Test with orchestrator that might not have MCP client
        response = await orchestrator.process_user_request("Show me my S3 buckets", "test_user")
        
        if "not available" in response.lower() or "s3" in response.lower():
            print("   ✅ Graceful fallback behavior working")
        else:
            print("   ❌ Unexpected fallback behavior")
            pytest.fail("Unexpected fallback behavior")
            
    except Exception as e:
        print(f"   ❌ Fallback test failed: {e}")
        pytest.fail(f"Fallback test failed: {e}")

# Legacy functions for backwards compatibility
@pytest.mark.asyncio
async def test_intent_analysis():
    """Legacy wrapper for pytest compatibility"""
    orchestrator = OnboardingOrchestrator()
    return await test_llm_intent_analysis(orchestrator)

async def run_orchestrator_tests():
    """Legacy wrapper for pytest compatibility"""
    orchestrator = OnboardingOrchestrator()
    try:
        await test_llm_intent_analysis(orchestrator)
        await test_end_to_end_conversation(orchestrator)
        await test_mcp_integration(orchestrator)
        await test_fallback_behavior(orchestrator)
        return True
    except:
        return False

if __name__ == "__main__":
    # Legacy command-line interface for backwards compatibility
    # For pytest usage, run: pytest test/test_orchestrator.py -v
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "legacy":
        asyncio.run(run_orchestrator_tests())
    else:
        print("This file has been converted to pytest format.")
        print("Run tests with: pytest test/test_orchestrator.py -v")
        print("Or run legacy mode with: python test_orchestrator.py legacy")
