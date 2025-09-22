#!/usr/bin/env python3
"""
Test Orchestrator - Tests the enhanced orchestrator with LLM intent analysis and MCP integration
"""
import asyncio
import sys
import os
import logging
from dotenv import load_dotenv

# Add parent directory to path so we can import our modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from combined_onboarding_system import OnboardingOrchestrator
import json

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

async def test_llm_intent_analysis():
    """Test LLM-based intent analysis"""
    print("\n🧠 Testing LLM Intent Analysis")
    print("=" * 50)
    
    orchestrator = OnboardingOrchestrator()
    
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
    return passed == total

async def test_end_to_end_conversation():
    """Test end-to-end conversation flow"""
    print("\n💬 Testing End-to-End Conversation Flow")
    print("=" * 50)
    
    orchestrator = OnboardingOrchestrator()
    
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
    return True

async def test_mcp_integration():
    """Test MCP server integration"""
    print("\n🔌 Testing MCP Server Integration")
    print("=" * 40)
    
    orchestrator = OnboardingOrchestrator()
    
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
                return True
            else:
                error_msg = result.get('error', 'Unknown error')
                if 'Connection lost' in error_msg or 'MCP server closed connection' in error_msg:
                    print(f"   ❌ MCP server failed to start or communicate: {error_msg}")
                    return False
                else:
                    print(f"   ✅ MCP server working but AWS operation failed (expected): {error_msg}")
                    return True
            
        else:
            print("   ❌ MCP client failed to initialize - server startup failed")
            return False
            
    except Exception as e:
        print(f"   ❌ MCP integration test failed: {e}")
        return False

async def test_fallback_behavior():
    """Test fallback behavior when services are unavailable"""
    print("\n🛡️  Testing Fallback Behavior")
    print("=" * 35)
    
    orchestrator = OnboardingOrchestrator()
    
    try:
        # Test with orchestrator that might not have MCP client
        response = await orchestrator.process_user_request("Show me my S3 buckets", "test_user")
        
        if "not available" in response.lower() or "s3" in response.lower():
            print("   ✅ Graceful fallback behavior working")
            return True
        else:
            print("   ❌ Unexpected fallback behavior")
            return False
            
    except Exception as e:
        print(f"   ❌ Fallback test failed: {e}")
        return False

async def run_all_tests():
    """Run all orchestrator tests"""
    print("🚀 AWS Deployment Assistant Orchestrator Tests")
    print("=" * 55)
    
    tests = [
        ("LLM Intent Analysis", test_llm_intent_analysis),
        ("End-to-End Conversation", test_end_to_end_conversation),
        ("MCP Integration", test_mcp_integration),
        ("Fallback Behavior", test_fallback_behavior)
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
    
    print(f"\n📊 Final Results: {passed}/{total} test suites passed")
    
    if passed == total:
        print("🎉 All orchestrator tests passed!")
        return True
    else:
        print("⚠️  Some tests failed. Check the output above for details.")
        return False

def show_help():
    """Show help for the test script"""
    print("AWS Deployment Assistant Orchestrator Tests")
    print("=" * 45)
    print()
    print("Usage:")
    print("  python test_orchestrator.py [test_name]")
    print()
    print("Available tests:")
    print("  intent       Test LLM intent analysis")
    print("  conversation Test end-to-end conversation flow")
    print("  mcp          Test MCP server integration")
    print("  fallback     Test fallback behavior")
    print("  all          Run all tests (default)")
    print("  help         Show this help")
    print()
    print("Examples:")
    print("  python test_orchestrator.py")
    print("  python test_orchestrator.py intent")
    print("  python test_orchestrator.py mcp")

if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else "all"
    
    if command == "help":
        show_help()
    elif command == "intent":
        asyncio.run(test_llm_intent_analysis())
    elif command == "conversation":
        asyncio.run(test_end_to_end_conversation())
    elif command == "mcp":
        asyncio.run(test_mcp_integration())
    elif command == "fallback":
        asyncio.run(test_fallback_behavior())
    elif command == "all":
        asyncio.run(run_all_tests())
    else:
        print(f"Unknown command: {command}")
        show_help()
        sys.exit(1)