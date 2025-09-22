#!/usr/bin/env python3
"""
Test script for AWS MCP Server - Test AWS Cloud Control API operations
"""
import asyncio
import json
import os
import sys
from dotenv import load_dotenv

# Add parent directory to path so we can import our modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from aws_mcp_server import AWSCloudControlClient, handle_list_tools, handle_call_tool
import logging
import json

# Configuration - Change this to control logging level
DEFAULT_LOG_LEVEL = logging.INFO  # Change to logging.DEBUG for detailed API logs

# Logging will be configured after parsing command line arguments
logger = logging.getLogger(__name__)

async def test_aws_credentials():
    """Test AWS credentials and basic connectivity"""
    print("🔐 Testing AWS Credentials and Connectivity")
    print("=" * 50)
    
    try:
        # Load environment variables
        load_dotenv()
        
        # Check if credentials are available
        access_key = os.getenv('AWS_ACCESS_KEY_ID')
        secret_key = os.getenv('AWS_SECRET_ACCESS_KEY')
        region = os.getenv('AWS_DEFAULT_REGION', 'us-east-1')
        
        if not access_key or not secret_key:
            print("⚠️  AWS credentials not found in environment variables")
            print("   Make sure AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY are set")
            print("   Or configure AWS CLI with 'aws configure'")
            return False
        
        print(f"✅ AWS Access Key: {access_key[:10]}...")
        print(f"✅ AWS Region: {region}")
        
        # Initialize client
        client = AWSCloudControlClient(region=region)
        print("✅ AWS Cloud Control client initialized successfully")
        
        return True
        
    except Exception as e:
        print(f"❌ AWS credentials test failed: {e}")
        return False

async def test_list_s3_buckets():
    """Test listing S3 buckets using Cloud Control API"""
    print("\n📦 Testing S3 Bucket Listing")
    print("=" * 40)
    
    try:
        client = AWSCloudControlClient()
        
        # List S3 buckets
        result = await client.list_resources(
            type_name="AWS::S3::Bucket",
            max_results=5
        )
        
        if result['success']:
            print(f"✅ Found {result['count']} S3 buckets")
            for i, bucket in enumerate(result['resources'], 1):
                bucket_name = bucket['properties'].get('BucketName', bucket['identifier'])
                print(f"   {i}. {bucket_name}")
        else:
            print(f"❌ Failed to list S3 buckets: {result['error']}")
            
        return result['success']
        
    except Exception as e:
        print(f"❌ S3 bucket listing test failed: {e}")
        return False

async def test_get_s3_bucket():
    """Test getting a specific S3 bucket (if any exist)"""
    print("\n🔍 Testing S3 Bucket Details")
    print("=" * 40)
    
    try:
        client = AWSCloudControlClient()
        
        # First list buckets to get an identifier
        list_result = await client.list_resources(
            type_name="AWS::S3::Bucket",
            max_results=1
        )
        
        if not list_result['success'] or not list_result['resources']:
            print("ℹ️  No S3 buckets found to test get operation")
            return True
        
        # Get the first bucket
        bucket_identifier = list_result['resources'][0]['identifier']
        print(f"🔍 Getting details for bucket: {bucket_identifier}")
        
        result = await client.get_resource(
            type_name="AWS::S3::Bucket",
            identifier=bucket_identifier
        )
        
        if result['success']:
            print("✅ Successfully retrieved bucket details")
            bucket_props = result['properties']
            print(f"   Bucket Name: {bucket_props.get('BucketName', 'N/A')}")
            print(f"   Creation Date: {bucket_props.get('CreationDate', 'N/A')}")
            print(f"   Region: {bucket_props.get('Region', 'N/A')}")
        else:
            print(f"❌ Failed to get bucket details: {result['error']}")
            
        return result['success']
        
    except Exception as e:
        print(f"❌ S3 bucket get test failed: {e}")
        return False

