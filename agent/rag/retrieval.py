"""
TF-IDF based document retrieval for RAG
"""
from pathlib import Path
from typing import List, Dict, Any
from dataclasses import dataclass
import re
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import numpy as np


@dataclass
class DocumentChunk:
    """Represents a chunk of a document with metadata"""
    content: str
    source: str  # filename
    chunk_id: int
    score: float = 0.0


class SimpleRetriever:
    """Simple TF-IDF based retriever for small document corpus"""
    
    def __init__(self, docs_dir: str = "docs"):
        self.docs_dir = Path(docs_dir)
        self.chunks: List[DocumentChunk] = []
        self.vectorizer = TfidfVectorizer(
            max_features=500,
            stop_words='english',
            ngram_range=(1, 2)
        )
        self.tfidf_matrix = None
        self._load_documents()
    
    def _load_documents(self):
        """Load and chunk all markdown documents"""
        if not self.docs_dir.exists():
            raise FileNotFoundError(f"Documents directory not found: {self.docs_dir}")
        
        # Load all .md files
        md_files = sorted(self.docs_dir.glob("*.md"))
        if not md_files:
            raise ValueError(f"No markdown files found in {self.docs_dir}")
        
        for md_file in md_files:
            content = md_file.read_text(encoding='utf-8')
            # Split by paragraphs (preserving headers)
            chunks = self._chunk_document(content, md_file.name)
            self.chunks.extend(chunks)
        
        # Build TF-IDF index
        if self.chunks:
            corpus = [chunk.content for chunk in self.chunks]
            self.tfidf_matrix = self.vectorizer.fit_transform(corpus)
    
    def _chunk_document(self, content: str, source: str) -> List[DocumentChunk]:
        """Split document into paragraph-level chunks"""
        # Split by double newlines (paragraphs)
        paragraphs = re.split(r'\n\s*\n', content.strip())
        chunks = []
        
        for i, para in enumerate(paragraphs):
            para = para.strip()
            if para and len(para) > 20:  # Skip very short chunks
                chunks.append(DocumentChunk(
                    content=para,
                    source=source,
                    chunk_id=i
                ))
        
        return chunks
    
    def retrieve(self, query: str, top_k: int = 3) -> List[DocumentChunk]:
        """
        Retrieve top-k most relevant chunks using TF-IDF
        
        Args:
            query: User query
            top_k: Number of chunks to return
            
        Returns:
            List of DocumentChunk with scores
        """
        if not self.chunks or self.tfidf_matrix is None:
            return []
        
        # Transform query
        query_vec = self.vectorizer.transform([query])
        
        # Compute cosine similarity
        scores = cosine_similarity(query_vec, self.tfidf_matrix).flatten()
        
        # Get top-k indices
        top_indices = np.argsort(scores)[::-1][:top_k]
        
        # Build results with scores
        results = []
        for idx in top_indices:
            chunk = self.chunks[idx]
            results.append(DocumentChunk(
                content=chunk.content,
                source=chunk.source,
                chunk_id=chunk.chunk_id,
                score=float(scores[idx])
            ))
        
        return results
    
    def get_chunk_citation(self, chunk: DocumentChunk) -> str:
        """Generate citation string for a chunk"""
        source_name = chunk.source.replace('.md', '')
        return f"{source_name}::chunk{chunk.chunk_id}"
