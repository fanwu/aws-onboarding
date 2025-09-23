#!/usr/bin/env python3
"""
AWS MCP Server - Provides AWS Cloud Control API access through MCP protocol
"""
import asyncio
import json
import logging
import os
from typing import Any, Dict, List, Optional, Sequence
import boto3
from botocore.exceptions import ClientError, NoCredentialsError
from mcp.server import Server
from mcp.server.models import InitializationOptions
from mcp.types import (
    Tool,
    TextContent,
    ImageContent,
    EmbeddedResource,
    LoggingLevel
)
import mcp.server.stdio
import mcp.types as types

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("aws-mcp-server")

class AWSCloudControlClient:
    """AWS Cloud Control API client wrapper"""
    
    def __init__(self, region: str = None):
        self.region = region or os.getenv('AWS_DEFAULT_REGION', 'us-east-1')
        self.session = boto3.Session()
        
        try:
            self.cloud_control = self.session.client('cloudcontrol', region_name=self.region)
            
            # Setup debug logging based on current logger level
            self._setup_debug_logging()
            
            # Get the actual API endpoint from the client
            api_endpoint = self.cloud_control._endpoint.host
            logger.debug(f"🌐 AWS Cloud Control API Endpoint: {api_endpoint}")
            
            # Test credentials
            logger.info("🔍 Testing AWS Cloud Control API access with sample call...")
            logger.debug(f"📡 Making API call: list_resources(TypeName='AWS::S3::Bucket', MaxResults=1)")
            self.cloud_control.list_resources(TypeName='AWS::S3::Bucket', MaxResults=1)
            logger.info(f"✅ AWS Cloud Control client initialized for region: {self.region}")
        except NoCredentialsError:
            logger.error("❌ AWS credentials not found. Configure AWS CLI or environment variables.")
            raise
        except Exception as e:
            logger.error(f"❌ Failed to initialize AWS client: {e}")
            raise
    
    def _setup_debug_logging(self):
        """Setup boto3 debug logging if current logger is at DEBUG level"""
        # Check both the module logger and root logger levels
        module_level = logger.getEffectiveLevel()
        root_level = logging.getLogger().getEffectiveLevel()
        
        # Enable boto3 debug logging if either is at DEBUG level
        if module_level == logging.DEBUG or root_level == logging.DEBUG:
            boto3.set_stream_logger('boto3', logging.DEBUG)
            boto3.set_stream_logger('botocore', logging.DEBUG)
            boto3.set_stream_logger('botocore.endpoint', logging.DEBUG)
            logger.debug("🔧 Enabled boto3 debug logging")
    
    async def create_resource(self, type_name: str, desired_state: Dict[str, Any], client_token: str = None) -> Dict[str, Any]:
        """Create an AWS resource using Cloud Control API"""
        try:
            params = {
                'TypeName': type_name,
                'DesiredState': json.dumps(desired_state)
            }
            if client_token:
                params['ClientToken'] = client_token
            
            # Debug logging for API call details
            api_endpoint = self.cloud_control._endpoint.host
            logger.debug(f"📡 POST {api_endpoint}/")
            logger.debug(f"   Action: CreateResource")
            logger.debug(f"   TypeName: {type_name}")
            logger.debug(f"   DesiredState: {json.dumps(desired_state, indent=2)}")
            
            response = self.cloud_control.create_resource(**params)
            logger.info(f"🚀 Started creation of {type_name}")
            return {
                'success': True,
                'operation_id': response['ProgressEvent']['RequestToken'],
                'status': response['ProgressEvent']['OperationStatus'],
                'type_name': type_name
            }
        except ClientError as e:
            logger.error(f"❌ Failed to create {type_name}: {e}")
            return {
                'success': False,
                'error': str(e),
                'error_code': e.response['Error']['Code']
            }
    
    async def get_resource(self, type_name: str, identifier: str) -> Dict[str, Any]:
        """Get an AWS resource using Cloud Control API"""
        try:
            # Debug logging for API call details
            api_endpoint = self.cloud_control._endpoint.host
            logger.debug(f"📡 POST {api_endpoint}/")
            logger.debug(f"   Action: GetResource")
            logger.debug(f"   TypeName: {type_name}")
            logger.debug(f"   Identifier: {identifier}")
            
            response = self.cloud_control.get_resource(
                TypeName=type_name,
                Identifier=identifier
            )
            
            resource_description = response['ResourceDescription']
            properties = json.loads(resource_description['Properties'])
            
            return {
                'success': True,
                'identifier': resource_description['Identifier'],
                'properties': properties,
                'type_name': type_name
            }
        except ClientError as e:
            logger.error(f"❌ Failed to get {type_name} {identifier}: {e}")
            return {
                'success': False,
                'error': str(e),
                'error_code': e.response['Error']['Code']
            }
    
    async def list_resources(self, type_name: str, max_results: int = 20, fetch_all: bool = False) -> Dict[str, Any]:
        """List AWS resources of a specific type"""
        try:
            resources = []
            next_token = None
            page_size = max_results if max_results and max_results > 0 else 50
            page_size = min(page_size, 50)

            while True:
                # Debug logging for API call details
                api_endpoint = self.cloud_control._endpoint.host
                logger.debug(f"📡 POST {api_endpoint}/")
                logger.debug(f"   Action: ListResources")
                logger.debug(f"   TypeName: {type_name}")
                logger.debug(f"   MaxResults: {page_size}")

                params = {
                    'TypeName': type_name,
                    'MaxResults': page_size
                }
                if next_token:
                    params['NextToken'] = next_token

                response = self.cloud_control.list_resources(**params)

                for resource in response.get('ResourceDescriptions', []):
                    properties = json.loads(resource['Properties'])
                    resources.append({
                        'identifier': resource['Identifier'],
                        'properties': properties
                    })

                next_token = response.get('NextToken')

                if not fetch_all or not next_token:
                    break

            return {
                'success': True,
                'resources': resources,
                'count': len(resources),
                'type_name': type_name,
                'next_token': next_token
            }
        except ClientError as e:
            logger.error(f"❌ Failed to list {type_name}: {e}")
            return {
                'success': False,
                'error': str(e),
                'error_code': e.response['Error']['Code']
            }
    
    async def update_resource(self, type_name: str, identifier: str, patch_document: Dict[str, Any]) -> Dict[str, Any]:
        """Update an AWS resource using Cloud Control API"""
        try:
            # Debug logging for API call details
            api_endpoint = self.cloud_control._endpoint.host
            logger.debug(f"📡 POST {api_endpoint}/")
            logger.debug(f"   Action: UpdateResource")
            logger.debug(f"   TypeName: {type_name}")
            logger.debug(f"   Identifier: {identifier}")
            logger.debug(f"   PatchDocument: {json.dumps(patch_document, indent=2)}")
            
            response = self.cloud_control.update_resource(
                TypeName=type_name,
                Identifier=identifier,
                PatchDocument=json.dumps(patch_document)
            )
            
            logger.info(f"📝 Started update of {type_name} {identifier}")
            return {
                'success': True,
                'operation_id': response['ProgressEvent']['RequestToken'],
                'status': response['ProgressEvent']['OperationStatus'],
                'type_name': type_name,
                'identifier': identifier
            }
        except ClientError as e:
            logger.error(f"❌ Failed to update {type_name} {identifier}: {e}")
            return {
                'success': False,
                'error': str(e),
                'error_code': e.response['Error']['Code']
            }
    
    async def delete_resource(self, type_name: str, identifier: str) -> Dict[str, Any]:
        """Delete an AWS resource using Cloud Control API"""
        try:
            # Debug logging for API call details
            api_endpoint = self.cloud_control._endpoint.host
            logger.debug(f"📡 POST {api_endpoint}/")
            logger.debug(f"   Action: DeleteResource")
            logger.debug(f"   TypeName: {type_name}")
            logger.debug(f"   Identifier: {identifier}")
            
            response = self.cloud_control.delete_resource(
                TypeName=type_name,
                Identifier=identifier
            )
            
            logger.info(f"🗑️ Started deletion of {type_name} {identifier}")
            return {
                'success': True,
                'operation_id': response['ProgressEvent']['RequestToken'],
                'status': response['ProgressEvent']['OperationStatus'],
                'type_name': type_name,
                'identifier': identifier
            }
        except ClientError as e:
            logger.error(f"❌ Failed to delete {type_name} {identifier}: {e}")
            return {
                'success': False,
                'error': str(e),
                'error_code': e.response['Error']['Code']
            }
    
    async def get_operation_status(self, request_token: str) -> Dict[str, Any]:
        """Get the status of a Cloud Control API operation"""
        try:
            # Debug logging for API call details
            api_endpoint = self.cloud_control._endpoint.host
            logger.debug(f"📡 POST {api_endpoint}/")
            logger.debug(f"   Action: GetResourceRequestStatus")
            logger.debug(f"   RequestToken: {request_token}")
            
            response = self.cloud_control.get_resource_request_status(
                RequestToken=request_token
            )
            
            progress_event = response['ProgressEvent']
            return {
                'success': True,
                'status': progress_event['OperationStatus'],
                'status_reason': progress_event.get('StatusReason', ''),
                'type_name': progress_event.get('TypeName', ''),
                'identifier': progress_event.get('Identifier', ''),
                'request_token': request_token
            }
        except ClientError as e:
            logger.error(f"❌ Failed to get operation status {request_token}: {e}")
            return {
                'success': False,
                'error': str(e),
                'error_code': e.response['Error']['Code']
            }