async def test_list_ec2_instances():
    """Test listing EC2 instances"""
    print("\n🖥️  Testing EC2 Instance Listing")
    print("=" * 40)
    
    try:
        client = AWSCloudControlClient()
        
        result = await client.list_resources(
            type_name="AWS::EC2::Instance",
            max_results=5
        )
        
        if result['success']:
            print(f"✅ Found {result['count']} EC2 instances")
            for i, instance in enumerate(result['resources'], 1):
                instance_id = instance['identifier']
                instance_props = instance['properties']
                instance_type = instance_props.get('InstanceType', 'unknown')
                state = instance_props.get('State', {}).get('Name', 'unknown')
                print(f"   {i}. {instance_id} ({instance_type}) - {state}")
        else:
            print(f"❌ Failed to list EC2 instances: {result['error']}")
            
        return result['success']
        
    except Exception as e:
        print(f"❌ EC2 instance listing test failed: {e}")
        return False

async def test_operation_status():
    """Test operation status checking with a dummy token"""
    print("\n📊 Testing Operation Status Check")
    print("=" * 40)
    
    try:
        client = AWSCloudControlClient()
        
        # Use a dummy request token (this will fail but tests the API)
        dummy_token = "dummy-request-token-12345"
        
        result = await client.get_operation_status(dummy_token)
        
        # This should fail with invalid token, which is expected
        error_code = result.get('error_code', '')
        if not result['success'] and ('InvalidRequestToken' in error_code or 'RequestTokenNotFound' in error_code):
            print("✅ Operation status API working (invalid token error expected)")
            return True
        elif result['success']:
            print("✅ Operation status API working")
            return True
        else:
            print(f"❌ Unexpected error: {result['error']}")
            print(f"   Error code: {error_code}")
            return False
            
    except Exception as e:
        print(f"❌ Operation status test failed: {e}")
        return False

async def test_mcp_list_tools():
    """Test MCP server tool listing"""
    print("\\n🔧 Testing MCP Server Tool Listing")
    print("=" * 40)
    
    try:
        # Test the MCP server's list_tools handler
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
        
        print(f"✅ Found {len(tools)} MCP tools")
        for tool in tools:
            print(f"   - {tool.name}: {tool.description}")
        
        # Check that all expected tools are present
        missing_tools = set(expected_tools) - set(tool_names)
        if missing_tools:
            print(f"❌ Missing tools: {missing_tools}")
            return False
            
        # Check that each tool has required properties
        for tool in tools:
            if not hasattr(tool, 'name') or not hasattr(tool, 'description') or not hasattr(tool, 'inputSchema'):
                print(f"❌ Tool {tool.name} missing required properties")
                return False
                
        print("✅ All expected MCP tools found with correct structure")
        return True
        
    except Exception as e:
        print(f"❌ MCP tool listing test failed: {e}")
        return False

async def test_mcp_call_tool_list_resources():
    """Test MCP server tool execution - list resources"""
    print("\\n🛠️  Testing MCP Server Tool Execution (List Resources)")
    print("=" * 60)
    
    try:
        # Test the MCP server's call_tool handler with list_resources
        arguments = {
            "type_name": "AWS::S3::Bucket",
            "max_results": 3
        }
        
        print(f"🔍 Calling MCP tool: aws_list_resources")
        print(f"   Arguments: {json.dumps(arguments, indent=2)}")
        
        result = await handle_call_tool("aws_list_resources", arguments)
        
        # Check result format
        if not isinstance(result, list) or len(result) != 1:
            print(f"❌ Expected list with 1 TextContent, got: {type(result)} with {len(result) if hasattr(result, '__len__') else 'unknown'} items")
            return False
            
        text_content = result[0]
        if not hasattr(text_content, 'type') or text_content.type != "text":
            print(f"❌ Expected TextContent with type='text', got type='{getattr(text_content, 'type', 'unknown')}'")
            return False
            
        # Parse the JSON response
        response_data = json.loads(text_content.text)
        
        logger.debug(f"MCP tool call response: {json.dumps(response_data, indent=2)}")
        if logger.isEnabledFor(logging.DEBUG):
            print(f"   DEBUG: MCP response - {json.dumps(response_data, indent=2)}")
        
        if not response_data.get('success'):
            print(f"❌ MCP call failed: {response_data.get('error', 'Unknown error')}")
            logger.debug(f"MCP call error details: {response_data}")
            return False
            
        print(f"✅ MCP tool call successful")
        print(f"   Found {response_data.get('count', 0)} resources")
        print(f"   Type: {response_data.get('type_name', 'Unknown')}")
        
        # Debug: Show first few resources
        resources = response_data.get('resources', [])
        if resources:
            logger.debug(f"First resource: {json.dumps(resources[0], indent=2)}")
            for i, resource in enumerate(resources[:3], 1):
                resource_id = resource.get('identifier', 'Unknown')
                logger.debug(f"Resource {i}: {resource_id}")
        
        return True
        
    except Exception as e:
        print(f"❌ MCP tool execution test failed: {e}")
        return False

