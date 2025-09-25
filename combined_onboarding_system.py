# combined_onboarding_system.py
import asyncio
import json
import logging
import uuid
from rag_docs_agent import DocumentationRAGAgent
from intelligent_qa import IntelligentQAAgent
from aws_mcp_client import get_mcp_client, cleanup_mcp_client

logger = logging.getLogger(__name__)

class OnboardingOrchestrator:
    def __init__(self):
        self.docs_agent = DocumentationRAGAgent("./docs")
        self.qa_agent = IntelligentQAAgent()
        self.conversation_context = {}
        self._setup_complete = False
        self._mcp_client = None
        # State management for safe deletion workflow
        self.pending_deletions = {}  # user_id -> deletion_state
    
    async def ensure_setup(self):
        """Ensure the system is properly set up"""
        if not self._setup_complete:
            await self.docs_agent.setup_vectorstore()
            try:
                self._mcp_client = await get_mcp_client()
                logger.info("AWS MCP client initialized successfully")
            except Exception as e:
                logger.warning(f"AWS MCP client initialization failed: {e}")
                self._mcp_client = None
            self._setup_complete = True
    
    async def process_user_request(self, user_input: str, user_id: str):
        """Main entry point - uses LLM to intelligently analyze user intent"""
        
        # Ensure system is set up
        await self.ensure_setup()
        
        # Use LLM to analyze user intent
        intent_analysis = await self.analyze_user_intent(user_input)
        
        results = {}
        
        # Get documentation context if needed
        if intent_analysis.get('needs_documentation'):
            doc_results = await self.get_relevant_docs(user_input)
            results['documentation'] = doc_results
        
        # Execute AWS operations if needed
        if intent_analysis.get('needs_aws_action') and self._mcp_client:
            aws_results = await self.handle_aws_operations(user_input, intent_analysis, user_id)
            results['aws_operations'] = aws_results
        elif intent_analysis.get('needs_aws_action') and not self._mcp_client:
            results['aws_operations'] = {
                "success": False, 
                "error": "AWS MCP client not available. Please check AWS credentials and configuration."
            }
        
        # Generate contextual response
        return await self.generate_response(results, user_input, intent_analysis)
    
    async def analyze_user_intent(self, user_input: str) -> dict:
        """Use LLM to analyze user intent and determine what actions are needed"""
        
        intent_prompt = f"""
Analyze the following user message and determine their intent. Respond with a JSON object containing (use double quotes for all keys/strings and ensure valid JSON):

1. needs_aws_action: (boolean) - Does the user want to perform AWS operations like listing, creating, updating, or deleting resources?
2. needs_documentation: (boolean) - Does the user want information about best practices, architecture patterns, or guidance?
3. aws_operation_type: (string) - If needs_aws_action is true, what type: "list", "create", "get", "update", "delete", or "unknown"
4. aws_resource_type: (string) - If needs_aws_action is true, what AWS resource type (e.g., "AWS::S3::Bucket", "AWS::EC2::Instance", etc.)
5. specific_identifier: (string or null) - If asking about a specific resource, what's the identifier?
6. aws_region: (string or null) - If a specific AWS region is mentioned, what region? (e.g., "us-east-1", "us-west-2", "eu-west-1", etc.)
7. intent_summary: (string) - Brief summary of what the user wants
8. resource_properties: (object) - For create/update requests, best-guess JSON object of Cloud Control API properties (use {{}} if details are unknown)
9. missing_required_properties: (array of strings) - Required properties you could not determine from the request
10. list_all_resources: (boolean) - If the user explicitly asks for "all" resources, return true so we fetch every page

Rules:
- When the user mentions a specific resource name, extract it and add the appropriate property (for example, for AWS::S3::Bucket set {{"BucketName": "the-name"}}).
- Do not invent values; leave properties empty only when the user provided no clues.

User message: "{user_input}"

Examples:
- "Show me my S3 buckets" → {{"needs_aws_action": true, "needs_documentation": false, "aws_operation_type": "list", "aws_resource_type": "AWS::S3::Bucket", "specific_identifier": null, "aws_region": null, "intent_summary": "List S3 buckets", "resource_properties": {{}}, "missing_required_properties": []}}
- "List EC2 instances in us-west-2" → {{"needs_aws_action": true, "needs_documentation": false, "aws_operation_type": "list", "aws_resource_type": "AWS::EC2::Instance", "specific_identifier": null, "aws_region": "us-west-2", "intent_summary": "List EC2 instances in us-west-2", "resource_properties": {{}}, "missing_required_properties": []}}
- "What are my S3 buckets in Oregon?" → {{"needs_aws_action": true, "needs_documentation": false, "aws_operation_type": "list", "aws_resource_type": "AWS::S3::Bucket", "specific_identifier": null, "aws_region": "us-west-2", "intent_summary": "List S3 buckets in Oregon (us-west-2)", "resource_properties": {{}}, "missing_required_properties": []}}
- "Create an S3 bucket called logs-prod" → {{"needs_aws_action": true, "needs_documentation": false, "aws_operation_type": "create", "aws_resource_type": "AWS::S3::Bucket", "specific_identifier": null, "aws_region": null, "intent_summary": "Create S3 bucket logs-prod", "resource_properties": {{"BucketName": "logs-prod"}}, "missing_required_properties": [], "list_all_resources": false}}
- "List all of my S3 buckets" → {{"needs_aws_action": true, "needs_documentation": false, "aws_operation_type": "list", "aws_resource_type": "AWS::S3::Bucket", "specific_identifier": null, "aws_region": null, "intent_summary": "List every S3 bucket", "resource_properties": {{}}, "missing_required_properties": [], "list_all_resources": true}}
- "What are the best practices for database architecture?" → {{"needs_aws_action": false, "needs_documentation": true, "aws_operation_type": "unknown", "aws_resource_type": null, "specific_identifier": null, "aws_region": null, "intent_summary": "Database architecture best practices", "resource_properties": {{}}, "missing_required_properties": []}}

Common region mappings:
- Oregon = us-west-2
- Virginia = us-east-1
- California = us-west-1
- Ireland = eu-west-1
- London = eu-west-2
- Frankfurt = eu-central-1
- Tokyo = ap-northeast-1
- Sydney = ap-southeast-2

Respond only with the JSON object:
"""
        
        try:
            # Use the QA agent's underlying LLM to analyze intent
            response = self.qa_agent.anthropic_client.messages.create(
                model="claude-3-haiku-20240307",
                max_tokens=300,
                messages=[{"role": "user", "content": intent_prompt}]
            )
            
            # Parse the JSON response
            intent_text = response.content[0].text.strip()
            
            # Clean up the response (remove any markdown formatting)
            if intent_text.startswith("```json"):
                intent_text = intent_text.replace("```json", "").replace("```", "").strip()
            elif intent_text.startswith("```"):
                intent_text = intent_text.replace("```", "").strip()
            
            intent_analysis = json.loads(intent_text)

            resource_properties = intent_analysis.get('resource_properties', {})
            if isinstance(resource_properties, str):
                try:
                    resource_properties = json.loads(resource_properties)
                except json.JSONDecodeError:
                    resource_properties = {}
            intent_analysis['resource_properties'] = resource_properties if isinstance(resource_properties, dict) else {}

            missing_properties = intent_analysis.get('missing_required_properties', [])
            if isinstance(missing_properties, str):
                missing_properties = [missing_properties]
            intent_analysis['missing_required_properties'] = missing_properties if isinstance(missing_properties, list) else []

            list_all = intent_analysis.get('list_all_resources', False)
            if isinstance(list_all, str):
                list_all = list_all.lower() in ('true', 'yes', '1')
            intent_analysis['list_all_resources'] = bool(list_all)
            
            logger.debug(f"Intent analysis for '{user_input}': {intent_analysis}")
            return intent_analysis
            
        except Exception as e:
            logger.error(f"Error analyzing user intent: {e}")
            # Fallback to simple keyword analysis
            return {
                "needs_aws_action": self.needs_aws_operation(user_input),
                "needs_documentation": self.needs_documentation_lookup(user_input),
                "aws_operation_type": self.analyze_aws_operation_type(user_input),
                "aws_resource_type": self.extract_resource_type(user_input),
                "specific_identifier": None,
                "aws_region": None,
                "intent_summary": "Fallback analysis due to LLM error",
                "resource_properties": {},
                "missing_required_properties": [],
                "list_all_resources": 'all' in user_input.lower()
            }
    
    def needs_documentation_lookup(self, user_input: str) -> bool:
        """Check if user is asking about best practices, patterns, or guidance"""
        doc_keywords = [
            'best practice', 'architecture', 'pattern', 'recommendation', 
            'guide', 'how should', 'what is the recommended', 'design',
            'security best', 'performance', 'scalability', 'guidelines',
            'column6', 'ctv', 'platform', 'specification', 'requirements',
            'siprocal'
        ]
        
        return any(keyword in user_input.lower() for keyword in doc_keywords)
    
    def needs_aws_operation(self, user_input: str) -> bool:
        """Check if user wants to actually deploy/create something"""
        action_keywords = [
            'deploy', 'create', 'setup', 'launch', 'build', 'configure',
            'provision', 'start deployment', 'make it live', 'show me my',
            'list my', 'what aws', 'check my aws', 'delete', 'remove',
            'update', 'modify', 'change my aws', 'get details of'
        ]
        
        return any(keyword in user_input.lower() for keyword in action_keywords)
    
    def analyze_aws_operation_type(self, user_input: str) -> str:
        """Analyze what type of AWS operation the user wants"""
        user_lower = user_input.lower()
        
        # Check for listing operations
        if any(keyword in user_lower for keyword in ['list', 'show me', 'what aws', 'check my aws']):
            return 'list'
        
        # Check for creation operations
        if any(keyword in user_lower for keyword in ['create', 'deploy', 'launch', 'setup', 'provision']):
            return 'create'
        
        # Check for deletion operations
        if any(keyword in user_lower for keyword in ['delete', 'remove', 'destroy']):
            return 'delete'
        
        # Check for update operations
        if any(keyword in user_lower for keyword in ['update', 'modify', 'change']):
            return 'update'
        
        # Check for get details operations
        if any(keyword in user_lower for keyword in ['details', 'info', 'describe', 'get']):
            return 'get'
        
        return 'unknown'
    
    def extract_resource_type(self, user_input: str) -> str:
        """Extract AWS resource type from user input"""
        user_lower = user_input.lower()
        
        # Common AWS resource patterns
        if any(keyword in user_lower for keyword in ['bucket', 's3']):
            return 'AWS::S3::Bucket'
        elif any(keyword in user_lower for keyword in ['instance', 'ec2', 'server']):
            return 'AWS::EC2::Instance'
        elif any(keyword in user_lower for keyword in ['lambda', 'function']):
            return 'AWS::Lambda::Function'
        elif any(keyword in user_lower for keyword in ['rds', 'database']):
            return 'AWS::RDS::DBInstance'
        elif any(keyword in user_lower for keyword in ['vpc', 'network']):
            return 'AWS::EC2::VPC'
        elif any(keyword in user_lower for keyword in ['security group', 'firewall']):
            return 'AWS::EC2::SecurityGroup'
        
        # Default to S3 buckets for general listing
        return 'AWS::S3::Bucket'

    async def _infer_bucket_name(self, user_input: str) -> str | None:
        """Ask the LLM to extract an S3 bucket name from the user's request"""
        prompt = f"""
Extract the S3 bucket name the user wants to create. Respond with valid JSON using this schema:
{{
  "BucketName": "name-or-null",
  "confidence": 0.0-1.0
}}

Rules:
- If the user clearly specifies a bucket name, return it exactly as written (lowercase if they provided it that way).
- If no bucket name is provided, return null for BucketName.
- Do not invent a name.

User message: "{user_input}"
"""

        try:
            response = self.qa_agent.anthropic_client.messages.create(
                model="claude-3-haiku-20240307",
                max_tokens=200,
                messages=[{"role": "user", "content": prompt}]
            )

            text = response.content[0].text.strip()
            if text.startswith("```json"):
                text = text.replace("```json", "").replace("```", "").strip()
            elif text.startswith("```"):
                text = text.replace("```", "").strip()

            data = json.loads(text)
            bucket_name = data.get("BucketName")
            if isinstance(bucket_name, str) and bucket_name:
                return bucket_name.strip()
        except Exception as exc:
            logger.debug(f"Bucket name inference failed: {exc}")

        return None

    async def handle_aws_operations(self, user_input: str, intent_analysis: dict, user_id: str = "default") -> dict:
        """Handle AWS operations through MCP client using LLM intent analysis"""
        try:
            operation_type = intent_analysis.get('aws_operation_type', 'unknown')
            
            if operation_type == 'list':
                return await self.handle_list_operation(user_input, intent_analysis)
            elif operation_type == 'create':
                return await self.handle_create_operation(user_input, intent_analysis)
            elif operation_type == 'get':
                return await self.handle_get_operation(user_input, intent_analysis)
            elif operation_type == 'update':
                return await self.handle_update_operation(user_input, intent_analysis)
            elif operation_type == 'delete':
                return await self.handle_delete_operation(user_input, intent_analysis, user_id)
            else:
                return {
                    "success": False,
                    "error": f"Unknown AWS operation type: {operation_type}",
                    "intent_summary": intent_analysis.get('intent_summary', 'Unknown intent')
                }
        except Exception as e:
            logger.error(f"Error handling AWS operation: {e}")
            return {
                "success": False,
                "error": f"Failed to execute AWS operation: {str(e)}"
            }
    
    async def handle_list_operation(self, user_input: str, intent_analysis: dict) -> dict:
        """Handle AWS resource listing operations"""
        resource_type = intent_analysis.get('aws_resource_type', 'AWS::S3::Bucket')
        region = intent_analysis.get('aws_region')
        list_all = intent_analysis.get('list_all_resources', False)

        # Use region if specified, otherwise use default
        page_size = 50 if list_all else 10

        if region:
            result = await self._mcp_client.list_aws_resources(
                resource_type,
                max_results=page_size,
                region=region,
                fetch_all=list_all
            )
            region_msg = f" in {region}"
        else:
            result = await self._mcp_client.list_aws_resources(
                resource_type,
                max_results=page_size,
                fetch_all=list_all
            )
            region_msg = ""

        if result.get('success'):
            resources = result.get('resources', [])
            return {
                "success": True,
                "operation": "list",
                "resource_type": resource_type,
                "region": region,
                "count": len(resources),
                "resources": resources,
                "list_all": list_all,
                "more_results_available": result.get('next_token') is not None,
                "message": f"Found {len(resources)} {resource_type} resources{region_msg}",
                "intent_summary": intent_analysis.get('intent_summary', 'List resources')
            }
        else:
            return {
                "success": False,
                "operation": "list",
                "error": result.get('error', 'Unknown error'),
                "resource_type": resource_type,
                "region": region,
                "list_all": list_all,
                "intent_summary": intent_analysis.get('intent_summary', 'List resources')
            }
    
    async def handle_create_operation(self, user_input: str, intent_analysis: dict) -> dict:
        """Handle AWS resource creation operations"""
        resource_type = intent_analysis.get('aws_resource_type', 'Unknown')
        desired_state = intent_analysis.get('resource_properties') or {}
        missing_props = intent_analysis.get('missing_required_properties') or []

        if resource_type == 'AWS::S3::Bucket' and 'BucketName' not in desired_state:
            if 'BucketName' not in missing_props:
                missing_props.append('BucketName')

        if not resource_type or resource_type == 'Unknown':
            return {
                "success": False,
                "operation": "create",
                "resource_type": resource_type,
                "needs_additional_input": True,
                "error": "I could not determine which AWS resource you want to create.",
                "intent_summary": intent_analysis.get('intent_summary', 'Create resource')
            }

        if resource_type == 'AWS::S3::Bucket' and ('BucketName' in missing_props or 'BucketName' not in desired_state):
            inferred = await self._infer_bucket_name(user_input)
            if inferred:
                desired_state['BucketName'] = inferred
                missing_props = [prop for prop in missing_props if prop != 'BucketName']

        if missing_props or not desired_state:
            return {
                "success": False,
                "operation": "create",
                "resource_type": resource_type,
                "needs_additional_input": True,
                "missing_properties": missing_props,
                "error": "Missing required details to create the resource.",
                "intent_summary": intent_analysis.get('intent_summary', 'Create resource')
            }

        client_token = str(uuid.uuid4())
        result = await self._mcp_client.create_aws_resource(
            resource_type,
            desired_state,
            client_token=client_token
        )

        if not result.get('success'):
            return {
                "success": False,
                "operation": "create",
                "resource_type": resource_type,
                "error": result.get('error', 'Failed to create resource'),
                "intent_summary": intent_analysis.get('intent_summary', 'Create resource')
            }

        operation_id = result.get('operation_id')
        operation_status = (result.get('status') or result.get('operation_status') or '').upper()
        status_reason = result.get('status_reason', '')
        final_status = None
        operation_confirmed = operation_status == 'SUCCESS'

        if operation_id and operation_status in {"", "IN_PROGRESS", "PENDING", "PENDING_REPLACEMENT"}:
            final_status = await self._wait_for_operation_completion(operation_id)
            if final_status:
                final_status_status = (final_status.get('status') or '').upper()
                final_status_success = final_status.get('success', True) and final_status_status == 'SUCCESS'
                if final_status_status:
                    operation_status = final_status_status
                if final_status.get('status_reason'):
                    status_reason = final_status['status_reason']
                if final_status.get('error') and not status_reason:
                    status_reason = final_status['error']
                if final_status_success:
                    operation_confirmed = True
                    result_identifier = final_status.get('identifier')
                    if result_identifier:
                        desired_state.setdefault('BucketName', result_identifier)
                else:
                    operation_confirmed = False
                    if not status_reason:
                        status_reason = 'Operation did not reach SUCCESS state'

        return {
            "success": True,
            "operation": "create",
            "resource_type": resource_type,
            "desired_state": desired_state,
            "operation_status": operation_status or 'UNKNOWN',
            "operation_status_reason": status_reason,
            "operation_id": operation_id,
            "operation_confirmed": operation_confirmed,
            "intent_summary": intent_analysis.get('intent_summary', 'Create resource'),
            "final_status": final_status
        }
    
    async def handle_get_operation(self, user_input: str, intent_analysis: dict) -> dict:
        """Handle getting details of specific AWS resources"""
        resource_type = intent_analysis.get('aws_resource_type', 'Unknown')
        identifier = intent_analysis.get('specific_identifier')
        
        if identifier:
            # Try to get the specific resource
            result = await self._mcp_client.get_aws_resource(resource_type, identifier)
            return {
                "success": result.get('success', False),
                "operation": "get",
                "resource_type": resource_type,
                "identifier": identifier,
                "data": result,
                "intent_summary": intent_analysis.get('intent_summary', 'Get resource details')
            }
        else:
            return {
                "success": True,
                "operation": "get",
                "resource_type": resource_type,
                "message": f"I can help you get details of specific {resource_type} resources! Please specify which resource you'd like to examine.",
                "note": "For example: 'Get details of S3 bucket my-bucket-name'",
                "intent_summary": intent_analysis.get('intent_summary', 'Get resource details')
            }
    
    async def handle_update_operation(self, user_input: str, intent_analysis: dict) -> dict:
        """Handle AWS resource update operations"""
        resource_type = intent_analysis.get('aws_resource_type', 'Unknown')
        
        return {
            "success": True,
            "operation": "update",
            "resource_type": resource_type,
            "message": f"I can help you update {resource_type} resources! Please specify what changes you'd like to make.",
            "note": "Updates require specific resource identifiers and modification details.",
            "intent_summary": intent_analysis.get('intent_summary', 'Update resource')
        }
    
    async def handle_delete_operation(self, user_input: str, intent_analysis: dict, user_id: str = "default") -> dict:
        """Handle AWS resource deletion operations with safe multi-step confirmation"""
        resource_type = intent_analysis.get('aws_resource_type', 'Unknown')
        resource_properties = intent_analysis.get('resource_properties', {})
        
        # Extract resource identifier from properties or intent
        resource_identifier = None
        if resource_type == "AWS::S3::Bucket":
            resource_identifier = resource_properties.get('BucketName') or intent_analysis.get('specific_identifier')
        else:
            resource_identifier = intent_analysis.get('specific_identifier')
        
        # Check if user is confirming a pending deletion
        confirmation_keywords = [
            "confirm delete", "yes delete", "proceed with deletion", "delete it permanently", 
            "yes, delete", "confirm", "proceed", "continue", "yes"
        ]
        
        user_input_lower = user_input.lower()
        is_confirmation = any(keyword in user_input_lower for keyword in confirmation_keywords)
        
        # Check if user is cancelling
        cancellation_keywords = ["cancel", "abort", "stop", "no", "don't delete", "nevermind"]
        is_cancellation = any(keyword in user_input_lower for keyword in cancellation_keywords)
        
        # Handle cancellation
        if is_cancellation and user_id in self.pending_deletions:
            del self.pending_deletions[user_id]
            return {
                "success": True,
                "operation": "delete_cancelled",
                "resource_type": resource_type,
                "message": "🚫 **Deletion cancelled** - No resources were deleted. Your data is safe.",
                "intent_summary": "Deletion cancelled by user"
            }
        
        # Handle confirmation flow
        if is_confirmation and user_id in self.pending_deletions:
            return await self._handle_deletion_confirmation(user_input, user_id)
        
        # Initial deletion request - start the confirmation process
        if not resource_identifier:
            return {
                "success": True,
                "operation": "delete_info_needed",
                "resource_type": resource_type,
                "message": f"⚠️  **Deletion requires specific resource identification**\n\n"
                          f"To safely delete a {resource_type}, I need you to specify exactly which resource.\n\n"
                          f"For example:\n"
                          f"- 'Delete S3 bucket named my-bucket-name'\n"
                          f"- 'Delete EC2 instance i-1234567890abcdef0'\n\n"
                          f"This prevents accidental deletion of the wrong resource.",
                "intent_summary": intent_analysis.get('intent_summary', 'Delete resource - identifier needed')
            }
        
        # Start deletion confirmation process
        return await self._start_deletion_confirmation(resource_type, resource_identifier, intent_analysis, user_id)
    
    async def _start_deletion_confirmation(self, resource_type: str, resource_identifier: str, intent_analysis: dict, user_id: str) -> dict:
        """Start the deletion confirmation process by gathering resource information"""
        try:
            # Try to get resource details for informed decision
            resource_details = None
            if self._mcp_client:
                try:
                    result = await self._mcp_client.get_aws_resource(resource_type, resource_identifier)
                    if result.get('success'):
                        resource_details = result.get('properties', {})
                except Exception as e:
                    logger.warning(f"Failed to get resource details for {resource_identifier}: {e}")
            
            # Store deletion state
            self.pending_deletions[user_id] = {
                'resource_type': resource_type,
                'resource_identifier': resource_identifier,
                'resource_details': resource_details,
                'intent_analysis': intent_analysis,
                'confirmation_step': 'initial',
                'timestamp': asyncio.get_event_loop().time()
            }
            
            # Generate confirmation message with resource details
            message = f"🚨 **DELETION CONFIRMATION REQUIRED**\n\n"
            message += f"**Resource to delete:**\n"
            message += f"- Type: {resource_type}\n"
            message += f"- Identifier: `{resource_identifier}`\n\n"
            
            # Add resource details if available
            if resource_details:
                if resource_type == "AWS::S3::Bucket":
                    message += f"**Bucket Details:**\n"
                    bucket_name = resource_details.get('BucketName', resource_identifier)
                    message += f"- Name: `{bucket_name}`\n"
                    
                    # Try to get bucket size/contents info
                    if 'PublicReadEnabled' in resource_details:
                        message += f"- Public Read: {resource_details['PublicReadEnabled']}\n"
                    if 'PublicWriteEnabled' in resource_details:
                        message += f"- Public Write: {resource_details['PublicWriteEnabled']}\n"
                    if 'Region' in resource_details:
                        message += f"- Region: {resource_details['Region']}\n"
                    
                    # Warning about bucket contents
                    message += f"\n⚠️  **WARNING**: Deleting this bucket will:\n"
                    message += f"- Delete ALL objects and folders inside the bucket\n"
                    message += f"- Remove ALL versions and delete markers\n"
                    message += f"- Make the bucket name available for others to use\n"
                    message += f"- **This action CANNOT be undone**\n\n"
                    
                else:
                    message += f"**Resource Details:**\n"
                    for key, value in list(resource_details.items())[:5]:  # Show first 5 properties
                        message += f"- {key}: {value}\n"
                    if len(resource_details) > 5:
                        message += f"- ... and {len(resource_details) - 5} more properties\n"
            else:
                message += f"⚠️  Unable to retrieve resource details. The resource may not exist or may be in a different region.\n\n"
            
            message += f"**To proceed with deletion, please type:**\n"
            message += f"`CONFIRM DELETE`\n\n"
            message += f"**To cancel, type:**\n"
            message += f"`CANCEL`\n\n"
            message += f"🔒 This confirmation step protects you from accidental deletions."
            
            return {
                "success": True,
                "operation": "delete_confirmation_requested",
                "resource_type": resource_type,
                "resource_identifier": resource_identifier,
                "message": message,
                "intent_summary": f"Requesting confirmation to delete {resource_identifier}",
                "requires_confirmation": True
            }
            
        except Exception as e:
            logger.error(f"Error starting deletion confirmation: {e}")
            return {
                "success": False,
                "operation": "delete_error",
                "error": f"Failed to start deletion process: {str(e)}",
                "intent_summary": "Deletion process failed"
            }
    
    async def _handle_deletion_confirmation(self, user_input: str, user_id: str) -> dict:
        """Handle user confirmation for deletion"""
        deletion_state = self.pending_deletions.get(user_id)
        if not deletion_state:
            return {
                "success": False,
                "operation": "delete_error",
                "error": "No pending deletion found. Please start a new deletion request.",
                "intent_summary": "No pending deletion"
            }
        
        resource_type = deletion_state['resource_type']
        resource_identifier = deletion_state['resource_identifier']
        current_step = deletion_state['confirmation_step']
        
        user_input_lower = user_input.lower()
        
        # First confirmation step
        if current_step == 'initial':
            if "confirm delete" in user_input_lower:
                # Move to final confirmation
                deletion_state['confirmation_step'] = 'final_warning'
                
                message = f"🚨 **FINAL WARNING - LAST CHANCE TO CANCEL**\n\n"
                message += f"You are about to **PERMANENTLY DELETE**:\n"
                message += f"- {resource_type}\n"
                message += f"- Identifier: `{resource_identifier}`\n\n"
                
                if resource_type == "AWS::S3::Bucket":
                    message += f"🗑️  **This will irreversibly:**\n"
                    message += f"- Delete the entire bucket and all its contents\n"
                    message += f"- Remove all object versions and delete markers\n"
                    message += f"- Make the bucket name available to other AWS users\n"
                    message += f"- **All data will be PERMANENTLY LOST**\n\n"
                else:
                    message += f"⚠️  **This action is IRREVERSIBLE and will permanently delete the resource.**\n\n"
                
                message += f"**If you are absolutely sure, type:**\n"
                message += f"`YES, DELETE IT PERMANENTLY`\n\n"
                message += f"**To cancel and keep your resource safe:**\n"
                message += f"`CANCEL`\n\n"
                message += f"⏰ You have 5 minutes to respond before this request expires."
                
                return {
                    "success": True,
                    "operation": "delete_final_confirmation",
                    "resource_type": resource_type,
                    "resource_identifier": resource_identifier,
                    "message": message,
                    "intent_summary": f"Final confirmation for deleting {resource_identifier}",
                    "requires_final_confirmation": True
                }
            else:
                return {
                    "success": True,
                    "operation": "delete_confirmation_invalid",
                    "message": f"To proceed with deletion, please type exactly: `CONFIRM DELETE`\n\n"
                              f"To cancel: `CANCEL`",
                    "intent_summary": "Invalid confirmation response"
                }
        
        # Final confirmation step
        elif current_step == 'final_warning':
            if "yes, delete it permanently" in user_input_lower or "delete it permanently" in user_input_lower:
                # Execute the deletion
                return await self._execute_deletion(deletion_state, user_id)
            else:
                return {
                    "success": True,
                    "operation": "delete_final_confirmation_invalid",
                    "message": f"To proceed with permanent deletion, please type exactly:\n"
                              f"`YES, DELETE IT PERMANENTLY`\n\n"
                              f"To cancel: `CANCEL`",
                    "intent_summary": "Invalid final confirmation"
                }
        
        return {
            "success": False,
            "operation": "delete_error",
            "error": "Unknown confirmation step",
            "intent_summary": "Deletion confirmation error"
        }
    
    async def _execute_deletion(self, deletion_state: dict, user_id: str) -> dict:
        """Execute the actual deletion after all confirmations"""
        resource_type = deletion_state['resource_type']
        resource_identifier = deletion_state['resource_identifier']
        
        try:
            if not self._mcp_client:
                del self.pending_deletions[user_id]
                return {
                    "success": False,
                    "operation": "delete_error",
                    "error": "AWS MCP client not available. Cannot execute deletion.",
                    "intent_summary": "Deletion failed - no AWS client"
                }
            
            # Execute deletion through MCP client
            logger.info(f"Executing deletion of {resource_type}: {resource_identifier}")
            
            result = await self._mcp_client.delete_aws_resource(resource_type, resource_identifier)
            
            # Clean up pending deletion state
            del self.pending_deletions[user_id]
            
            if result.get('success'):
                operation_status = result.get('operation_status', 'UNKNOWN')
                operation_id = result.get('operation_id', 'N/A')
                
                message = f"🗑️  **DELETION IN PROGRESS** - LIVE AWS ACTION\n\n"
                message += f"**Resource:** {resource_type}\n"
                message += f"**Identifier:** `{resource_identifier}`\n"
                message += f"**Operation ID:** `{operation_id}`\n"
                message += f"**Status:** {operation_status}\n\n"
                
                if operation_status in ['IN_PROGRESS', 'PENDING']:
                    message += f"⏳ Deletion is in progress. This may take a few minutes.\n"
                    message += f"AWS is processing the deletion request.\n\n"
                    
                    if resource_type == "AWS::S3::Bucket":
                        message += f"🔄 For S3 buckets, this includes:\n"
                        message += f"- Deleting all objects and versions\n"
                        message += f"- Removing delete markers\n"
                        message += f"- Finally deleting the bucket itself\n\n"
                    
                elif operation_status == 'SUCCESS':
                    message += f"✅ **Deletion completed successfully!**\n"
                    message += f"The resource has been permanently deleted.\n\n"
                    
                elif operation_status in ['FAILED', 'CANCELLED']:
                    message += f"❌ Deletion failed or was cancelled.\n"
                    message += f"Your resource was not deleted.\n\n"
                
                message += f"📋 You can check the operation status later if needed using operation ID: `{operation_id}`"
                
                return {
                    "success": True,
                    "operation": "delete_executed",
                    "resource_type": resource_type,
                    "resource_identifier": resource_identifier,
                    "operation_status": operation_status,
                    "operation_id": operation_id,
                    "message": message,
                    "intent_summary": f"Deletion executed for {resource_identifier}"
                }
            else:
                error_msg = result.get('error', 'Unknown error')
                message = f"❌ **Deletion Failed**\n\n"
                message += f"**Resource:** {resource_type} `{resource_identifier}`\n"
                message += f"**Error:** {error_msg}\n\n"
                message += f"Your resource was not deleted and remains safe.\n"
                message += f"Please check the resource identifier and try again if needed."
                
                return {
                    "success": False,
                    "operation": "delete_failed",
                    "resource_type": resource_type,
                    "resource_identifier": resource_identifier,
                    "error": error_msg,
                    "message": message,
                    "intent_summary": f"Deletion failed for {resource_identifier}"
                }
                
        except Exception as e:
            # Clean up state on error
            if user_id in self.pending_deletions:
                del self.pending_deletions[user_id]
            
            logger.error(f"Error executing deletion: {e}")
            return {
                "success": False,
                "operation": "delete_error",
                "resource_type": resource_type,
                "resource_identifier": resource_identifier,
                "error": str(e),
                "message": f"❌ **Deletion Error**\n\n"
                          f"An error occurred while trying to delete {resource_identifier}:\n"
                          f"{str(e)}\n\n"
                          f"Your resource was not deleted and remains safe.",
                "intent_summary": f"Deletion error for {resource_identifier}"
            }
    
    async def get_relevant_docs(self, user_input: str):
        """Get documentation relevant to user's question"""
        
        # Different types of documentation searches
        if 'architecture' in user_input.lower():
            return await self.docs_agent.get_architectural_guidance(
                app_type=self.extract_app_type(user_input),
                requirements=self.extract_requirements(user_input)
            )
        else:
            return await self.docs_agent.search_documentation(user_input)
    
    def extract_app_type(self, user_input: str) -> str:
        """Extract application type from user input"""
        if 'web' in user_input.lower():
            return 'web'
        elif 'api' in user_input.lower():
            return 'api'
        return 'general'
    
    def extract_requirements(self, user_input: str) -> list:
        """Extract requirements from user input"""
        requirements = []
        if 'scalab' in user_input.lower():
            requirements.append('scalability')
        if 'secure' in user_input.lower():
            requirements.append('security')
        return requirements
    
    async def generate_response(self, results: dict, user_input: str, intent_analysis: dict = None) -> str:
        """Generate intelligent response using the QA agent"""
        
        # Prepare retrieved documents
        retrieved_docs = []
        if 'documentation' in results and results['documentation'].get('success'):
            # Debug: Log the actual keys in the documentation result
            doc_result = results['documentation']
            print(f"DEBUG: Documentation result keys: {list(doc_result.keys())}")
            
            # Try different possible keys for documents
            if 'documents' in doc_result:
                retrieved_docs = doc_result['documents']
            elif 'docs' in doc_result:
                retrieved_docs = doc_result['docs']
            elif 'results' in doc_result:
                retrieved_docs = doc_result['results']
            else:
                print(f"DEBUG: Full documentation result: {doc_result}")
                retrieved_docs = []
        
        # Prepare AWS context
        aws_context = ""
        if 'aws_operations' in results:
            aws_result = results['aws_operations']
            if aws_result.get('success'):
                # Format successful AWS operation results
                operation = aws_result.get('operation')
                if operation == 'list':
                    resources = aws_result.get('resources', [])
                    resource_type = aws_result.get('resource_type', 'resources')
                    
                    region_info = f" in region {aws_result.get('region')}" if aws_result.get('region') else ""
                    list_all_requested = aws_result.get('list_all', False)
                    more_results_available = aws_result.get('more_results_available', False)
                    
                    if len(resources) == 0:
                        # Special handling for empty results - prioritize AWS data over documentation
                        aws_context = f"LIVE AWS DATA: Successfully queried your AWS account{region_info}. Found 0 {resource_type} in your account."
                        # Clear documentation to prevent fallback to generic info
                        if 'documentation' in results:
                            results['documentation'] = {'success': False}
                    else:
                        display_resources = resources if list_all_requested else resources[:5]
                        aws_context = f"LIVE AWS DATA: Found {len(resources)} {resource_type}{region_info}:\n"
                        for i, resource in enumerate(display_resources, 1):
                            identifier = resource.get('identifier', 'Unknown')
                            aws_context += f"  {i}. {identifier}\n"
                        if not list_all_requested:
                            if len(resources) > len(display_resources):
                                aws_context += f"  ... and {len(resources) - len(display_resources)} more\n"
                            if more_results_available:
                                aws_context += "  (More results available. Ask to list all to see everything.)\n"
                        elif more_results_available:
                            aws_context += "  (Additional results available beyond the current account limits.)\n"
                elif operation == 'create':
                    resource_type = aws_result.get('resource_type', 'resource')
                    desired_state = aws_result.get('desired_state', {})
                    operation_status = (aws_result.get('operation_status') or 'IN_PROGRESS').upper()
                    operation_id = aws_result.get('operation_id')
                    status_reason = aws_result.get('operation_status_reason', '')
                    operation_confirmed = aws_result.get('operation_confirmed', False)
                    resource_identifier = desired_state.get('BucketName') or aws_result.get('identifier')
                    property_summary = ", ".join(f"{k}={v}" for k, v in desired_state.items()) if desired_state else "configuration provided"

                    if 'documentation' in results:
                        results['documentation'] = {'success': False}
                        retrieved_docs = []

                    if operation_confirmed and operation_status == 'SUCCESS':
                        resource_label = resource_type
                        if resource_identifier:
                            resource_label += f" '{resource_identifier}'"
                        aws_context = f"LIVE AWS ACTION: Successfully created {resource_label}."
                        if property_summary:
                            aws_context += f" Properties: {property_summary}."
                        if status_reason:
                            aws_context += f" Status detail: {status_reason}."
                    elif operation_status in {'FAILED', 'TIMED_OUT', 'CANCEL_COMPLETE', 'CANCELED', 'ROLLED_BACK', 'ROLLED_BACK_COMPLETE'}:
                        aws_context = (
                            f"AWS ACTION WARNING: Creation of {resource_type} is in status {operation_status}. "
                            "The create request was submitted, but please verify the bucket manually."
                        )
                        if status_reason:
                            aws_context += f" Details: {status_reason}."
                        if resource_identifier:
                            aws_context += f" Requested name: {resource_identifier}."
                    else:
                        aws_context = (
                            f"LIVE AWS ACTION: Creation of {resource_type} is still reporting status {operation_status or 'UNKNOWN'}. "
                            "I waited for the Cloud Control API but could not confirm completion yet."
                        )
                        if status_reason:
                            aws_context += f" Status detail: {status_reason}."
                        if resource_identifier:
                            aws_context += f" Requested name: {resource_identifier}."
                    if operation_id:
                        aws_context += f" Request token: {operation_id}."
                else:
                    aws_context = f"AWS {operation or 'operation'}: {aws_result.get('message', 'Completed')}"
            else:
                operation = aws_result.get('operation')
                if operation == 'list':
                    resource_type = aws_result.get('resource_type', 'resources')
                    error_msg = aws_result.get('error', 'Unknown error')
                    aws_context = (
                        f"AWS ACTION ERROR: Attempted to list {resource_type} but failed. "
                        f"Error: {error_msg}."
                    )
                elif operation == 'create':
                    resource_type = aws_result.get('resource_type', 'resource')
                    if aws_result.get('needs_additional_input'):
                        missing = aws_result.get('missing_properties', [])
                        missing_str = ', '.join(missing) if missing else 'additional configuration'
                        aws_context = (
                            f"AWS ACTION REQUIRES INPUT: I need more details to create {resource_type}. "
                            f"Missing: {missing_str}."
                        )
                    else:
                        error_msg = aws_result.get('error', 'Unknown error')
                        aws_context = (
                            f"AWS ACTION ERROR: Failed to create {resource_type}. Error: {error_msg}."
                        )
                    if 'documentation' in results:
                        results['documentation'] = {'success': False}
                        retrieved_docs = []
                else:
                    aws_context = f"AWS Operation Failed: {aws_result.get('error', 'Unknown error')}"
        
        # Prepare intent context
        intent_context = ""
        if intent_analysis:
            intent_context = f"User Intent: {intent_analysis.get('intent_summary', 'Unknown')}"
        
        # Enhanced context for QA agent
        full_context = f"{aws_context}\n{intent_context}".strip()
        
        # Use the intelligent QA agent to generate response
        return await self.qa_agent.answer_question(user_input, retrieved_docs, full_context)

    async def _wait_for_operation_completion(
        self,
        request_token: str,
        poll_interval: float = 2.0,
        max_attempts: int = 80
    ) -> dict | None:
        """Poll Cloud Control API until operation completes or we timeout"""

        if not self._mcp_client or not request_token:
            return None

        terminal_statuses = {
            "SUCCESS",
            "FAILED",
            "CANCEL_COMPLETE",
            "CANCELED",
            "ROLLED_BACK",
            "ROLLED_BACK_COMPLETE"
        }

        last_status = None

        for _ in range(max_attempts):
            status = await self._mcp_client.get_operation_status(request_token)
            last_status = status

            if not status.get('success', True):
                return status

            operation_status = (status.get('status') or '').upper()
            if operation_status in terminal_statuses:
                return status

            await asyncio.sleep(max(poll_interval, 0))

        if last_status is None:
            return {
                "success": False,
                "status": "TIMED_OUT",
                "error": "Operation status unavailable"
            }

        timeout_status = dict(last_status)
        timeout_status['success'] = False
        timeout_status['status'] = timeout_status.get('status', 'TIMED_OUT')
        timeout_status['error'] = timeout_status.get('error', 'Timed out waiting for AWS operation to complete')
        return timeout_status
