#!/usr/bin/env python3
"""
AWS MCP Client - Communicates with the AWS MCP Server for resource operations
"""
import asyncio
import json
import logging
import subprocess
import sys
from typing import Dict, List, Any, Optional
import os

logger = logging.getLogger(__name__)

class AWSMCPClient:
    """Client for communicating with AWS MCP Server"""
    
    def __init__(self):
        self.server_process = None
        self.server_path = os.path.join(os.path.dirname(__file__), "aws_mcp_server.py")
        
    async def start_server(self):
        """Start the MCP server process"""
        try:
            # Start the MCP server as a subprocess
            self.server_process = await asyncio.create_subprocess_exec(
                sys.executable, self.server_path,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            # Give the server a moment to start
            await asyncio.sleep(0.5)
            
            # Check if the process is still running
            if self.server_process.returncode is not None:
                stderr_output = await self.server_process.stderr.read()
                raise Exception(f"MCP server process failed to start: {stderr_output.decode()}")
            
            # Send initialization request
            init_request = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {
                        "name": "aws-deployment-assistant",
                        "version": "1.0.0"
                    }
                }
            }
            
            await self._send_request(init_request)
            response = await self._read_response()
            
            if response.get("error"):
                raise Exception(f"MCP server initialization failed: {response['error']}")
            
            # Send "initialized" notification to complete the handshake
            initialized_notification = {
                "jsonrpc": "2.0",
                "method": "notifications/initialized"
            }
            await self._send_request(initialized_notification)
            
            # Small delay to let the server process the notification
            await asyncio.sleep(0.1)
                
            logger.info("AWS MCP Server initialized successfully")
            return True
            
        except Exception as e:
            logger.error(f"Failed to start MCP server: {e}")
            if self.server_process and self.server_process.returncode is None:
                self.server_process.terminate()
                await self.server_process.wait()
                self.server_process = None
            return False
    
    async def stop_server(self):
        """Stop the MCP server process"""
        if self.server_process:
            self.server_process.terminate()
            await self.server_process.wait()
            self.server_process = None
    
    async def _send_request(self, request: Dict[str, Any]):
        """Send a JSON-RPC request to the server"""
        if not self.server_process or not self.server_process.stdin:
            raise Exception("MCP server not started")
            
        request_json = json.dumps(request) + "\n"
        self.server_process.stdin.write(request_json.encode())
        await self.server_process.stdin.drain()
    
    async def _read_response(self) -> Dict[str, Any]:
        """Read a JSON-RPC response from the server"""
        if not self.server_process or not self.server_process.stdout:
            raise Exception("MCP server not started")
            
        line = await self.server_process.stdout.readline()
        if not line:
            raise Exception("MCP server closed connection")
            
        return json.loads(line.decode().strip())
    
    async def list_tools(self) -> List[Dict[str, Any]]:
        """Get available AWS tools from MCP server"""
        try:
            request = {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/list"
            }
            
            await self._send_request(request)
            response = await self._read_response()
            
            if response.get("error"):
                logger.error(f"Failed to list tools: {response['error']}")
                return []
                
            return response.get("result", {}).get("tools", [])
            
        except Exception as e:
            logger.error(f"Error listing tools: {e}")
            return []
    
    async def call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Call a specific AWS tool via MCP server"""
        try:
            request = {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {
                    "name": tool_name,
                    "arguments": arguments
                }
            }
            
            await self._send_request(request)
            response = await self._read_response()
            
            if response.get("error"):
                return {
                    "success": False,
                    "error": response["error"]["message"],
                    "error_code": response["error"].get("code", "UNKNOWN")
                }
            
            # Parse the result content
            result = response.get("result", {})
            content = result.get("content", [])
            
            if content and len(content) > 0:
                text_content = content[0].get("text", "{}")
                try:
                    return json.loads(text_content)
                except json.JSONDecodeError:
                    return {"success": False, "error": f"Invalid response format: {text_content}"}
            
            return {"success": False, "error": "No content in response"}
            
        except Exception as e:
            logger.error(f"Error calling tool {tool_name}: {e}")
            return {"success": False, "error": str(e)}
    
    async def list_aws_resources(
        self,
        resource_type: str,
        max_results: int = 20,
        region: Optional[str] = None,
        fetch_all: bool = False
    ) -> Dict[str, Any]:
        """List AWS resources of a specific type"""
        arguments = {
            "type_name": resource_type,
            "max_results": max_results
        }
        if region:
            arguments["region"] = region
        if fetch_all:
            arguments["fetch_all"] = True
            
        return await self.call_tool("aws_list_resources", arguments)
    
    async def get_aws_resource(self, resource_type: str, identifier: str) -> Dict[str, Any]:
        """Get details of a specific AWS resource"""
        return await self.call_tool("aws_get_resource", {
            "type_name": resource_type,
            "identifier": identifier
        })
    
    async def create_aws_resource(self, resource_type: str, desired_state: Dict[str, Any], client_token: Optional[str] = None) -> Dict[str, Any]:
        """Create a new AWS resource"""
        arguments = {
            "type_name": resource_type,
            "desired_state": desired_state
        }
        if client_token:
            arguments["client_token"] = client_token
            
        return await self.call_tool("aws_create_resource", arguments)
    
    async def update_aws_resource(self, resource_type: str, identifier: str, patch_document: Dict[str, Any]) -> Dict[str, Any]:
        """Update an existing AWS resource"""
        return await self.call_tool("aws_update_resource", {
            "type_name": resource_type,
            "identifier": identifier,
            "patch_document": patch_document
        })
    
    async def delete_aws_resource(self, resource_type: str, identifier: str) -> Dict[str, Any]:
        """Delete an AWS resource"""
        return await self.call_tool("aws_delete_resource", {
            "type_name": resource_type,
            "identifier": identifier
        })
    
    async def get_operation_status(self, request_token: str) -> Dict[str, Any]:
        """Get the status of an AWS operation"""
        return await self.call_tool("aws_get_operation_status", {
            "request_token": request_token
        })

# Singleton instance for use across the application
_mcp_client = None

async def get_mcp_client() -> AWSMCPClient:
    """Get or create the global MCP client instance"""
    global _mcp_client
    if _mcp_client is None:
        _mcp_client = AWSMCPClient()
        if not await _mcp_client.start_server():
            raise Exception("Failed to initialize AWS MCP client")
    return _mcp_client

async def cleanup_mcp_client():
    """Cleanup the global MCP client instance"""
    global _mcp_client
    if _mcp_client:
        await _mcp_client.stop_server()
        _mcp_client = None
