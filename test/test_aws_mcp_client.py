#!/usr/bin/env python3
"""
Test MCP Client - Dedicated tests for MCP client-server communication
"""
import asyncio
import sys
import os
import logging
import pytest
from dotenv import load_dotenv

# Add parent directory to path so we can import our modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from aws_mcp_client import AWSMCPClient, get_mcp_client, cleanup_mcp_client
import json

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@pytest.mark.asyncio
async def test_mcp_client_creation():
    """Test basic MCP client creation"""
    print("\n🔌 Testing MCP Client Creation")
    print("=" * 40)
    
    try:
        client = AWSMCPClient()
        print(f"   ✅ MCP client object created")
        print(f"   📁 Server path: {client.server_path}")
        print(f"   🔗 Server process: {client.server_process}")
        return True
    except Exception as e:
        print(f"   ❌ Failed to create MCP client: {e}")
        return False

@pytest.mark.asyncio
async def test_mcp_server_startup():
    """Test MCP server startup process"""
    print("\n🚀 Testing MCP Server Startup")
    print("=" * 35)
    
    client = AWSMCPClient()
    
    try:
        print("   🧪 Attempting to start MCP server...")
        success = await client.start_server()
        
        if success:
            print("   ✅ MCP server started successfully")
            print(f"   🔗 Process ID: {client.server_process.pid if client.server_process else 'None'}")
            print(f"   📊 Return code: {client.server_process.returncode if client.server_process else 'None'}")
            
            # Clean up
            await client.stop_server()
            print("   🧹 Server stopped")
            return True
        else:
            print("   ❌ MCP server failed to start")
            return False
            
    except Exception as e:
        print(f"   ❌ Error starting MCP server: {e}")
        return False

@pytest.mark.asyncio
async def test_mcp_server_startup_detailed():
    """Test MCP server startup with detailed error logging"""
    print("\n🔍 Testing MCP Server Startup (Detailed)")
    print("=" * 45)
    
    client = AWSMCPClient()
    
    try:
        print("   🧪 Starting MCP server subprocess...")
        
        # Start the MCP server as a subprocess
        client.server_process = await asyncio.create_subprocess_exec(
            sys.executable, client.server_path,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        
        print(f"   📊 Process started with PID: {client.server_process.pid}")
        
        # Give the server a moment to start
        await asyncio.sleep(0.5)
        
        # Check if the process is still running
        if client.server_process.returncode is not None:
            print(f"   ❌ Process exited with code: {client.server_process.returncode}")
            stderr_output = await client.server_process.stderr.read()
            stdout_output = await client.server_process.stdout.read()
            print(f"   📄 STDERR: {stderr_output.decode()}")
            print(f"   📄 STDOUT: {stdout_output.decode()}")
            return False
        else:
            print(f"   ✅ Process still running")
            
            # Try to send a test message
            print("   🧪 Attempting to send initialization message...")
            
            init_request = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {
                        "name": "test-client",
                        "version": "1.0.0"
                    }
                }
            }
            
            request_json = json.dumps(init_request) + "\n"
            client.server_process.stdin.write(request_json.encode())
            await client.server_process.stdin.drain()
            print("   📤 Initialization message sent")
            
            # Try to read response
            try:
                line = await asyncio.wait_for(client.server_process.stdout.readline(), timeout=5.0)
                if line:
                    response = json.loads(line.decode().strip())
                    print(f"   📥 Response received: {json.dumps(response, indent=2)}")
                    
                    # If initialization succeeded, try a simple tool call
                    if not response.get("error"):
                        # Send "initialized" notification to complete handshake
                        print("   📤 Sending initialized notification...")
                        initialized_request = {
                            "jsonrpc": "2.0",
                            "method": "notifications/initialized"
                        }
                        initialized_json = json.dumps(initialized_request) + "\n"
                        client.server_process.stdin.write(initialized_json.encode())
                        await client.server_process.stdin.drain()
                        
                        # Small delay for notification processing
                        await asyncio.sleep(0.1)
                        
                        print("   🧪 Testing tools/list call...")
                        list_request = {
                            "jsonrpc": "2.0",
                            "id": 2,
                            "method": "tools/list",
                            "params": {}
                        }
                        request_json = json.dumps(list_request) + "\n"
                        client.server_process.stdin.write(request_json.encode())
                        await client.server_process.stdin.drain()
                        
                        # Read tools response
                        tools_line = await asyncio.wait_for(client.server_process.stdout.readline(), timeout=5.0)
                        if tools_line:
                            tools_response = json.loads(tools_line.decode().strip())
                            print(f"   📋 Tools response: {json.dumps(tools_response, indent=2)}")
                    
                    # Clean up
                    client.server_process.terminate()
                    await client.server_process.wait()
                    return True
                else:
                    print("   ❌ No response received")
                    return False
            except asyncio.TimeoutError:
                print("   ❌ Timeout waiting for response")
                
                # Check if there's anything in stderr
                try:
                    stderr_data = await asyncio.wait_for(client.server_process.stderr.read(8192), timeout=0.5)
                    if stderr_data:
                        print(f"   📄 STDERR: {stderr_data.decode()}")
                    else:
                        print("   📄 No stderr output")
                except asyncio.TimeoutError:
                    print("   📄 No stderr available")
                except Exception as e:
                    print(f"   📄 Error reading stderr: {e}")
                
                # Also check if the process is still alive
                if client.server_process.returncode is not None:
                    print(f"   💀 Process exited with code: {client.server_process.returncode}")
                else:
                    print("   ✅ Process still running")
                
                client.server_process.terminate()
                await client.server_process.wait()
                return False
            
    except Exception as e:
        print(f"   ❌ Error in detailed startup test: {e}")
        if client.server_process and client.server_process.returncode is None:
            client.server_process.terminate()
            await client.server_process.wait()
        return False