# Initialize the MCP server
server = Server("aws-cloud-control")

# AWS client will be initialized lazily when needed
aws_client = None

def get_aws_client():
    """Get or initialize the AWS client"""
    global aws_client
    if aws_client is None:
        try:
            aws_client = AWSCloudControlClient()
        except Exception as e:
            logger.error(f"Failed to initialize AWS client: {e}")
            aws_client = None
    return aws_client

@server.list_tools()
async def handle_list_tools() -> List[Tool]:
    """List available AWS tools"""
    logger.debug("🔧 MCP: handle_list_tools called")
    return [
        Tool(
            name="aws_create_resource",
            description="Create an AWS resource using Cloud Control API",
            inputSchema={
                "type": "object",
                "properties": {
                    "type_name": {
                        "type": "string",
                        "description": "AWS resource type (e.g., AWS::S3::Bucket, AWS::EC2::Instance)"
                    },
                    "desired_state": {
                        "type": "object",
                        "description": "Resource properties as JSON object"
                    },
                    "client_token": {
                        "type": "string",
                        "description": "Optional client token for idempotency"
                    }
                },
                "required": ["type_name", "desired_state"]
            }
        ),
        Tool(
            name="aws_get_resource",
            description="Get an AWS resource by type and identifier",
            inputSchema={
                "type": "object",
                "properties": {
                    "type_name": {
                        "type": "string",
                        "description": "AWS resource type"
                    },
                    "identifier": {
                        "type": "string",
                        "description": "Resource identifier"
                    }
                },
                "required": ["type_name", "identifier"]
            }
        ),
        Tool(
            name="aws_list_resources",
            description="List AWS resources of a specific type",
            inputSchema={
                "type": "object",
                "properties": {
                    "type_name": {
                        "type": "string",
                        "description": "AWS resource type"
                    },
                    "max_results": {
                        "type": "integer",
                        "description": "Maximum number of results (default: 20)",
                        "default": 20
                    },
                    "fetch_all": {
                        "type": "boolean",
                        "description": "Set to true to automatically paginate through all results",
                        "default": False
                    }
                },
                "required": ["type_name"]
            }
        ),
        Tool(
            name="aws_update_resource",
            description="Update an AWS resource using Cloud Control API",
            inputSchema={
                "type": "object",
                "properties": {
                    "type_name": {
                        "type": "string",
                        "description": "AWS resource type"
                    },
                    "identifier": {
                        "type": "string",
                        "description": "Resource identifier"
                    },
                    "patch_document": {
                        "type": "object",
                        "description": "JSON patch document for updates"
                    }
                },
                "required": ["type_name", "identifier", "patch_document"]
            }
        ),
        Tool(
            name="aws_delete_resource",
            description="Delete an AWS resource using Cloud Control API",
            inputSchema={
                "type": "object",
                "properties": {
                    "type_name": {
                        "type": "string",
                        "description": "AWS resource type"
                    },
                    "identifier": {
                        "type": "string",
                        "description": "Resource identifier"
                    }
                },
                "required": ["type_name", "identifier"]
            }
        ),
        Tool(
            name="aws_get_operation_status",
            description="Get the status of a Cloud Control API operation",
            inputSchema={
                "type": "object",
                "properties": {
                    "request_token": {
                        "type": "string",
                        "description": "Operation request token"
                    }
                },
                "required": ["request_token"]
            }
        )
    ]

