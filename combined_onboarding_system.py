# combined_onboarding_system.py
import asyncio
from rag_docs_agent import DocumentationRAGAgent

class OnboardingOrchestrator:
    def __init__(self):
        self.docs_agent = DocumentationRAGAgent("./docs")
        self.conversation_context = {}
    
    async def process_user_request(self, user_input: str, user_id: str):
        """Main entry point - decides whether to use AWS MCP or RAG docs"""
        
        # Analyze what the user needs
        needs_aws_action = self.needs_aws_operation(user_input)
        needs_documentation = self.needs_documentation_lookup(user_input)
        
        results = {}
        
        # Get documentation context if needed
        if needs_documentation:
            doc_results = await self.get_relevant_docs(user_input)
            results['documentation'] = doc_results
        
        # Execute AWS operations if needed (placeholder)
        if needs_aws_action:
            results['aws_operations'] = {"success": True, "message": "AWS deployment would happen here (placeholder)"}
        
        # Generate contextual response
        return await self.generate_response(results, user_input)
    
    def needs_documentation_lookup(self, user_input: str) -> bool:
        """Check if user is asking about best practices, patterns, or guidance"""
        doc_keywords = [
            'best practice', 'architecture', 'pattern', 'recommendation', 
            'guide', 'how should', 'what is the recommended', 'design',
            'security best', 'performance', 'scalability', 'guidelines'
        ]
        
        return any(keyword in user_input.lower() for keyword in doc_keywords)
    
    def needs_aws_operation(self, user_input: str) -> bool:
        """Check if user wants to actually deploy/create something"""
        action_keywords = [
            'deploy', 'create', 'setup', 'launch', 'build', 'configure',
            'provision', 'start deployment', 'make it live'
        ]
        
        return any(keyword in user_input.lower() for keyword in action_keywords)
    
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
    
    async def generate_response(self, results: dict, user_input: str) -> str:
        """Combine documentation and AWS results into conversational response"""
        
        response_parts = []
        
        # Add documentation guidance
        if 'documentation' in results:
            docs = results['documentation']
            if docs.get('success'):
                response_parts.append("📚 **Based on our documentation:**")
                
                if 'recommendations' in docs:
                    response_parts.append(docs['summary'])
                else:
                    # Summarize top documents
                    for doc in docs['documents'][:2]:
                        response_parts.append(f"• {doc['content'][:200]}...")
        
        # Add AWS operation results
        if 'aws_operations' in results:
            aws = results['aws_operations']
            if aws.get('success'):
                response_parts.append(f"\n🚀 **AWS Deployment:**")
                response_parts.append(aws['message'])
        
        # If no specific operations, provide guidance
        if not response_parts:
            response_parts.append("I can help you with AWS deployment or provide architectural guidance. What would you like to know?")
        
        return "\n".join(response_parts)