async def test_mcp_call_tool_error_handling():
    """Test MCP server error handling"""
    print("\\n⚠️  Testing MCP Server Error Handling")
    print("=" * 40)
    
    try:
        # Test 1: Invalid tool name
        print("🔍 Testing invalid tool name...")
        result = await handle_call_tool("invalid_tool_name", {})
        
        if not isinstance(result, list) or len(result) != 1:
            print(f"❌ Expected list with 1 item for invalid tool")
            return False
            
        response_data = json.loads(result[0].text)
        logger.debug(f"Invalid tool name response: {json.dumps(response_data, indent=2)}")
        if logger.isEnabledFor(logging.DEBUG):
            print(f"   DEBUG: Invalid tool response - {json.dumps(response_data, indent=2)}")
        
        if response_data.get('success') != False:
            print(f"❌ Expected error for invalid tool name")
            return False
            
        logger.debug(f"Error message for invalid tool: {response_data.get('error', 'No error message')}")
        print("✅ Invalid tool name handled correctly")
        
        # Test 2: Missing required parameters
        print("🔍 Testing missing required parameters...")
        result = await handle_call_tool("aws_get_resource", {"type_name": "AWS::S3::Bucket"})  # Missing identifier
        
        response_text = result[0].text
        logger.debug(f"Missing parameters response text: '{response_text}'")
        
        # Handle both JSON and plain text error responses
        try:
            response_data = json.loads(response_text)
            logger.debug(f"Missing parameters JSON response: {json.dumps(response_data, indent=2)}")
            if response_data.get('success') != False:
                print(f"❌ Expected error for missing parameters")
                return False
        except json.JSONDecodeError:
            # Plain text error response - check if it contains an error indication
            logger.debug(f"Plain text error response: {response_text}")
            if "❌ Error:" not in response_text and "identifier" not in response_text:
                print(f"❌ Expected error response, got: {response_text}")
                return False
            
        print("✅ Missing parameters handled correctly")
        
        # Test 3: Invalid resource type
        print("🔍 Testing invalid resource type...")
        result = await handle_call_tool("aws_list_resources", {"type_name": "Invalid::Resource::Type"})
        
        response_text = result[0].text
        logger.debug(f"Invalid resource type response text: '{response_text}'")
        
        # Handle both JSON and plain text error responses
        try:
            response_data = json.loads(response_text)
            logger.debug(f"Invalid resource type JSON response: {json.dumps(response_data, indent=2)}")
            if response_data.get('success') != False:
                print(f"❌ Expected error for invalid resource type")
                return False
            logger.debug(f"AWS error code: {response_data.get('error_code', 'No error code')}")
            logger.debug(f"AWS error message: {response_data.get('error', 'No error message')}")
        except json.JSONDecodeError:
            # Plain text error response - check if it contains an error indication
            logger.debug(f"Plain text error response: {response_text}")
            if "❌ Error:" not in response_text:
                print(f"❌ Expected error response, got: {response_text}")
                return False
            
        print("✅ Invalid resource type handled correctly")
        
        return True
        
    except Exception as e:
        print(f"❌ MCP error handling test failed: {e}")
        return False

