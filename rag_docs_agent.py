# rag_docs_agent.py
from langchain_chroma import Chroma
from langchain_openai import OpenAIEmbeddings
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.document_loaders import DirectoryLoader, TextLoader
from langchain_community.document_loaders import PyPDFLoader, UnstructuredWordDocumentLoader
from langchain_community.document_loaders import UnstructuredExcelLoader, UnstructuredImageLoader
from langchain_community.document_loaders import UnstructuredMarkdownLoader
import chromadb
import os
from pathlib import Path

class DocumentationRAGAgent:
    def __init__(self, docs_directory: str):
        self.docs_directory = docs_directory
        self.vectorstore = None
        self.setup_vectorstore()
    
    def setup_vectorstore(self):
        """Load and index all documentation"""
        
        # Load different document types
        loaders = []
        
        # Add loaders for each directory with multiple file formats
        doc_dirs = [
            "aws_best_practices",
            "architecture_patterns", 
            "column6_design_docs"
        ]
        
        for doc_dir in doc_dirs:
            dir_path = f"{self.docs_directory}/{doc_dir}"
            if os.path.exists(dir_path):
                # Markdown files
                loaders.append(DirectoryLoader(dir_path, glob="**/*.md", loader_cls=UnstructuredMarkdownLoader))
                # PDF files
                loaders.append(DirectoryLoader(dir_path, glob="**/*.pdf", loader_cls=PyPDFLoader))
                # Word documents
                loaders.append(DirectoryLoader(dir_path, glob="**/*.docx", loader_cls=UnstructuredWordDocumentLoader))
                loaders.append(DirectoryLoader(dir_path, glob="**/*.doc", loader_cls=UnstructuredWordDocumentLoader))
                # Excel files
                loaders.append(DirectoryLoader(dir_path, glob="**/*.xlsx", loader_cls=UnstructuredExcelLoader))
                loaders.append(DirectoryLoader(dir_path, glob="**/*.xls", loader_cls=UnstructuredExcelLoader))
                # Image files (temporarily disabled due to complex dependencies)
                # loaders.append(DirectoryLoader(dir_path, glob="**/*.jpg", loader_cls=UnstructuredImageLoader))
                # loaders.append(DirectoryLoader(dir_path, glob="**/*.jpeg", loader_cls=UnstructuredImageLoader))
                # loaders.append(DirectoryLoader(dir_path, glob="**/*.png", loader_cls=UnstructuredImageLoader))
                # Text files
                loaders.append(DirectoryLoader(dir_path, glob="**/*.txt", loader_cls=TextLoader))
        
        documents = []
        for loader in loaders:
            try:
                documents.extend(loader.load())
            except Exception as e:
                print(f"Warning: Failed to load documents with {loader}: {e}")
                continue
        
        # Split documents
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200,
            separators=["\n\n", "\n", " ", ""]
        )
        
        splits = text_splitter.split_documents(documents)
        
        # Create vectorstore
        embeddings = OpenAIEmbeddings()
        self.vectorstore = Chroma.from_documents(
            documents=splits,
            embedding=embeddings,
            persist_directory="./docs_vectorstore"
        )
    
    async def search_documentation(self, query: str, k: int = 5):
        """Search relevant documentation"""
        
        if not self.vectorstore:
            return {"error": "Documentation not indexed"}
        
        # Semantic search
        docs = self.vectorstore.similarity_search(query, k=k)
        
        results = []
        for doc in docs:
            results.append({
                "content": doc.page_content,
                "source": doc.metadata.get('source', 'unknown'),
                "title": doc.metadata.get('title', 'Untitled')
            })
        
        return {
            "success": True,
            "documents": results,
            "query": query
        }
    
    async def get_architectural_guidance(self, app_type: str, requirements: list):
        """Get specific architectural recommendations"""
        
        query = f"architecture patterns for {app_type} applications with requirements: {', '.join(requirements)}"
        
        docs = await self.search_documentation(query)
        
        if docs["success"]:
            return {
                "success": True,
                "recommendations": docs["documents"],
                "summary": self.summarize_architectural_guidance(docs["documents"])
            }
        
        return docs
    
    def summarize_architectural_guidance(self, documents):
        """Summarize multiple documents into actionable guidance"""
        
        content = "\n".join([doc["content"] for doc in documents])
        
        # You could use Claude here to summarize
        summary = f"Based on {len(documents)} documentation sources, here are the key architectural recommendations..."
        
        return summary