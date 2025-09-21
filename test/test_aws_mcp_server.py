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

from aws_mcp_server import AWSCloudControlClient
import logging

# Configuration - Change this to control logging level
DEFAULT_LOG_LEVEL = logging.INFO  # Change to logging.DEBUG for detailed API logs

# Logging will be configured after parsing command line arguments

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

def show_help():
    """Show help and available test options"""
    print("AWS MCP Server Test Suite")
    print("=" * 30)
    print("Usage: python test_aws_mcp_server.py [option] [--debug]")
    print()
    print("Options:")
    print("  (no args)    Read-only tests (default)")
    print("  quick        Quick test (credentials + S3 list)")
    print("  readonly     Read-only tests (same as default)")
    print("  create       All tests including resource creation")
    print("  help         Show this help")
    print()
    print("Flags:")
    print("  --debug      Enable debug logging (shows detailed API calls)")
    print()
    print("Examples:")
    print("  python test_aws_mcp_server.py           # Safe read-only tests")
    print("  python test_aws_mcp_server.py --debug   # Read-only tests with debug logs")
    print("  python test_aws_mcp_server.py quick     # Just basics")
    print("  python test_aws_mcp_server.py create --debug  # Full tests with debug logs")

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
        
        if command == "quick":
            asyncio.run(quick_test())
        elif command == "create":
            print("⚠️  This will create and delete test resources in AWS!")
            response = input("Continue? (y/N): ")
            if response.lower() in ['y', 'yes']:
                asyncio.run(run_all_tests_with_creation())
            else:
                print("Test cancelled.")
        elif command == "readonly":
            asyncio.run(run_read_only_tests())
        else:
            print(f"Unknown option: {command}")
            show_help()