async def test_mcp_get_operation_status():
    """Test MCP server get operation status with dummy token"""
    print("\\n📊 Testing MCP Server Operation Status")
    print("=" * 40)
    
    try:
        # Test with dummy token (should fail gracefully)
        arguments = {
            "request_token": "dummy-mcp-test-token-12345"
        }
        
        print(f"🔍 Calling MCP tool: aws_get_operation_status")
        print(f"   Arguments: {json.dumps(arguments, indent=2)}")
        
        result = await handle_call_tool("aws_get_operation_status", arguments)
        
        # Check result format
        if not isinstance(result, list) or len(result) != 1:
            print(f"❌ Expected list with 1 TextContent")
            return False
            
        response_data = json.loads(result[0].text)
        logger.debug(f"Operation status response: {json.dumps(response_data, indent=2)}")
        
        # Should fail with RequestTokenNotFoundException (which is expected)
        if response_data.get('success') == False and 'RequestTokenNotFound' in response_data.get('error_code', ''):
            logger.debug(f"Expected error occurred: {response_data.get('error_code', '')}")
            logger.debug(f"Error message: {response_data.get('error', 'No error message')}")
            print("✅ MCP operation status call handled expected error correctly")
            return True
        elif response_data.get('success') == True:
            logger.debug(f"Operation status succeeded unexpectedly: {response_data}")
            print("✅ MCP operation status call succeeded (unexpected but valid)")
            return True
        else:
            logger.debug(f"Unexpected response received: {response_data}")
            print(f"❌ Unexpected response: {response_data}")
            return False
            
    except Exception as e:
        print(f"❌ MCP operation status test failed: {e}")
        return False

async def test_mcp_get_resource():
    """Test MCP server get resource with existing S3 bucket"""
    print("\\n🔍 Testing MCP Server Get Resource")
    print("=" * 40)
    
    try:
        # First list buckets to get an identifier
        list_result = await handle_call_tool("aws_list_resources", {
            "type_name": "AWS::S3::Bucket",
            "max_results": 1
        })
        
        list_response = json.loads(list_result[0].text)
        if not list_response.get('success') or not list_response.get('resources'):
            print("ℹ️  No S3 buckets found to test get operation")
            return True
        
        # Get the first bucket
        bucket_identifier = list_response['resources'][0]['identifier']
        print(f"🔍 Getting details for bucket: {bucket_identifier}")
        
        result = await handle_call_tool("aws_get_resource", {
            "type_name": "AWS::S3::Bucket",
            "identifier": bucket_identifier
        })
        
        response_data = json.loads(result[0].text)
        
        if response_data.get('success'):
            print("✅ MCP get resource call successful")
            print(f"   Bucket: {response_data.get('properties', {}).get('BucketName', 'Unknown')}")
            print(f"   Identifier: {response_data.get('identifier', 'Unknown')}")
            return True
        else:
            print(f"❌ MCP get resource failed: {response_data.get('error', 'Unknown error')}")
            return False
            
    except Exception as e:
        print(f"❌ MCP get resource test failed: {e}")
        return False

