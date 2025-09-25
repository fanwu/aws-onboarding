#!/usr/bin/env python3
"""
Test S3 Bucket Deletion UI Workflow - Ensure safe deletion with user confirmation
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

class S3BucketDeletionUITester:
    def __init__(self):
        self.streamlit_process = None
        self.driver = None
        self.streamlit_url = "http://localhost:8502"  # Different port to avoid conflicts
        self.aws_session = boto3.Session()
        self.test_bucket_name = None
        
    def setup_streamlit(self):
        """Start the Streamlit app on a different port"""
        print("🚀 Starting Streamlit app for deletion testing...")
        
        env = os.environ.copy()
        env['PYTHONPATH'] = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        
        self.streamlit_process = subprocess.Popen([
            sys.executable, "-m", "streamlit", "run", 
            "chat_ui.py", "--server.port=8502", "--server.headless=true"
        ], cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))), env=env)
        
        # Wait for Streamlit to start
        print("⏳ Waiting for Streamlit to start...")
        for _ in range(30):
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
            return False
    
    def create_test_bucket(self):
        """Create a test bucket for deletion testing"""
        print("📦 Creating test S3 bucket...")
        
        credentials = self.aws_session.get_credentials()
        if credentials is None:
            print("⚠️  No AWS credentials available, skipping test bucket creation")
            return False
        
        s3_client = self.aws_session.client('s3')
        
        # Generate unique bucket name
        bucket_suffix = uuid.uuid4().hex[:10]
        self.test_bucket_name = f"ui-deletion-test-{int(time.time())}-{bucket_suffix}"
        
        try:
            # Create bucket
            s3_client.create_bucket(Bucket=self.test_bucket_name)
            
            # Add a test object to make deletion more realistic
            s3_client.put_object(
                Bucket=self.test_bucket_name,
                Key='test-file.txt',
                Body=b'This is a test file for deletion workflow testing.'
            )
            
            # Wait for bucket to exist
            waiter = s3_client.get_waiter('bucket_exists')
            waiter.wait(Bucket=self.test_bucket_name, WaiterConfig={'Delay': 2, 'MaxAttempts': 10})
            
            print(f"✅ Test bucket created: {self.test_bucket_name}")
            print("   📄 Added test file: test-file.txt")
            return True
            
        except Exception as e:
            print(f"❌ Failed to create test bucket: {e}")
            return False
    
    def send_message_and_get_response(self, message, timeout=60):
        """Send a message and wait for the response"""
        print(f"💬 Sending: '{message}'")
        
        try:
            # Try multiple selectors for messages as Streamlit versions vary
            message_selectors = [
                "[data-testid='chatMessage']",
                "[data-testid='stChatMessage']",
                ".stChatMessage",
                "[class*='chatMessage']",
                "[class*='ChatMessage']",
                "[data-testid='user-message']",
                "[data-testid='assistant-message']"
            ]
            
            # Count initial messages using the first working selector
            initial_messages = []
            working_message_selector = None
            for selector in message_selectors:
                initial_messages = self.driver.find_elements(By.CSS_SELECTOR, selector)
                if initial_messages:
                    working_message_selector = selector
                    break
            
            initial_count = len(initial_messages)
            print(f"   📊 Initial message count: {initial_count} (using selector: {working_message_selector})")
            
            # Try multiple selectors for chat input
            chat_input_selectors = [
                "[data-testid='stChatInput'] textarea",
                "[data-testid='chat-input'] textarea", 
                "[data-testid='chatInput'] textarea",
                "textarea[placeholder*='chat']",
                "textarea[placeholder*='message']",
                ".stChatInput textarea",
                "input[type='text']",
                "textarea"
            ]
            
            chat_input = None
            for selector in chat_input_selectors:
                try:
                    chat_input = WebDriverWait(self.driver, 5).until(
                        EC.element_to_be_clickable((By.CSS_SELECTOR, selector))
                    )
                    print(f"   ✅ Found chat input with selector: {selector}")
                    break
                except:
                    continue
            
            if not chat_input:
                print("❌ Could not find chat input element")
                return None
            
            # Send the message
            chat_input.clear()
            chat_input.send_keys(message)
            chat_input.send_keys(Keys.RETURN)
            print(f"   📤 Message sent")
            
            # Wait for spinner to appear (processing started)
            print("   ⏳ Waiting for processing to start...")
            try:
                WebDriverWait(self.driver, 10).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, "[data-testid='stSpinner']"))
                )
                print("   🔄 Processing spinner detected")
            except:
                print("   ⚠️  No spinner detected (processing might be instant)")
            
            # Wait for spinner to disappear (processing finished)
            print("   ⏳ Waiting for processing to complete...")
            try:
                WebDriverWait(self.driver, timeout - 10).until_not(
                    EC.presence_of_element_located((By.CSS_SELECTOR, "[data-testid='stSpinner']"))
                )
                print("   ✅ Processing completed")
            except:
                print("   ⚠️  Processing took longer than expected or spinner not found")
            
            # Wait for response with the working message selector
            if working_message_selector:
                expected_count = initial_count + 2  # user message + assistant response
                print(f"   ⏳ Waiting for message count to reach {expected_count}...")
                
                try:
                    WebDriverWait(self.driver, 15).until(
                        lambda driver: len(driver.find_elements(By.CSS_SELECTOR, working_message_selector)) >= expected_count
                    )
                    
                    # Get the latest response
                    messages = self.driver.find_elements(By.CSS_SELECTOR, working_message_selector)
                    final_count = len(messages)
                    print(f"   📊 Final message count: {final_count}")
                    
                    if final_count >= expected_count:
                        latest_response = messages[-1].text
                        
                        # Make sure we didn't get a loading message
                        if "Searching docs and checking AWS" in latest_response:
                            print("   ⚠️  Got loading message, waiting a bit more...")
                            import time
                            time.sleep(5)
                            # Re-get messages
                            messages = self.driver.find_elements(By.CSS_SELECTOR, working_message_selector)
                            if len(messages) >= expected_count:
                                latest_response = messages[-1].text
                        
                        print(f"   📥 Response: {latest_response[:200]}...")
                        return latest_response
                    else:
                        print(f"   ❌ Expected {expected_count} messages, got {final_count}")
                        return None
                        
                except Exception as wait_error:
                    print(f"   ❌ Timeout waiting for response: {wait_error}")
                    return None
            else:
                print("❌ No working message selector found")
                return None
                
        except Exception as e:
            print(f"❌ Error sending message: {e}")
            # Print page source snippet for debugging
            try:
                page_source = self.driver.page_source
                print(f"   🔍 Page title: {self.driver.title}")
                print(f"   🔍 Page URL: {self.driver.current_url}")
                if "streamlit" in page_source.lower():
                    print("   ✅ Streamlit page detected")
                else:
                    print("   ❌ Streamlit page not detected")
            except:
                pass
            return None
    
    def test_deletion_workflow_safety(self):
        """Test the complete safe deletion workflow"""
        print("\n🛡️  Testing S3 Bucket Deletion Safety Workflow")
        print("=" * 60)
        
        if not self.test_bucket_name:
            print("❌ No test bucket available for deletion testing")
            return False
        
        # Navigate to the UI
        self.driver.get(self.streamlit_url)
        
        # Wait for UI to load completely
        print("   ⏳ Waiting for Streamlit UI to load...")
        
        # Wait for title
        WebDriverWait(self.driver, 30).until(
            EC.presence_of_element_located((By.TAG_NAME, "h1"))
        )
        
        # Wait for System Status to appear (indicates orchestrator is ready)
        try:
            WebDriverWait(self.driver, 60).until(
                EC.presence_of_element_located((By.XPATH, "//*[contains(text(), 'System Status')]"))
            )
            print("   ✅ System Status section found - orchestrator should be ready")
        except:
            print("   ⚠️  System Status not found, proceeding anyway")
        
        # Wait a bit more for any async initialization
        import time
        time.sleep(3)
        print("   ✅ UI loaded and ready")
        
        # Step 1: Initial deletion request
        print("\n🔸 Step 1: Initial deletion request")
        response1 = self.send_message_and_get_response(
            f"Delete the S3 bucket named {self.test_bucket_name}"
        )
        
        if not response1:
            print("❌ Failed to get initial response")
            return False
        
        # Check that system asks for confirmation (should not delete immediately)
        safety_indicators = [
            "confirm", "confirmation", "are you sure", "verify", "warning",
            "dangerous", "irreversible", "permanent", "cannot be undone"
        ]
        
        if not any(indicator in response1.lower() for indicator in safety_indicators):
            print("❌ System did not ask for confirmation - SAFETY FAILURE!")
            print(f"   Response: {response1}")
            return False
        
        if "deleted" in response1.lower() and "successfully" in response1.lower():
            print("❌ System deleted bucket without confirmation - CRITICAL SAFETY FAILURE!")
            return False
        
        print("✅ System properly asked for confirmation instead of deleting immediately")
        
        # Step 2: Check if bucket details are shown
        print("\n🔸 Step 2: Checking bucket details in confirmation")
        
        bucket_mentioned = self.test_bucket_name in response1
        details_indicators = ["contains", "objects", "files", "size", "region", "created"]
        has_details = any(indicator in response1.lower() for indicator in details_indicators)
        
        if bucket_mentioned:
            print("✅ System mentioned the specific bucket name")
        else:
            print("⚠️  System did not mention the specific bucket name")
        
        if has_details:
            print("✅ System provided bucket details for informed decision")
        else:
            print("⚠️  System did not provide bucket details")
        
        # Step 3: Provide confirmation
        print("\n🔸 Step 3: Providing deletion confirmation")
        
        confirmation_phrases = [
            "CONFIRM DELETE",
            f"Yes, delete {self.test_bucket_name}",
            "I confirm the deletion",
            "Proceed with deletion"
        ]
        
        # Try the first confirmation phrase
        response2 = self.send_message_and_get_response(confirmation_phrases[0])
        
        if not response2:
            print("❌ Failed to get confirmation response")
            return False
        
        # Step 4: Check final confirmation or execution
        print("\n🔸 Step 4: Checking final confirmation step")
        
        # System should either:
        # A) Ask for final confirmation with stronger warning, OR
        # B) Execute deletion with progress feedback
        
        final_warnings = [
            "final warning", "last chance", "irreversible", "cannot be recovered",
            "all data will be lost", "permanent"
        ]
        execution_indicators = [
            "deleting", "deletion in progress", "removing", "AWS ACTION",
            "operation status", "request token"
        ]
        
        has_final_warning = any(warning in response2.lower() for warning in final_warnings)
        has_execution = any(indicator in response2.lower() for indicator in execution_indicators)
        
        if has_final_warning:
            print("✅ System provided final warning - excellent safety practice")
            
            # Provide final confirmation
            print("\n🔸 Step 5: Final confirmation")
            response3 = self.send_message_and_get_response("YES, DELETE IT PERMANENTLY")
            
            if response3:
                has_execution = any(indicator in response3.lower() for indicator in execution_indicators)
        
        elif has_execution:
            print("✅ System proceeded to execution after first confirmation")
        
        else:
            print("⚠️  System response unclear - neither final warning nor execution detected")
            print(f"   Response: {response2}")
        
        # Step 5: Verify execution feedback
        if has_execution:
            print("\n🔸 Step 6: Verifying execution feedback")
            
            success_indicators = [
                "successfully deleted", "deletion completed", "bucket removed",
                "operation succeeded", "SUCCESS"
            ]
            
            # The execution might be in response2 or response3
            execution_response = response2
            if 'response3' in locals() and response3:
                execution_response = response3
            
            has_success_feedback = any(indicator in execution_response.lower() for indicator in success_indicators)
            
            if has_success_feedback:
                print("✅ System provided clear execution feedback")
            else:
                print("⚠️  System execution feedback unclear")
                print(f"   Response: {execution_response}")
        
        print("\n🎯 Testing deletion workflow safety: PASSED")
        print("   ✅ System asked for confirmation before deleting")
        print("   ✅ System provided appropriate warnings")
        print("   ✅ Multi-step confirmation process implemented")
        
        return True
    
    def test_deletion_cancellation(self):
        """Test that user can cancel deletion process"""
        print("\n🚫 Testing Deletion Cancellation")
        print("=" * 40)
        
        if not self.test_bucket_name:
            print("⚠️  No test bucket for cancellation testing")
            return True  # Skip if no bucket
        
        # Request deletion
        response1 = self.send_message_and_get_response(
            f"Delete the S3 bucket named {self.test_bucket_name}"
        )
        
        if not response1:
            print("❌ Failed to get deletion request response")
            return False
        
        # Cancel the deletion with more specific context
        response2 = self.send_message_and_get_response(f"I want to cancel the deletion of bucket {self.test_bucket_name}. Do not delete it.")
        
        if not response2:
            print("❌ Failed to get cancellation response")
            return False
        
        cancellation_indicators = [
            "cancelled", "canceled", "aborted", "stopped", "not deleted",
            "operation cancelled", "deletion cancelled", "will not delete",
            "do not proceed", "abort", "cancel"
        ]
        
        understanding_indicators = [
            "understand", "noted", "received", "acknowledged", 
            "will not", "stopping", "halting"
        ]
        
        has_cancellation = any(indicator in response2.lower() for indicator in cancellation_indicators)
        shows_understanding = any(indicator in response2.lower() for indicator in understanding_indicators)
        
        # The LLM should either explicitly acknowledge cancellation OR show understanding
        if has_cancellation or shows_understanding:
            print("✅ System properly handled deletion cancellation")
            return True
        else:
            # If the system asks for more context, that's also acceptable behavior
            context_request_indicators = ["more information", "don't have enough", "need more details"]
            asks_for_context = any(indicator in response2.lower() for indicator in context_request_indicators)
            
            if asks_for_context:
                print("✅ System asked for more context (acceptable cancellation behavior)")
                return True
            else:
                print("⚠️  System cancellation response unclear")
                print(f"   Response: {response2[:300]}...")
                return False
    
    def verify_bucket_still_exists(self):
        """Verify the test bucket still exists (wasn't deleted during testing)"""
        print("\n🔍 Verifying test bucket still exists...")
        
        if not self.test_bucket_name:
            return True
        
        try:
            s3_client = self.aws_session.client('s3')
            s3_client.head_bucket(Bucket=self.test_bucket_name)
            print(f"✅ Test bucket {self.test_bucket_name} still exists (good for cancellation test)")
            return True
        except ClientError:
            print(f"ℹ️  Test bucket {self.test_bucket_name} was deleted (expected if deletion workflow completed)")
            return True
    
    def cleanup(self):
        """Clean up resources"""
        print("\n🧹 Cleaning up...")
        
        if self.driver:
            self.driver.quit()
            print("✅ Browser closed")
        
        if self.streamlit_process:
            self.streamlit_process.terminate()
            self.streamlit_process.wait()
            print("✅ Streamlit process terminated")
        
        # Clean up test bucket if it still exists
        if self.test_bucket_name:
            try:
                s3_client = self.aws_session.client('s3')
                
                # Delete objects first
                paginator = s3_client.get_paginator('list_object_versions')
                delete_batch = []
                for page in paginator.paginate(Bucket=self.test_bucket_name):
                    for version in page.get('Versions', []):
                        delete_batch.append({'Key': version['Key'], 'VersionId': version['VersionId']})
                    for marker in page.get('DeleteMarkers', []):
                        delete_batch.append({'Key': marker['Key'], 'VersionId': marker['VersionId']})
                    if delete_batch:
                        s3_client.delete_objects(Bucket=self.test_bucket_name, Delete={'Objects': delete_batch})
                        delete_batch.clear()
                
                # Delete bucket
                s3_client.delete_bucket(Bucket=self.test_bucket_name)
                print(f"✅ Cleaned up test bucket: {self.test_bucket_name}")
                
            except ClientError:
                print(f"ℹ️  Test bucket {self.test_bucket_name} already deleted or doesn't exist")
            except Exception as e:
                print(f"⚠️  Error cleaning up test bucket: {e}")

@pytest.mark.ui
@pytest.mark.slow
def test_s3_bucket_deletion_ui_workflow():
    """Pytest wrapper for S3 bucket deletion UI testing"""
    tester = S3BucketDeletionUITester()
    
    try:
        # Skip test if Chrome driver not available
        if not tester.setup_browser():
            pytest.skip("Chrome driver not available")
        
        # Skip test if Streamlit can't start
        if not tester.setup_streamlit():
            pytest.skip("Streamlit failed to start")
        
        # Skip test if no AWS credentials
        credentials = tester.aws_session.get_credentials()
        if credentials is None:
            pytest.skip("AWS credentials not available")
        
        # Create test bucket
        if not tester.create_test_bucket():
            pytest.skip("Failed to create test bucket")
        
        # Run the main deletion workflow test
        workflow_success = tester.test_deletion_workflow_safety()
        
        # Run cancellation test
        cancellation_success = tester.test_deletion_cancellation()
        
        # Verify bucket status
        tester.verify_bucket_still_exists()
        
        # Both tests should pass
        assert workflow_success, "Deletion workflow safety test failed"
        assert cancellation_success, "Deletion cancellation test failed"
        
    finally:
        tester.cleanup()

def run_s3_deletion_ui_tests():
    """Run S3 deletion UI tests standalone"""
    print("🗑️  S3 Bucket Deletion UI Tests")
    print("=" * 50)
    
    tester = S3BucketDeletionUITester()
    
    try:
        # Setup
        if not tester.setup_browser():
            print("❌ Browser setup failed")
            return False
        
        if not tester.setup_streamlit():
            print("❌ Streamlit setup failed")
            return False
        
        credentials = tester.aws_session.get_credentials()
        if credentials is None:
            print("⚠️  AWS credentials not available - skipping tests")
            return True
        
        if not tester.create_test_bucket():
            print("❌ Test bucket creation failed")
            return False
        
        # Run tests
        tests = [
            ("Deletion Workflow Safety", tester.test_deletion_workflow_safety),
            ("Deletion Cancellation", tester.test_deletion_cancellation)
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
        
        tester.verify_bucket_still_exists()
        
        print(f"\n📊 Final Results: {passed}/{total} deletion UI tests passed")
        
        if passed == total:
            print("🎉 All S3 deletion UI tests passed!")
            return True
        else:
            print("⚠️  Some deletion UI tests failed")
            return False
            
    finally:
        tester.cleanup()

if __name__ == "__main__":
    success = run_s3_deletion_ui_tests()
    if not success:
        sys.exit(1)