@server.call_tool()
async def handle_call_tool(name: str, arguments: Dict[str, Any]) -> Sequence[types.TextContent | types.ImageContent | types.EmbeddedResource]:
    """Handle tool calls"""
    
    logger.debug(f"🛠️ MCP: handle_call_tool called with name='{name}', arguments={arguments}")
    
    client = get_aws_client()
    if not client:
        logger.debug("❌ MCP: AWS client not initialized")
        return [types.TextContent(
            type="text",
            text="❌ AWS client not initialized. Check AWS credentials."
        )]
    
    try:
        if name == "aws_create_resource":
            result = await client.create_resource(
                type_name=arguments["type_name"],
                desired_state=arguments["desired_state"],
                client_token=arguments.get("client_token")
            )
        elif name == "aws_get_resource":
            result = await client.get_resource(
                type_name=arguments["type_name"],
                identifier=arguments["identifier"]
            )
        elif name == "aws_list_resources":
            # Use region-specific client if region is provided
            region = arguments.get("region")
            fetch_all = arguments.get("fetch_all", False)
            if region and region != client.region:
                region_client = AWSCloudControlClient(region=region)
                result = await region_client.list_resources(
                    type_name=arguments["type_name"],
                    max_results=arguments.get("max_results", 20),
                    fetch_all=fetch_all
                )
            else:
                result = await client.list_resources(
                    type_name=arguments["type_name"],
                    max_results=arguments.get("max_results", 20),
                    fetch_all=fetch_all
                )
        elif name == "aws_update_resource":
            result = await client.update_resource(
                type_name=arguments["type_name"],
                identifier=arguments["identifier"],
                patch_document=arguments["patch_document"]
            )
        elif name == "aws_delete_resource":
            result = await client.delete_resource(
                type_name=arguments["type_name"],
                identifier=arguments["identifier"]
            )
        elif name == "aws_get_operation_status":
            result = await client.get_operation_status(
                request_token=arguments["request_token"]
            )
        else:
            result = {"success": False, "error": f"Unknown tool: {name}"}
        
        return [types.TextContent(
            type="text",
            text=json.dumps(result, indent=2)
        )]
        
    except Exception as e:
        logger.error(f"Error executing {name}: {e}")
        return [types.TextContent(
            type="text",
            text=f"❌ Error: {str(e)}"
        )]

async def main():
    """Run the MCP server"""
    logger.debug("🚀 MCP: Starting AWS MCP server")
    
    # Run the server using stdin/stdout streams  
    async with mcp.server.stdio.stdio_server() as (read_stream, write_stream):
        logger.debug("📡 MCP: stdio_server started, waiting for connections")
        logger.debug("📍 MCP: About to call server.run()")
        
        try:
            logger.debug("🔧 MCP: Starting server.run() with minimal options...")
            # Try without any custom initialization options first
            await server.run(
                read_stream,
                write_stream,
                server.create_initialization_options()
            )
        except Exception as e:
            logger.error(f"💥 MCP: Server.run() failed: {e}")
            import traceback
            logger.error(f"💥 MCP: Full traceback: {traceback.format_exc()}")
            raise

if __name__ == "__main__":
    asyncio.run(main())