@pytest.mark.asyncio
async def test_direct_server_execution():
    """Test running the MCP server directly to see what happens"""
    print("\n🎯 Testing Direct Server Execution")
    print("=" * 40)
    
    try:
        print("   🧪 Attempting to run MCP server directly...")
        
        # Import the server to see if there are any import issues
        try:
            import aws_mcp_server
            print("   ✅ MCP server module imported successfully")
        except Exception as e:
            print(f"   ❌ Failed to import MCP server: {e}")
            return False
        
        # Try to create the AWS client directly
        try:
            from aws_mcp_server import AWSCloudControlClient
            aws_client = AWSCloudControlClient()
            print("   ✅ AWS Cloud Control client created successfully")
        except Exception as e:
            print(f"   ❌ Failed to create AWS client: {e}")
            return False
            
        # Try to call the MCP handlers directly
        try:
            from aws_mcp_server import handle_list_tools, handle_call_tool
            
            tools = await handle_list_tools()
            print(f"   ✅ Listed {len(tools)} MCP tools successfully")
            
            # Try a simple tool call
            result = await handle_call_tool("aws_list_resources", {
                "type_name": "AWS::S3::Bucket",
                "max_results": 1
            })
            print(f"   ✅ Tool call successful: {len(result)} result(s)")
            
            return True
            
        except Exception as e:
            print(f"   ❌ Failed to call MCP handlers: {e}")
            return False
            
    except Exception as e:
        print(f"   ❌ Error in direct execution test: {e}")
        return False

