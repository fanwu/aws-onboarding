#!/usr/bin/env python3
"""
Test Chat UI - Test the actual Streamlit app behavior with synchronization issues
"""
import pytest
import sys
import os
import asyncio
import subprocess
import time
import uuid
import requests
import boto3
from botocore.exceptions import ClientError
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.keys import Keys

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

class ChatUITester:
    def __init__(self):
        self.streamlit_process = None
        self.driver = None
        self.streamlit_url = "http://localhost:8501"
        self.aws_session = boto3.Session()
        self.created_buckets = []
        
    def setup_streamlit(self):
        """Start the Streamlit app"""
        print("🚀 Starting Streamlit app...")
        
        # Start Streamlit in background
        env = os.environ.copy()
        env['PYTHONPATH'] = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        
        self.streamlit_process = subprocess.Popen([
            sys.executable, "-m", "streamlit", "run", 
            "chat_ui.py", "--server.port=8501", "--server.headless=true"
        ], cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))), env=env)
        
        # Wait for Streamlit to start
        print("⏳ Waiting for Streamlit to start...")
        for _ in range(30):  # Wait up to 30 seconds
            try:
                response = requests.get(self.streamlit_url, timeout=2)
                if response.status_code == 200:
                    print("✅ Streamlit app is running")
                    return True
            except requests.RequestException:
                time.sleep(1)
        
        print("❌ Failed to start Streamlit app")
        return False
    
    def setup_browser(self):
        """Setup Chrome browser in headless mode"""
        print("🌐 Setting up Chrome browser...")
        
        chrome_options = Options()
        chrome_options.add_argument("--headless")
        chrome_options.add_argument("--no-sandbox")
        chrome_options.add_argument("--disable-dev-shm-usage")
        chrome_options.add_argument("--disable-gpu")
        chrome_options.add_argument("--window-size=1920,1080")
        
        try:
            self.driver = webdriver.Chrome(options=chrome_options)
            print("✅ Chrome browser ready")
            return True
        except Exception as e:
            print(f"❌ Failed to setup Chrome: {e}")
            print("💡 Try installing chromedriver: brew install chromedriver")
            return False
    
    def test_ui_loads(self):
        """Test that the UI loads correctly"""
        print("🧪 Testing UI loads...")
        
        try:
            self.driver.get(self.streamlit_url)
            
            # Wait for the title to load
            WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.TAG_NAME, "h1"))
            )
            
            # Check for the main title
            title = self.driver.find_element(By.TAG_NAME, "h1")
            if "AWS Deployment Assistant" in title.text:
                print("✅ UI title loaded correctly")
                return True
            else:
                print(f"❌ Unexpected title: {title.text}")
                return False
                
        except Exception as e:
            print(f"❌ Error loading UI: {e}")
            return False
    
    def send_message_and_wait_for_response(self, message, attempt_number, spinner_timeout=45, response_timeout=30):
        """Send a message and wait for response"""
        print(f"🧪 Attempt {attempt_number}: Sending message '{message}'")
        
        try:
            # Count existing messages before sending
            initial_messages = self.driver.find_elements(By.CSS_SELECTOR, "[data-testid='chatMessage']")
            initial_count = len(initial_messages)
            print(f"   📊 Initial message count: {initial_count}")
            
            # Wait for the system to be ready (look for System Status in sidebar)
            try:
                WebDriverWait(self.driver, 60).until(
                    EC.presence_of_element_located((By.XPATH, "//*[contains(text(), 'System Status')]"))
                )
                print("   ✅ System initialization detected")
            except:
                print("   ⚠️  System Status not found, proceeding anyway")
            
            # Find the chat input
            chat_input = WebDriverWait(self.driver, 10).until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, "[data-testid='stChatInput'] textarea"))
            )
            
            # Clear and type message
            chat_input.clear()
            chat_input.send_keys(message)
            chat_input.send_keys(Keys.RETURN)
            
            print(f"   📤 Message sent: '{message}'")
            
            # Wait for spinner to appear (processing started)
            spinner_appearance_timeout = min(spinner_timeout, 10)
            try:
                WebDriverWait(self.driver, spinner_appearance_timeout).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, "[data-testid='stSpinner']"))
                )
                print("   ⏳ Processing spinner detected")
            except:
                print("   ⚠️  No spinner detected (might be too fast)")
            
            # Wait for spinner to disappear (processing finished)
            try:
                WebDriverWait(self.driver, spinner_timeout).until_not(
                    EC.presence_of_element_located((By.CSS_SELECTOR, "[data-testid='stSpinner']"))
                )
                print("   ✅ Processing completed")
            except:
                print("   ⚠️  Spinner didn't disappear or processing took too long")
            
            # Wait for new messages to appear - try multiple selectors
            expected_count = initial_count + 2  # user message + assistant response
            print(f"   ⏳ Waiting for message count to reach {expected_count}...")
            
            # Try different message selectors in case Streamlit changed
            message_selectors = [
                "[data-testid='chatMessage']",
                "[data-testid='stChatMessage']", 
                ".stChatMessage",
                "[class*='chatMessage']",
                "[class*='ChatMessage']"
            ]
            
            def count_messages(driver):
                for selector in message_selectors:
                    elements = driver.find_elements(By.CSS_SELECTOR, selector)
                    if elements:
                        print(f"   📊 Found {len(elements)} messages with selector: {selector}")
                        return len(elements)
                return 0
            
            try:
                WebDriverWait(self.driver, response_timeout).until(
                    lambda driver: count_messages(driver) >= expected_count
                )
                
                # Get final message count using the working selector
                final_count = count_messages(self.driver)
                final_messages = []
                for selector in message_selectors:
                    elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    if elements:
                        final_messages = elements
                        break
                print(f"   📊 Final message count: {final_count}")
                
                if final_count >= expected_count:
                    # Get the assistant's response (last message)
                    last_message = final_messages[-1]
                    response_text = last_message.text
                    
                    print(f"   📥 Response length: {len(response_text)} chars")
                    print(f"   📄 Response preview: {response_text[:150]}...")
                    
                    # Check if response contains real AWS data vs generic info
                    real_bucket_indicators = [
                        'aws-mcp-test-bucket',
                        'fanwu-ai-test',
                        'elasticbeanstalk',
                        'paowang.com'
                    ]
                    generic_indicators = ['Amazon S3', 'AWS Management Console', 'create a bucket']

                    lower_response = response_text.lower()
                    success_language = (
                        "successfully created" in lower_response
                        or "bucket creation has completed" in lower_response
                    )

                    has_real_data = any(indicator in response_text for indicator in real_bucket_indicators) or "LIVE AWS" in response_text
                    has_real_data = has_real_data or success_language
                    has_generic_info = any(indicator in response_text for indicator in generic_indicators)

                    if has_real_data:
                        print(f"   ✅ Attempt {attempt_number}: Response contains REAL AWS bucket data or confirmation!")
                        return True, "real_data", response_text
                    elif has_generic_info:
                        print(f"   ❌ Attempt {attempt_number}: Response contains only GENERIC S3 information")
                        return False, "generic_info", response_text
                    elif "error" in response_text.lower():
                        print(f"   ❌ Attempt {attempt_number}: Response contains ERROR")
                        return False, "error", response_text
                    else:
                        print(f"   ❓ Attempt {attempt_number}: Response content unclear")
                        print(f"   📄 Full response: {response_text}")
                        return False, "unclear", response_text
                else:
                    print(f"   ❌ Attempt {attempt_number}: Expected {expected_count} messages, got {final_count}")
                    return False, "no_response", ""
                    
            except Exception as e:
                print(f"   ❌ Attempt {attempt_number}: Timeout waiting for response: {e}")
                return False, "timeout", ""
                
        except Exception as e:
            print(f"   ❌ Attempt {attempt_number}: Error sending message: {e}")
            return False, "send_error", ""
    
    def test_s3_buckets_twice(self):
        """Test asking for S3 buckets twice in a row to catch synchronization issues"""
        print("🧪 Testing S3 buckets request TWICE (synchronization test)")
        print("=" * 60)
        
        message = "What are my S3 buckets"
        results = []
        
        # First attempt
        print("\n🥇 FIRST ATTEMPT:")
        success1, result_type1, response_text1 = self.send_message_and_wait_for_response(message, 1)
        results.append((1, success1, result_type1, response_text1))
        
        # Short delay between attempts
        print("\n⏳ Waiting 3 seconds before second attempt...")
        time.sleep(3)
        
        # Second attempt
        print("\n🥈 SECOND ATTEMPT:")
        success2, result_type2, response_text2 = self.send_message_and_wait_for_response(message, 2)
        results.append((2, success2, result_type2, response_text2))
        
        # Analyze results
        print("\n📊 RESULTS ANALYSIS:")
        print("=" * 40)
        
        for attempt, success, result_type, _ in results:
            status = "✅ SUCCESS" if success else "❌ FAILED"
            print(f"   Attempt {attempt}: {status} ({result_type})")
        
        # Check for synchronization issues
        if success1 and not success2:
            print("\n🚨 SYNCHRONIZATION ISSUE DETECTED!")
            print("   First request succeeded, second failed - this indicates async/event loop problems")
            return False
        elif not success1 and not success2:
            print("\n❌ BOTH REQUESTS FAILED")
            print("   This indicates a fundamental issue with the orchestrator or MCP client")
            return False
        elif success1 and success2:
            print("\n🎉 BOTH REQUESTS SUCCEEDED!")
            print("   Synchronization appears to be working correctly")
            return True
        else:
            print("\n❓ UNEXPECTED PATTERN")
            print("   First failed, second succeeded - unusual but not necessarily a sync issue")
            return False
    
    def cleanup(self):
        """Clean up resources"""
        print("🧹 Cleaning up...")
        
        if self.driver:
            self.driver.quit()
            print("✅ Browser closed")
        
        if self.streamlit_process:
            self.streamlit_process.terminate()
            self.streamlit_process.wait()
            print("✅ Streamlit process terminated")

        if self.created_buckets and self.aws_session.get_credentials() is not None:
            s3_client = self.aws_session.client('s3')
            for bucket in list(self.created_buckets):
                try:
                    self._delete_bucket(s3_client, bucket)
                    print(f"✅ Deleted test bucket: {bucket}")
                    self.created_buckets.remove(bucket)
                except Exception as cleanup_exc:
                    print(f"⚠️ Failed to delete test bucket {bucket}: {cleanup_exc}")

    def _delete_bucket(self, s3_client, bucket_name):
        """Delete bucket contents and the bucket itself"""
        try:
            paginator = s3_client.get_paginator('list_object_versions')
            delete_batch = []
            for page in paginator.paginate(Bucket=bucket_name):
                for version in page.get('Versions', []):
                    delete_batch.append({'Key': version['Key'], 'VersionId': version['VersionId']})
                for marker in page.get('DeleteMarkers', []):
                    delete_batch.append({'Key': marker['Key'], 'VersionId': marker['VersionId']})
                if delete_batch:
                    s3_client.delete_objects(Bucket=bucket_name, Delete={'Objects': delete_batch})
                    delete_batch.clear()
        except ClientError:
            pass
        try:
            s3_client.delete_bucket(Bucket=bucket_name)
        except ClientError:
            pass

    def test_create_bucket_flow(self):
        """Ensure UI waits for bucket creation completion and responds with live data"""
        print("🧪 Testing S3 bucket creation flow with completion wait")
        print("=" * 60)

        credentials = self.aws_session.get_credentials()
        if credentials is None:
            print("⚠️ Skipping bucket creation UI test (no AWS credentials)")
            return True

        s3_client = self.aws_session.client('s3')

        bucket_suffix = uuid.uuid4().hex[:10]
        bucket_name = f"ws-mcp-ui-test-{int(time.time())}-{bucket_suffix}"

        message = (
            f"Create an S3 bucket named {bucket_name} and wait until it finishes creating. "
            "Let me know the result when it's done."
        )

        success, result_type, response_text = self.send_message_and_wait_for_response(
            message,
            attempt_number=1,
            spinner_timeout=150,
            response_timeout=150
        )

        if not success:
            print(f"❌ Bucket creation UI flow failed ({result_type})")
            print(f"   Response: {response_text}")
            return False

        if bucket_name not in response_text:
            print("❌ Response did not mention the bucket name")
            print(f"   Response: {response_text}")
            return False

        generic_instruction_phrases = [
            "Open the AWS Management Console",
            "choose Create bucket",
            "From the Services menu",
            "In the S3 console",
            "Click Create bucket"
        ]
        if any(phrase in response_text for phrase in generic_instruction_phrases):
            print("❌ Response fell back to static documentation instructions")
            print(f"   Response: {response_text}")
            return False

        if "LIVE AWS ACTION" not in response_text and "AWS ACTION" not in response_text:
            print("❌ Response did not indicate live AWS activity")
            print(f"   Response: {response_text}")
            return False

        # Record for cleanup
        self.created_buckets.append(bucket_name)

        try:
            waiter = s3_client.get_waiter('bucket_exists')
            waiter.wait(Bucket=bucket_name, WaiterConfig={'Delay': 3, 'MaxAttempts': 40})
            s3_client.head_bucket(Bucket=bucket_name)
        except Exception as verify_exc:
            print(f"⚠️ Unable to verify bucket existence: {verify_exc}")
            return False

        print("✅ Bucket creation UI flow succeeded")
        return True

