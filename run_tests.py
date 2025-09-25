#!/usr/bin/env python3
"""
Test Runner for AWS Onboarding System

This script provides convenient ways to run all tests using pytest
with proper configuration and output formatting.

Usage:
  python run_tests.py              # Run all tests
  python run_tests.py --fast       # Run only fast tests
  python run_tests.py --aws        # Run only AWS integration tests
  python run_tests.py --ui          # Run only UI tests
  python run_tests.py --help       # Show this help
"""
import sys
import subprocess
import os
from pathlib import Path

def run_pytest(args=None):
    """Run pytest with the given arguments"""
    if args is None:
        args = []
    
    # Make sure we're in the right directory
    os.chdir(Path(__file__).parent)
    
    # Base pytest command with good defaults
    cmd = [
        sys.executable, "-m", "pytest",
        "-v",  # verbose output
        "--tb=short",  # shorter traceback format
        "--color=yes",  # colored output
        "-s",  # don't capture output (so we see print statements)
    ]
    
    # Add custom arguments
    cmd.extend(args)
    
    # Run pytest
    try:
        result = subprocess.run(cmd, check=False)
        return result.returncode == 0
    except KeyboardInterrupt:
        print("\n⏹️  Tests interrupted by user")
        return False
    except Exception as e:
        print(f"❌ Error running tests: {e}")
        return False

def show_help():
    """Show help information"""
    print(__doc__)
    print("\nPytest Examples:")
    print("  pytest test/                                     # Run all tests")
    print("  pytest test/test_combined_onboarding_system.py  # Run orchestrator tests")
    print("  pytest test/test_aws_mcp_server.py              # Run AWS MCP server tests")
    print("  pytest test/test_redis_embedding_cache.py       # Run Redis cache tests")
    print("  pytest -k test_llm                              # Run tests matching pattern")
    print("  pytest -m 'not slow'                            # Skip slow tests")
    print("  pytest -m aws                                   # Run only AWS tests")
    print("  pytest -m deletion                              # Run deletion workflow tests")
    print("  pytest --lf                                     # Run only last failed tests")
    print("  pytest -x                                       # Stop on first failure")
    print("  pytest -v --tb=long                             # Verbose with full tracebacks")
    print()
    print("Test Categories (markers):")
    print("  @pytest.mark.slow       - Slow tests (can be skipped)")
    print("  @pytest.mark.aws        - Tests requiring AWS credentials")  
    print("  @pytest.mark.ui         - Tests requiring browser/UI")
    print("  @pytest.mark.integration - Integration tests")
    print("  @pytest.mark.deletion   - Deletion workflow tests")
    print()
    print("Environment Requirements:")
    print("  • AWS credentials in .env file")
    print("  • Redis server running (for document tests)")
    print("  • Chrome/chromedriver for UI tests")

def main():
    """Main test runner"""
    if len(sys.argv) > 1:
        command = sys.argv[1].lower()
        
        if command in ["--help", "-h", "help"]:
            show_help()
            return
        elif command == "--fast":
            print("🏃 Running fast tests only...")
            return run_pytest(["-m", "not slow", "test/"])
        elif command == "--aws":
            print("☁️  Running AWS tests only...")
            return run_pytest(["-m", "aws", "test/"])
        elif command == "--ui":
            print("🖥️  Running UI tests only...")
            return run_pytest(["-m", "ui", "test/"])
        elif command == "--integration":
            print("🔗 Running integration tests only...")
            return run_pytest(["-m", "integration", "test/"])
        elif command == "--orchestrator":
            print("🎭 Running orchestrator tests...")
            return run_pytest(["test/test_combined_onboarding_system.py"])
        elif command == "--deletion":
            print("🗑️  Running deletion workflow tests...")
            return run_pytest(["-m", "deletion", "test/"])
        elif command == "--mcp":
            print("🔌 Running MCP tests...")
            return run_pytest(["test/test_aws_mcp_server.py", "test/test_aws_mcp_client.py"])
    
    # Default: run all tests
    print("🧪 Running all tests...")
    print("=" * 60)
    print("This will run the complete test suite including:")
    print("  • Orchestrator tests (LLM intent analysis)")
    print("  • MCP server tests (AWS Cloud Control API)")  
    print("  • MCP client tests (Client-server communication)")
    print("  • Redis cache tests (Embedding cache functionality)")
    print("  • Deletion workflow tests (Safe S3 deletion)")
    print("  • UI tests (if browser available)")
    print("=" * 60)
    
    success = run_pytest(["test/"])
    
    if success:
        print("\n🎉 All tests passed!")
    else:
        print("\n❌ Some tests failed. Check output above for details.")
        sys.exit(1)

if __name__ == "__main__":
    main()