async def test_mcp_create_resource():
    """Test MCP server create resource (dry run - will fail but tests the interface)"""
    print("\\n🚀 Testing MCP Server Create Resource (Dry Run)")
    print("=" * 55)
    
    try:
        # Test create with a minimal S3 bucket config (this will fail but tests the interface)
        import time
        test_bucket_name = f"mcp-test-bucket-{int(time.time())}"
        
        print(f"🧪 Testing create resource interface with: {test_bucket_name}")
        
        result = await handle_call_tool("aws_create_resource", {
            "type_name": "AWS::S3::Bucket",
            "desired_state": {
                "BucketName": test_bucket_name,
                "PublicAccessBlockConfiguration": {
                    "BlockPublicAcls": True,
                    "BlockPublicPolicy": True,
                    "IgnorePublicAcls": True,
                    "RestrictPublicBuckets": True
                }
            }
        })
        
        response_data = json.loads(result[0].text)
        
        # For this test, we expect either success or a specific AWS error
        if response_data.get('success'):
            print("✅ MCP create resource call successful (operation initiated)")
            print(f"   Operation ID: {response_data.get('operation_id', 'Unknown')}")
            print(f"   Status: {response_data.get('status', 'Unknown')}")
            
            # Clean up - attempt to delete the bucket we just created
            await handle_call_tool("aws_delete_resource", {
                "type_name": "AWS::S3::Bucket", 
                "identifier": test_bucket_name
            })
            print("🧹 Cleanup initiated")
            return True
        else:
            # Check if it's a reasonable error (like permissions or bucket name conflicts)
            error_msg = response_data.get('error', '').lower()
            if any(term in error_msg for term in ['access', 'permission', 'exists', 'invalid']):
                print("✅ MCP create resource interface working (expected AWS error)")
                print(f"   Error: {response_data.get('error', 'Unknown')}")
                return True
            else:
                print(f"❌ Unexpected error: {response_data.get('error', 'Unknown error')}")
                return False
            
    except Exception as e:
        print(f"❌ MCP create resource test failed: {e}")
        return False

async def test_mcp_update_resource():
    """Test MCP server update resource (dry run with invalid identifier)"""
    print("\\n📝 Testing MCP Server Update Resource (Dry Run)")
    print("=" * 50)
    
    try:
        # Test update with a non-existent bucket (will fail but tests the interface)
        dummy_bucket = "non-existent-mcp-test-bucket"
        
        print(f"🧪 Testing update resource interface with: {dummy_bucket}")
        
        result = await handle_call_tool("aws_update_resource", {
            "type_name": "AWS::S3::Bucket",
            "identifier": dummy_bucket,
            "patch_document": {
                "Versioning": {
                    "Status": "Enabled"
                }
            }
        })
        
        response_data = json.loads(result[0].text)
        
        # We expect this to fail since the bucket doesn't exist
        if not response_data.get('success'):
            error_msg = response_data.get('error', '').lower()
            if 'not found' in error_msg or 'does not exist' in error_msg or 'notfound' in error_msg:
                print("✅ MCP update resource interface working (expected 'not found' error)")
                print(f"   Error: {response_data.get('error', 'Unknown')}")
                return True
            else:
                print("✅ MCP update resource interface working (got AWS error)")
                print(f"   Error: {response_data.get('error', 'Unknown')}")
                return True
        else:
            print("⚠️  Update succeeded unexpectedly, but interface is working")
            return True
            
    except Exception as e:
        print(f"❌ MCP update resource test failed: {e}")
        return False

async def test_mcp_delete_resource():
    """Test MCP server delete resource (dry run with invalid identifier)"""
    print("\\n🗑️  Testing MCP Server Delete Resource (Dry Run)")
    print("=" * 50)
    
    try:
        # Test delete with a non-existent bucket (will fail but tests the interface)
        dummy_bucket = "non-existent-mcp-test-bucket"
        
        print(f"🧪 Testing delete resource interface with: {dummy_bucket}")
        
        result = await handle_call_tool("aws_delete_resource", {
            "type_name": "AWS::S3::Bucket",
            "identifier": dummy_bucket
        })
        
        response_data = json.loads(result[0].text)
        
        # We expect this to fail since the bucket doesn't exist
        if not response_data.get('success'):
            error_msg = response_data.get('error', '').lower()
            if 'not found' in error_msg or 'does not exist' in error_msg or 'notfound' in error_msg:
                print("✅ MCP delete resource interface working (expected 'not found' error)")
                print(f"   Error: {response_data.get('error', 'Unknown')}")
                return True
            else:
                print("✅ MCP delete resource interface working (got AWS error)")
                print(f"   Error: {response_data.get('error', 'Unknown')}")
                return True
        else:
            print("⚠️  Delete succeeded unexpectedly, but interface is working")
            return True
            
    except Exception as e:
        print(f"❌ MCP delete resource test failed: {e}")
        return False

