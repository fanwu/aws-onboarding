# enhanced_chat_ui.py
import streamlit as st
from anthropic import Anthropic
from combined_onboarding_system import OnboardingOrchestrator
import asyncio
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging to show INFO level
import logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

st.title("🚀 AWS Deployment Assistant with Smart Documentation")

# Initialize systems
if 'orchestrator' not in st.session_state:
    st.session_state.orchestrator = OnboardingOrchestrator()

if 'messages' not in st.session_state:
    st.session_state.messages = [{
        "role": "assistant",
        "content": """Hi! I'm your AWS deployment assistant with access to:
        
🚀 **AWS Operations**: Deploy, configure, and manage your infrastructure
📚 **Documentation**: Best practices, architecture patterns, and design guidelines

What would you like to know about deploying your application?"""
    }]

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
            # Simple approach: use asyncio.run in a clean way
            try:
                # Create a new event loop for this request
                import nest_asyncio
                nest_asyncio.apply()
                
                response = asyncio.run(st.session_state.orchestrator.process_user_request(
                    prompt, 
                    user_id="demo_user"
                ))
            except Exception as e:
                st.error(f"Error processing request: {e}")
                response = "I encountered an error processing your request. Please try again."
            
            st.markdown(response)
            st.session_state.messages.append({"role": "assistant", "content": response})