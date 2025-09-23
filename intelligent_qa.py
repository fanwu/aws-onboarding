# intelligent_qa.py
import os
from anthropic import Anthropic
from typing import List, Dict, Any

class IntelligentQAAgent:
    def __init__(self):
        self.anthropic_client = Anthropic(api_key=os.getenv('ANTHROPIC_API_KEY'))
    
    async def answer_question(self, user_question: str, retrieved_docs: List[Dict], aws_context: str = "") -> str:
        """Generate intelligent response using Claude with retrieved context"""
        
        # Prepare context from retrieved documents
        context_docs = []
        for doc in retrieved_docs[:5]:  # Use top 5 most relevant documents
            source = doc.get('source', 'Unknown source')
            content = doc.get('content', '')
            context_docs.append(f"Source: {source}\nContent: {content}")
        
        # Create context string
        context = "\n\n---\n\n".join(context_docs)
        
        # Build the prompt for Claude
        prompt = self._build_prompt(user_question, context, aws_context)
        
        try:
            response = self.anthropic_client.messages.create(
                model="claude-3-haiku-20240307",
                max_tokens=1000,
                messages=[{"role": "user", "content": prompt}]
            )
            return response.content[0].text
        except Exception as e:
            return self._fallback_response(retrieved_docs, str(e))
    
    def _build_prompt(self, user_question: str, context: str, aws_context: str) -> str:
        """Build the prompt for Claude"""
        
        if aws_context.startswith("LIVE AWS DATA:"):
            # When we have live AWS data, prioritize it over documentation
            return f"""You are an AWS deployment assistant. The user asked about their AWS resources, and I have LIVE DATA from their actual AWS account.

User Question: {user_question}

{aws_context}

Instructions:
- ALWAYS prioritize and lead with the live AWS data shown above
- If the AWS data shows 0 resources, clearly state that their AWS account currently has 0 of those resources
- Do not refer to documentation or general AWS guidance when live data is available
- Be direct and factual about what exists in their account
- Use a conversational, helpful tone

Answer:"""
        else:
            # Standard documentation-based response
            return f"""You are an AWS deployment assistant with access to company documentation including Column6/Siprocal platform design documents. Answer the user's question based on the provided context.

User Question: {user_question}

Relevant Documentation:
{context}

{aws_context}

Instructions:
- Answer the question directly and helpfully
- Reference specific documents/sources when relevant
- If the context doesn't contain enough information, say so clearly
- For Column6/Siprocal questions, focus on platform architecture and design
- For AWS questions, provide practical deployment guidance
- Use a conversational, helpful tone
- Be specific and actionable

Answer:"""
    
    def _fallback_response(self, retrieved_docs: List[Dict], error: str) -> str:
        """Fallback response if Claude API fails"""
        
        if not retrieved_docs:
            return "I couldn't find relevant information in the documentation. Could you rephrase your question or be more specific?"
        
        # Simple fallback: return excerpts from top documents
        response_parts = ["Based on the documentation, here are the most relevant details:"]
        
        for i, doc in enumerate(retrieved_docs[:2]):
            content = doc.get('content', '')[:300]
            source = doc.get('source', 'Unknown')
            response_parts.append(f"\n{i+1}. From {source}:\n{content}...")
        
        response_parts.append(f"\n(Note: AI processing temporarily unavailable: {error})")
        
        return "\n".join(response_parts)
    
    async def summarize_documents(self, documents: List[Dict], topic: str = "") -> str:
        """Summarize multiple documents for a specific topic"""
        
        content_parts = []
        for doc in documents[:3]:  # Limit to top 3 docs
            content_parts.append(doc.get('content', ''))
        
        combined_content = "\n\n".join(content_parts)
        
        prompt = f"""Summarize the following documentation for the topic: {topic}

Documentation:
{combined_content}

Provide a concise summary highlighting:
- Key points and recommendations
- Important architectural decisions
- Any specific implementation details
- Actionable insights

Summary:"""
        
        try:
            response = self.anthropic_client.messages.create(
                model="claude-3-haiku-20240307",
                max_tokens=800,
                messages=[{"role": "user", "content": prompt}]
            )
            return response.content[0].text
        except Exception as e:
            return f"Summary unavailable (Error: {e}). Please review the documents directly."