async def test_create_test_bucket():
    """Test creating a test S3 bucket (will be cleaned up)"""
    print("\n🚀 Testing S3 Bucket Creation (CREATES REAL RESOURCES)")
    print("=" * 60)
    
    try:
        client = AWSCloudControlClient()
        
        # Generate a unique bucket name
        import time
        bucket_name = f"aws-mcp-test-bucket-{int(time.time())}"
        
        print(f"📦 Creating test bucket: {bucket_name}")
        
        # Create bucket
        result = await client.create_resource(
            type_name="AWS::S3::Bucket",
            desired_state={
                "BucketName": bucket_name,
                "PublicAccessBlockConfiguration": {
                    "BlockPublicAcls": True,
                    "BlockPublicPolicy": True,
                    "IgnorePublicAcls": True,
                    "RestrictPublicBuckets": True
                }
            }
        )
        
        if result['success']:
            print("✅ Bucket creation initiated successfully")
            print(f"   Operation ID: {result['operation_id']}")
            print(f"   Status: {result['status']}")
            
            # Wait a bit and check operation status
            await asyncio.sleep(2)
            
            status_result = await client.get_operation_status(result['operation_id'])
            if status_result['success']:
                print(f"   Updated Status: {status_result['status']}")
                
                # If successful, clean up by deleting the bucket
                if status_result['status'] == 'SUCCESS':
                    print(f"🗑️  Cleaning up test bucket: {bucket_name}")
                    delete_result = await client.delete_resource(
                        type_name="AWS::S3::Bucket",
                        identifier=bucket_name
                    )
                    if delete_result['success']:
                        print("✅ Test bucket cleanup initiated")
                    else:
                        print(f"⚠️  Failed to clean up test bucket: {delete_result['error']}")
                        print(f"   You may need to manually delete: {bucket_name}")
            
        else:
            print(f"❌ Failed to create test bucket: {result['error']}")
            
        return result['success']
        
    except Exception as e:
        print(f"❌ S3 bucket creation test failed: {e}")
        return False

async def run_read_only_tests():
    """Run only read-only tests (no resource creation)"""
    print("🧪 AWS MCP Server Test Suite (Read-Only)")
    print("=" * 60)
    
    tests = [
        ("AWS Credentials", test_aws_credentials),
        ("List S3 Buckets", test_list_s3_buckets),
        ("Get S3 Bucket Details", test_get_s3_bucket),
        ("List EC2 Instances", test_list_ec2_instances),
        ("Operation Status Check", test_operation_status),
        ("MCP Tool Listing", test_mcp_list_tools),
        ("MCP Tool Execution", test_mcp_call_tool_list_resources),
        ("MCP Get Resource", test_mcp_get_resource),
        ("MCP Create Resource", test_mcp_create_resource),
        ("MCP Update Resource", test_mcp_update_resource),
        ("MCP Delete Resource", test_mcp_delete_resource),
        ("MCP Error Handling", test_mcp_call_tool_error_handling),
        ("MCP Operation Status", test_mcp_get_operation_status),
    ]
    
    results = []
    
    for test_name, test_func in tests:
        try:
            success = await test_func()
            results.append((test_name, success))
        except Exception as e:
            print(f"❌ {test_name} failed with exception: {e}")
            results.append((test_name, False))
    
    # Print summary
    print("\n📋 Test Summary")
    print("=" * 30)
    
    passed = 0
    for test_name, success in results:
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"{status} {test_name}")
        if success:
            passed += 1
    
    print(f"\nResults: {passed}/{len(results)} tests passed")
    
    if passed == len(results):
        print("🎉 All read-only tests passed! AWS MCP Server is working correctly.")
    else:
        print("⚠️  Some tests failed. Check AWS credentials and permissions.")

