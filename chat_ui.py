# enhanced_chat_ui.py
import streamlit as st
import os
import logging
from dotenv import load_dotenv
from streamlit_async_helper import LoopThread
from async_orchestrator_factory import create_orchestrator_async, AsyncOrchestratorWrapper

# Load environment variables
load_dotenv()

# Configure logging to show INFO level
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

st.title("🚀 AWS Deployment Assistant with Smart Documentation")

# Initialize async orchestrator using the LoopThread pattern
@st.cache_resource(show_spinner="🔄 Initializing AWS assistant...")
def get_async_orchestrator():
    """
    Create and cache the async orchestrator with background event loop.
    
    This runs once per Streamlit session and creates:
    1. A background thread with asyncio event loop
    2. An orchestrator with MCP client in that loop
    3. A sync wrapper for Streamlit to use
    """
    try:
        # Create background event loop
        loop_thread = LoopThread()
        
        # Initialize orchestrator in the background loop
        orchestrator = loop_thread.run(create_orchestrator_async(), timeout=30)
        
        # Create sync wrapper
        wrapper = AsyncOrchestratorWrapper(loop_thread, orchestrator)
        
        return wrapper
    except Exception as e:
        st.error(f"Failed to initialize AWS assistant: {e}")
        st.stop()

# Get the cached orchestrator wrapper
orchestrator_wrapper = get_async_orchestrator()

if 'messages' not in st.session_state:
    st.session_state.messages = [{
        "role": "assistant",
        "content": """Hi! I'm your AWS deployment assistant with access to:
        
🚀 **AWS Operations**: Deploy, configure, and manage your infrastructure
📚 **Documentation**: Best practices, architecture patterns, and design guidelines

What would you like to know about deploying your application?"""
    }]

# Add status sidebar for debugging
with st.sidebar:
    st.header("🔧 System Status")
    
    try:
        status = orchestrator_wrapper.get_status()
        
        st.metric("Event Loop", "🟢 Running" if status["loop_running"] else "🔴 Stopped")
        st.metric("MCP Client", "🟢 Available" if status["mcp_client_available"] else "🔴 Unavailable")
        st.metric("Setup", "🟢 Complete" if status["setup_complete"] else "🔴 Incomplete")
        
        if st.button("🔄 Refresh Status"):
            st.rerun()
            
    except Exception as e:
        st.error(f"Status check failed: {e}")

# Chat interface
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# User input
if prompt := st.chat_input("Ask about deployment or architecture..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    
    with st.chat_message("user"):
        st.markdown(prompt)
    
    with st.chat_message("assistant"):
        with st.spinner("Searching docs and checking AWS..."):
            try:
                # Use the sync wrapper - no event loop conflicts!
                response = orchestrator_wrapper.process_user_request(
                    prompt, 
                    user_id="demo_user",
                    timeout=60.0
                )
            except Exception as e:
                st.error(f"Error processing request: {e}")
                response = "I encountered an error processing your request. Please try again."
            
            st.markdown(response)
            st.session_state.messages.append({"role": "assistant", "content": response})