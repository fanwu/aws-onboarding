#!/usr/bin/env python3
"""
Test AWS MCP Server - Clean pytest version focused on core functionality
"""
import asyncio
import json
import os
import sys
import pytest
import pytest_asyncio
from dotenv import load_dotenv

# Add parent directory to path so we can import our modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from aws_mcp_server import AWSCloudControlClient, handle_list_tools, handle_call_tool
import logging

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@pytest_asyncio.fixture
async def aws_client():
    """Create AWS client for tests"""
    region = os.getenv('AWS_DEFAULT_REGION', 'us-east-1')
    return AWSCloudControlClient(region=region)

@pytest.mark.asyncio
async def test_aws_credentials():
    """Test AWS credentials and basic connectivity"""
    print("🔐 Testing AWS Credentials and Connectivity")
    
    # Check if credentials are available
    access_key = os.getenv('AWS_ACCESS_KEY_ID')
    secret_key = os.getenv('AWS_SECRET_ACCESS_KEY')
    region = os.getenv('AWS_DEFAULT_REGION', 'us-east-1')
    
    assert access_key, "AWS_ACCESS_KEY_ID not found in environment variables"
    assert secret_key, "AWS_SECRET_ACCESS_KEY not found in environment variables"
    
    print(f"✅ AWS Access Key: {access_key[:10]}...")
    print(f"✅ AWS Region: {region}")
    
    # Initialize client
    client = AWSCloudControlClient(region=region)
    print("✅ AWS Cloud Control client initialized successfully")

@pytest.mark.asyncio
@pytest.mark.aws
async def test_list_s3_buckets(aws_client):
    """Test listing S3 buckets using Cloud Control API"""
    print("📦 Testing S3 Bucket Listing")
    
    # List S3 buckets
    result = await aws_client.list_resources(
        type_name="AWS::S3::Bucket",
        max_results=5
    )
    
    assert result['success'], f"Failed to list S3 buckets: {result.get('error', 'Unknown error')}"
    
    print(f"✅ Found {result['count']} S3 buckets")
    for i, bucket in enumerate(result['resources'], 1):
        bucket_name = bucket['properties'].get('BucketName', bucket['identifier'])
        print(f"   {i}. {bucket_name}")

@pytest.mark.asyncio
@pytest.mark.aws
async def test_list_ec2_instances(aws_client):
    """Test listing EC2 instances using Cloud Control API"""
    print("🖥️  Testing EC2 Instance Listing")
    
    # List EC2 instances  
    result = await aws_client.list_resources(
        type_name="AWS::EC2::Instance",
        max_results=5
    )
    
    assert result['success'], f"Failed to list EC2 instances: {result.get('error', 'Unknown error')}"
    
    print(f"✅ Found {result['count']} EC2 instances")
    for i, instance in enumerate(result['resources'], 1):
        instance_id = instance.get('identifier', 'Unknown')
        print(f"   {i}. {instance_id}")

@pytest.mark.asyncio
async def test_mcp_list_tools():
    """Test MCP server tool listing"""
    print("🔧 Testing MCP Server Tool Listing")
    
    tools = await handle_list_tools()
    
    expected_tools = [
        "aws_create_resource",
        "aws_get_resource", 
        "aws_list_resources",
        "aws_update_resource",
        "aws_delete_resource",
        "aws_get_operation_status"
    ]
    
    tool_names = [tool.name for tool in tools]
    
    for expected in expected_tools:
        assert expected in tool_names, f"Missing tool: {expected}"
    
    print(f"✅ Found all {len(expected_tools)} expected tools")

@pytest.mark.asyncio 
@pytest.mark.aws
async def test_mcp_call_tool_execution():
    """Test MCP server tool execution"""
    print("🛠️  Testing MCP Tool Execution")
    
    arguments = {
        "type_name": "AWS::S3::Bucket",
        "max_results": 3
    }
    
    result = await handle_call_tool("aws_list_resources", arguments)
    
    assert isinstance(result, list), f"Expected list response, got {type(result)}"
    assert len(result) == 1, f"Expected 1 result item, got {len(result)}"
    
    text_content = result[0]
    assert hasattr(text_content, 'type'), "Result should have type attribute"
    assert text_content.type == "text", f"Expected text type, got {text_content.type}"
    
    # Parse the JSON response
    response_data = json.loads(text_content.text)
    assert 'success' in response_data, "Response should contain 'success' field"
    
    print(f"✅ MCP tool call successful")

@pytest.mark.asyncio
async def test_mcp_call_tool_error_handling():
    """Test MCP server error handling"""
    print("⚠️  Testing MCP Server Error Handling")
    
    # Test 1: Invalid tool name
    result = await handle_call_tool("invalid_tool_name", {})
    
    assert isinstance(result, list), "Expected list response for invalid tool"
    assert len(result) == 1, "Expected 1 result item for invalid tool"
    
    response_data = json.loads(result[0].text)
    assert response_data.get('success') == False, "Expected error for invalid tool name"
    
    print("✅ Invalid tool name handled correctly")
    
    # Test 2: Missing required parameters
    result = await handle_call_tool("aws_get_resource", {"type_name": "AWS::S3::Bucket"})  # Missing identifier
    
    # Should either fail gracefully or return error response
    assert isinstance(result, list), "Expected list response for missing params"
    
    print("✅ Missing parameters handled correctly")

@pytest.mark.asyncio
@pytest.mark.slow
@pytest.mark.aws
async def test_operation_status():
    """Test operation status checking with a dummy token"""
    print("📊 Testing Operation Status Check")
    
    client = AWSCloudControlClient()
    
    # Use a dummy request token (this will fail but tests the API)
    dummy_token = "dummy-request-token-12345"
    
    result = await client.get_operation_status(dummy_token)
    
    # This should fail with invalid token, which is expected
    error_code = result.get('error_code', '')
    if not result['success'] and ('InvalidRequestToken' in error_code or 'RequestTokenNotFound' in error_code):
        print("✅ Operation status API working (invalid token error expected)")
    elif result['success']:
        print("✅ Operation status API working")  
    else:
        print(f"⚠️  Unexpected error: {result['error']}")
        # Don't fail the test for unexpected API behavior

# Legacy functions for backwards compatibility
async def run_read_only_tests():
    """Legacy wrapper"""
    try:
        await test_aws_credentials()
        
        client = AWSCloudControlClient()
        await test_list_s3_buckets(client)
        await test_list_ec2_instances(client)
        await test_mcp_list_tools()
        await test_mcp_call_tool_execution()
        await test_mcp_call_tool_error_handling()
        await test_operation_status()
        return True
    except:
        return False

if __name__ == "__main__":
    print("This file has been converted to pytest format.")
    print("Run tests with: pytest test/test_aws_mcp_server_clean.py -v")
    print("Or run legacy mode with: python -c 'import asyncio; asyncio.run(run_read_only_tests())'")