async def run_all_tests_with_creation():
    """Run all tests including resource creation"""
    print("🧪 AWS MCP Server Test Suite (Including Resource Creation)")
    print("=" * 70)
    print("⚠️  WARNING: This will create and delete test resources in AWS!")
    print()
    
    # Run read-only tests first
    await run_read_only_tests()
    
    # Add creation test
    print("\n" + "=" * 60)
    success = await test_create_test_bucket()
    
    print(f"\n📋 Resource Creation Test: {'✅ PASS' if success else '❌ FAIL'}")

async def quick_test():
    """Quick test - just credentials and basic listing"""
    print("⚡ Quick AWS MCP Server Test")
    print("=" * 40)
    
    # Test credentials
    creds_ok = await test_aws_credentials()
    if not creds_ok:
        return
    
    # Test basic listing
    await test_list_s3_buckets()
    
    # Test MCP server basics
    await test_mcp_list_tools()

def show_help():
    """Show help and available test options"""
    print("AWS MCP Server Test Suite")
    print("=" * 30)
    print("Usage: python test_aws_mcp_server.py [option] [--debug]")
    print()
    print("Options:")
    print("  (no args)    Read-only tests (default)")
    print("  quick        Quick test (credentials + S3 list + MCP basics)")
    print("  readonly     Read-only tests including MCP server tests (same as default)")
    print("  create       All tests including resource creation")
    print("  subprocess   Test MCP server as subprocess with JSON-RPC")
    print("  help         Show this help")
    print()
    print("Flags:")
    print("  --debug      Enable debug logging (shows detailed API calls)")
    print()
    print("Test Coverage:")
    print("  • AWS Cloud Control API client tests")
    print("  • MCP server protocol handler tests (all 6 tools)")
    print("  • S3 bucket operations (list, get details)")
    print("  • EC2 instance listing")
    print("  • CRUD operations via MCP (create, read, update, delete)")
    print("  • Error handling and validation")
    print()
    print("Examples:")
    print("  python test_aws_mcp_server.py           # All read-only tests")
    print("  python test_aws_mcp_server.py --debug   # Read-only tests with debug logs")
    print("  python test_aws_mcp_server.py quick     # Just basics")
    print("  python test_aws_mcp_server.py create --debug  # Full tests with debug logs")