@pytest.mark.asyncio
async def test_mcp_client_operations():
    """Test comprehensive MCP client operations"""
    print("\n🛠️  Testing MCP Client Operations")
    print("=" * 40)
    
    try:
        client = await get_mcp_client()
        print("   ✅ Got MCP client from global function")
        
        # Test list tools
        tools = await client.list_tools()
        print(f"   📋 Listed {len(tools)} tools")
        
        # Show tool names
        tool_names = [tool.get('name', 'Unknown') for tool in tools]
        print(f"   🔧 Available tools: {', '.join(tool_names[:3])}...")
        
        # Test listing S3 buckets
        print("   📦 Testing S3 bucket listing...")
        result = await client.list_aws_resources("AWS::S3::Bucket", max_results=3)
        
        if result.get('success'):
            count = result.get('count', 0)
            print(f"   ✅ Successfully listed {count} S3 buckets")
            
            # Test getting bucket details if buckets exist
            resources = result.get('resources', [])
            if resources:
                first_bucket = resources[0]['identifier']
                print(f"   🔍 Getting details for bucket: {first_bucket}")
                bucket_result = await client.get_aws_resource("AWS::S3::Bucket", first_bucket)
                
                if bucket_result.get('success'):
                    print("   ✅ Successfully retrieved bucket details")
                    bucket_name = bucket_result.get('properties', {}).get('BucketName', 'Unknown')
                    print(f"   📁 Bucket name: {bucket_name}")
                else:
                    print(f"   ⚠️  Failed to get bucket details: {bucket_result.get('error', 'Unknown')}")
            else:
                print("   ⚠️  No buckets found for details test")
        else:
            print(f"   ❌ Failed to list S3 buckets: {result.get('error', 'Unknown error')}")
            return False
        
        # Test listing EC2 instances (should be empty but tests the operation)
        print("   🖥️  Testing EC2 instance listing...")
        ec2_result = await client.list_aws_resources("AWS::EC2::Instance", max_results=5)
        
        if ec2_result.get('success'):
            instance_count = ec2_result.get('count', 0)
            print(f"   ✅ Successfully listed {instance_count} EC2 instances")
        else:
            print(f"   ⚠️  EC2 listing result: {ec2_result.get('error', 'Unknown')}")
        
        # Clean up
        await cleanup_mcp_client()
        print("   🧹 Cleaned up MCP client")
        
        return True
        
    except Exception as e:
        print(f"   ❌ Error in client operations test: {e}")
        return False

async def run_all_mcp_client_tests():
    """Run all MCP client tests"""
    print("🧪 MCP Client Communication Tests")
    print("=" * 50)
    
    tests = [
        ("Client Creation", test_mcp_client_creation),
        ("Direct Server Execution", test_direct_server_execution),
        ("Server Startup", test_mcp_server_startup),
        ("Server Startup (Detailed)", test_mcp_server_startup_detailed),
        ("Client Operations", test_mcp_client_operations),
    ]
    
    passed = 0
    total = len(tests)
    
    for test_name, test_func in tests:
        print(f"\n📋 Running: {test_name}")
        try:
            if await test_func():
                print(f"✅ {test_name} - PASSED")
                passed += 1
            else:
                print(f"❌ {test_name} - FAILED")
        except Exception as e:
            print(f"❌ {test_name} - ERROR: {e}")
    
    print(f"\n📊 Final Results: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All MCP client tests passed!")
        return True
    else:
        print("⚠️  Some tests failed. Check the output above for details.")
        return False

def show_help():
    """Show help for the test script"""
    print("MCP Client Communication Tests")
    print("=" * 35)
    print()
    print("Usage:")
    print("  python test_mcp_client.py [test_name]")
    print()
    print("Available tests:")
    print("  creation     Test MCP client creation")
    print("  direct       Test direct server execution")
    print("  startup      Test server startup")
    print("  detailed     Test server startup with details")
    print("  operations   Test client operations")
    print("  all          Run all tests (default)")
    print("  help         Show this help")
    print()
    print("Examples:")
    print("  python test_mcp_client.py")
    print("  python test_mcp_client.py direct")
    print("  python test_mcp_client.py detailed")

if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else "all"
    
    if command == "help":
        show_help()
    elif command == "creation":
        asyncio.run(test_mcp_client_creation())
    elif command == "direct":
        asyncio.run(test_direct_server_execution())
    elif command == "startup":
        asyncio.run(test_mcp_server_startup())
    elif command == "detailed":
        asyncio.run(test_mcp_server_startup_detailed())
    elif command == "operations":
        asyncio.run(test_mcp_client_operations())
    elif command == "all":
        asyncio.run(run_all_mcp_client_tests())
    else:
        print(f"Unknown command: {command}")
        show_help()
        sys.exit(1)