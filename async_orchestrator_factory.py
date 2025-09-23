#!/usr/bin/env python3
"""
Async Orchestrator Factory - Creates orchestrator in proper async context

This module handles the creation of the OnboardingOrchestrator and MCP client
within the background event loop to avoid synchronization issues.
"""
import asyncio
import logging
from combined_onboarding_system import OnboardingOrchestrator

logger = logging.getLogger(__name__)

async def create_orchestrator_async() -> OnboardingOrchestrator:
    """
    Create and initialize the OnboardingOrchestrator in an async context.
    
    This function runs in the background event loop and properly initializes
    all async components (docs agent, MCP client) without event loop conflicts.
    
    Returns:
        Fully initialized OnboardingOrchestrator
    """
    logger.info("🔧 Creating orchestrator in background event loop...")
    
    try:
        # Create orchestrator
        orchestrator = OnboardingOrchestrator()
        logger.debug("✅ Orchestrator object created")
        
        # Ensure all async components are properly set up
        await orchestrator.ensure_setup()
        logger.debug("✅ Orchestrator setup completed")
        
        # Verify MCP client is working
        if orchestrator._mcp_client:
            try:
                tools = await orchestrator._mcp_client.list_tools()
                logger.info(f"✅ MCP client ready with {len(tools)} tools")
            except Exception as e:
                logger.warning(f"⚠️ MCP client test failed: {e}")
        else:
            logger.warning("⚠️ MCP client not available")
        
        logger.info("🎉 Orchestrator successfully created and initialized")
        return orchestrator
        
    except Exception as e:
        logger.error(f"💥 Failed to create orchestrator: {e}")
        raise

class AsyncOrchestratorWrapper:
    """
    Wrapper that provides sync interface to async orchestrator operations.
    
    This class bridges the gap between Streamlit's sync nature and the
    orchestrator's async operations.
    """
    
    def __init__(self, loop_thread, orchestrator):
        self.loop_thread = loop_thread
        self.orchestrator = orchestrator
        logger.info("🔗 Async orchestrator wrapper created")
    
    def process_user_request(self, user_input: str, user_id: str, timeout: float = 60.0) -> str:
        """
        Process user request synchronously (blocks until complete).
        
        Args:
            user_input: The user's message/question
            user_id: Unique identifier for the user
            timeout: Maximum time to wait for response (seconds)
            
        Returns:
            The orchestrator's response string
            
        Raises:
            TimeoutError: If the operation times out
            Exception: Any error from the orchestrator
        """
        try:
            logger.debug(f"📤 Processing request: '{user_input[:50]}...'")
            
            # Run the async operation in the background loop
            response = self.loop_thread.run(
                self.orchestrator.process_user_request(user_input, user_id),
                timeout=timeout
            )
            
            logger.debug(f"📥 Response ready (length: {len(response)} chars)")
            return response
            
        except Exception as e:
            logger.error(f"💥 Request processing failed: {e}")
            return f"I encountered an error processing your request: {str(e)}"
    
    def get_status(self) -> dict:
        """
        Get status information about the orchestrator (sync operation).
        
        Returns:
            Dictionary with status information
        """
        return {
            "loop_running": self.loop_thread.is_running,
            "mcp_client_available": self.orchestrator._mcp_client is not None,
            "setup_complete": self.orchestrator._setup_complete
        }