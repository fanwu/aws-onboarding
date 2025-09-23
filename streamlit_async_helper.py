#!/usr/bin/env python3
"""
Streamlit Async Helper - Background event loop for async operations in Streamlit

This module provides a clean way to run async operations in Streamlit without
event loop conflicts. Based on best practices from the Streamlit community.
"""
import asyncio
import threading
import logging
from typing import Any, Coroutine, Optional
import concurrent.futures

logger = logging.getLogger(__name__)

class LoopThread:
    """
    Manages a background asyncio event loop in a separate thread.
    
    This allows Streamlit (which runs synchronously) to safely execute
    async operations without creating event loop conflicts.
    """
    
    def __init__(self):
        """Initialize and start the background event loop thread"""
        self.loop = asyncio.new_event_loop()
        self._ready = threading.Event()
        self._shutdown = threading.Event()
        self._t = threading.Thread(target=self._runner, daemon=True)
        self._t.start()
        
        # Wait for the loop to be ready
        if not self._ready.wait(timeout=10):
            raise RuntimeError("Failed to start background event loop within 10 seconds")
        
        logger.info("🔄 Background async event loop started successfully")
    
    def _runner(self):
        """Main runner for the background thread"""
        try:
            asyncio.set_event_loop(self.loop)
            self._ready.set()
            logger.debug("🔄 Background event loop thread started")
            self.loop.run_forever()
        except Exception as e:
            logger.error(f"💥 Background event loop failed: {e}")
        finally:
            logger.debug("🔄 Background event loop thread stopping")
    
    def run(self, coro: Coroutine, timeout: Optional[float] = None) -> Any:
        """
        Run an async coroutine on the background loop and return its result synchronously.
        
        Args:
            coro: The coroutine to execute
            timeout: Maximum time to wait for completion (seconds)
            
        Returns:
            The result of the coroutine
            
        Raises:
            concurrent.futures.TimeoutError: If timeout is exceeded
            Exception: Any exception raised by the coroutine
        """
        if self._shutdown.is_set():
            raise RuntimeError("LoopThread has been shut down")
        
        try:
            fut = asyncio.run_coroutine_threadsafe(coro, self.loop)
            return fut.result(timeout)
        except concurrent.futures.TimeoutError:
            logger.error(f"⏰ Async operation timed out after {timeout}s")
            raise
        except Exception as e:
            logger.error(f"💥 Async operation failed: {e}")
            raise
    
    def submit(self, coro: Coroutine) -> concurrent.futures.Future:
        """
        Submit a coroutine to run in the background (fire-and-forget).
        
        Args:
            coro: The coroutine to execute
            
        Returns:
            A Future that can be used to check status or get results later
        """
        if self._shutdown.is_set():
            raise RuntimeError("LoopThread has been shut down")
        
        return asyncio.run_coroutine_threadsafe(coro, self.loop)
    
    def stop(self):
        """
        Gracefully stop the background event loop and thread.
        
        Note: This is usually not needed in Streamlit apps since the thread
        is marked as daemon and will be cleaned up when the process exits.
        """
        if self._shutdown.is_set():
            return
        
        logger.info("🛑 Stopping background event loop...")
        self._shutdown.set()
        
        self.loop.call_soon_threadsafe(self.loop.stop)
        
        # Wait for thread to finish
        if self._t.is_alive():
            self._t.join(timeout=5)
            if self._t.is_alive():
                logger.warning("⚠️ Background thread did not stop cleanly")
        
        logger.info("✅ Background event loop stopped")
    
    @property
    def is_running(self) -> bool:
        """Check if the background loop is still running"""
        return not self._shutdown.is_set() and self._t.is_alive()

# Convenience function for simple use cases
def run_async(coro: Coroutine, timeout: Optional[float] = None) -> Any:
    """
    Simple wrapper to run a single async operation.
    
    Note: This creates a new LoopThread for each call, which is less efficient
    than reusing a cached LoopThread instance.
    """
    loop_thread = LoopThread()
    try:
        return loop_thread.run(coro, timeout)
    finally:
        loop_thread.stop()