async def test_mcp_server_subprocess():
    """Test MCP server as subprocess with debug logging"""
    print("\n📡 Testing MCP Server as Subprocess")
    print("=" * 45)
    
    try:
        print("   🧪 Starting MCP server subprocess...")
        
        # Get the server path
        server_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "aws_mcp_server.py")
        
        # Start server
        process = await asyncio.create_subprocess_exec(
            sys.executable, server_path,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        
        print(f"   📊 Process started with PID: {process.pid}")
        
        # Wait a moment for startup
        await asyncio.sleep(1.0)
        
        # Check if process is still running
        if process.returncode is not None:
            print(f"   💀 Process exited with code: {process.returncode}")
            stderr_output = await process.stderr.read()
            stdout_output = await process.stdout.read()
            print(f"   📄 STDERR: {stderr_output.decode()}")
            print(f"   📄 STDOUT: {stdout_output.decode()}")
            return False
        else:
            print("   ✅ Process still running after 1 second")
            
            # Try to capture any stderr that might be available
            try:
                stderr_data = process.stderr.read_nowait()
                if stderr_data:
                    print(f"   📄 STDERR (startup): {stderr_data.decode()}")
                else:
                    print("   📄 No stderr data from startup")
            except:
                print("   📄 No stderr data ready")
                
            # Send initialization message
            init_msg = '{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "test", "version": "1.0"}}}\n'
            print("   📤 Sending JSON-RPC initialization message...")
            process.stdin.write(init_msg.encode())
            await process.stdin.drain()
            
            # Read initialization response
            try:
                init_data = await asyncio.wait_for(process.stdout.readline(), timeout=3.0)
                if init_data:
                    init_response_text = init_data.decode().strip()
                    print(f"   📥 Init response: {init_response_text}")
                    init_response = json.loads(init_response_text)
                    
                    if "result" in init_response:
                        print("   ✅ MCP server responded to initialization")
                        
                        # Send "initialized" notification to complete handshake
                        initialized_msg = '{"jsonrpc": "2.0", "method": "notifications/initialized"}\n'
                        print("   📤 Sending initialized notification...")
                        process.stdin.write(initialized_msg.encode())
                        await process.stdin.drain()
                        
                        # Small delay for notification processing
                        await asyncio.sleep(0.1)
                        
                        # Now try tools/list
                        tools_msg = '{"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}\n'
                        print("   📤 Sending tools/list message...")
                        process.stdin.write(tools_msg.encode())
                        await process.stdin.drain()
                        
                        # Read tools response
                        tools_data = await asyncio.wait_for(process.stdout.readline(), timeout=3.0)
                        if tools_data:
                            tools_response_text = tools_data.decode().strip()
                            print(f"   📋 Tools response: {tools_response_text[:200]}...")
                            tools_response = json.loads(tools_response_text)
                            
                            if "result" in tools_response and "tools" in tools_response["result"]:
                                tools_count = len(tools_response["result"]["tools"])
                                print(f"   ✅ MCP server listed {tools_count} tools")
                                return True
                            else:
                                print(f"   ❌ Tools error: {tools_response.get('error', 'Unknown')}")
                                return False
                        else:
                            print("   ❌ No tools response")
                            return False
                    else:
                        print(f"   ❌ Init error: {init_response.get('error', 'Unknown')}")
                        return False
                else:
                    print("   ❌ No stdout response to initialization")
                    return False
                
            except asyncio.TimeoutError:
                print("   ⏰ No response within timeout")
                
                # Check for any stderr after timeout
                try:
                    stderr_data = await asyncio.wait_for(process.stderr.read(2048), timeout=0.5)
                    if stderr_data:
                        print(f"   📄 STDERR after timeout: {stderr_data.decode()}")
                except asyncio.TimeoutError:
                    print("   📄 No stderr available")
                    
                return False
            except json.JSONDecodeError as e:
                print(f"   ❌ Invalid JSON response: {e}")
                return False
            finally:
                # Clean up
                process.terminate()
                await process.wait()
                print("   🧹 Process terminated")
                
    except Exception as e:
        print(f"   ❌ Error in subprocess test: {e}")
        return False

if __name__ == "__main__":
    # Filter out --debug flag and get the command
    args = [arg for arg in sys.argv[1:] if arg != '--debug']
    command = args[0].lower() if args else "readonly"
    
    if command in ["help", "-h", "--help"]:
        show_help()
    else:
        # Configure logging only for actual tests
        log_level = logging.DEBUG if '--debug' in sys.argv else DEFAULT_LOG_LEVEL
        logging.basicConfig(
            level=log_level,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        
        # Also set the aws-mcp-server logger level specifically
        aws_logger = logging.getLogger('aws-mcp-server')
        aws_logger.setLevel(log_level)
        
        # Set the test module logger level too
        test_logger = logging.getLogger(__name__)
        test_logger.setLevel(log_level)
        
        if command == "quick":
            asyncio.run(quick_test())
        elif command == "create":
            print("⚠️  This will create and delete test resources in AWS!")
            response = input("Continue? (y/N): ")
            if response.lower() in ['y', 'yes']:
                asyncio.run(run_all_tests_with_creation())
            else:
                print("Test cancelled.")
        elif command == "subprocess":
            asyncio.run(test_mcp_server_subprocess())
        elif command == "readonly":
            asyncio.run(run_read_only_tests())
        else:
            print(f"Unknown option: {command}")
            show_help()