def run_chat_ui_tests():
    """Run all Chat UI tests focusing on synchronization issues"""
    print("💬 Chat UI Tests (Synchronization Focus)")
    print("=" * 60)
    
    tester = ChatUITester()
    
    try:
        # Setup
        if not tester.setup_streamlit():
            print("❌ Failed to start Streamlit")
            return False
        
        if not tester.setup_browser():
            print("❌ Failed to setup browser")
            return False
        
        # Run tests
        tests = [
            ("UI Loads", tester.test_ui_loads),
            ("S3 Buckets Twice (Sync Test)", tester.test_s3_buckets_twice),
            ("Create S3 Bucket (Wait & Confirm)", tester.test_create_bucket_flow),
        ]
        
        passed = 0
        total = len(tests)
        
        for test_name, test_func in tests:
            print(f"\n📋 Running: {test_name}")
            try:
                if test_func():
                    print(f"✅ {test_name} - PASSED")
                    passed += 1
                else:
                    print(f"❌ {test_name} - FAILED")
            except Exception as e:
                print(f"❌ {test_name} - ERROR: {e}")
        
        print(f"\n📊 Final Results: {passed}/{total} UI tests passed")
        
        if passed == total:
            print("🎉 All Chat UI tests passed!")
            return True
        else:
            print("⚠️  Some UI tests failed - likely synchronization issues detected")
            return False
            
    finally:
        tester.cleanup()

if __name__ == "__main__":
    success = run_chat_ui_tests()
    if not success:
        sys.exit(1)
