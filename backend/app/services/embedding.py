"""Embedding service using FastEmbed for local text embeddings."""

from typing import List, Optional, Dict, Any
import numpy as np

try:
    from fastembed import TextEmbedding
    FASTEMBED_AVAILABLE = True
except ImportError:
    FASTEMBED_AVAILABLE = False
    TextEmbedding = None


class EmbeddingService:
    """Service for generating text embeddings using FastEmbed."""
    
    def __init__(
        self,
        model_name: str = "BAAI/bge-small-en-v1.5",
        cache_dir: Optional[str] = None
    ):
        """Initialize embedding service with FastEmbed.
        
        Args:
            model_name: Name of the embedding model to use
                Available models:
                - "BAAI/bge-small-en-v1.5" (default, 384 dims, 33MB)
                - "BAAI/bge-base-en-v1.5" (768 dims, 130MB)
                - "sentence-transformers/all-MiniLM-L6-v2" (384 dims)
                - "jinaai/jina-embeddings-v2-small-en" (512 dims)
            cache_dir: Optional directory to cache model files
        """
        self.model_name = model_name
        
        # Initialize FastEmbed model
        if not FASTEMBED_AVAILABLE:
            self.model = None
            self.embedding_dim = 384  # Default dimension
            return
            
        try:
            self.model = TextEmbedding(
                model_name=model_name,
                cache_dir=cache_dir,
                threads=None  # Use all available threads
            )
            # Get embedding dimension from model
            # Generate a test embedding to get dimensions
            test_embed = list(self.model.embed(["test"]))[0]
            self.embedding_dim = len(test_embed)
            print(f"✓ FastEmbed initialized with {model_name} (dim={self.embedding_dim})")
        except Exception as e:
            print(f"Warning: FastEmbed initialization failed: {e}")
            print("Falling back to mock embeddings")
            self.model = None
            self.embedding_dim = 384  # Default for bge-small
    
    async def generate_embedding(self, text: str) -> List[float]:
        """Generate embedding for a single text.
        
        Args:
            text: Text to embed
            
        Returns:
            Embedding vector
        """
        if self.model:
            try:
                # FastEmbed expects a list and returns a generator
                embeddings = list(self.model.embed([text]))
                return embeddings[0].tolist()
            except Exception as e:
                print(f"Embedding generation failed: {e}")
                return self._fallback_embedding(text)
        else:
            return self._fallback_embedding(text)
    
    async def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for multiple texts (alias for generate_embeddings).
        
        Args:
            texts: List of texts to embed
            
        Returns:
            List of embedding vectors
        """
        return await self.generate_embeddings(texts)
    
    async def generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for multiple texts.
        
        Args:
            texts: List of texts to embed
            
        Returns:
            List of embedding vectors
        """
        if self.model and texts:
            try:
                # FastEmbed can process batch efficiently
                embeddings = list(self.model.embed(texts))
                return [emb.tolist() for emb in embeddings]
            except Exception as e:
                print(f"Batch embedding generation failed: {e}")
                return [self._fallback_embedding(text) for text in texts]
        else:
            return [self._fallback_embedding(text) for text in texts]
    
    def _fallback_embedding(self, text: str) -> List[float]:
        """Generate fallback embedding when FastEmbed is not available.
        
        Args:
            text: Text to embed
            
        Returns:
            Mock embedding vector
        """
        # Deterministic fallback based on text hash
        np.random.seed(hash(text) % 2**32)
        embedding = np.random.randn(self.embedding_dim) * 0.1
        return embedding.tolist()
    
    def calculate_similarity(
        self,
        embedding1: List[float],
        embedding2: List[float]
    ) -> float:
        """Calculate cosine similarity between two embeddings.
        
        Args:
            embedding1: First embedding
            embedding2: Second embedding
            
        Returns:
            Similarity score between -1 and 1
        """
        # Convert to numpy arrays
        vec1 = np.array(embedding1)
        vec2 = np.array(embedding2)
        
        # Calculate cosine similarity
        dot_product = np.dot(vec1, vec2)
        norm1 = np.linalg.norm(vec1)
        norm2 = np.linalg.norm(vec2)
        
        if norm1 == 0 or norm2 == 0:
            return 0.0
        
        similarity = dot_product / (norm1 * norm2)
        return float(similarity)
    
    def calculate_similarities(
        self,
        query_embedding: List[float],
        embeddings: List[List[float]]
    ) -> List[float]:
        """Calculate similarities between query and multiple embeddings.
        
        Args:
            query_embedding: Query embedding
            embeddings: List of embeddings to compare against
            
        Returns:
            List of similarity scores
        """
        if not embeddings:
            return []
        
        query_vec = np.array(query_embedding)
        embedding_matrix = np.array(embeddings)
        
        # Vectorized cosine similarity
        dot_products = np.dot(embedding_matrix, query_vec)
        norms = np.linalg.norm(embedding_matrix, axis=1) * np.linalg.norm(query_vec)
        
        # Avoid division by zero
        similarities = np.divide(
            dot_products,
            norms,
            out=np.zeros_like(dot_products),
            where=norms != 0
        )
        
        return similarities.tolist()
    
    def find_most_similar(
        self,
        query_embedding: List[float],
        embeddings: List[List[float]],
        top_k: int = 10,
        threshold: float = 0.0
    ) -> List[tuple[int, float]]:
        """Find most similar embeddings to query.
        
        Args:
            query_embedding: Query embedding
            embeddings: List of embeddings to search
            top_k: Number of top results to return
            threshold: Minimum similarity threshold
            
        Returns:
            List of (index, similarity) tuples sorted by similarity
        """
        similarities = self.calculate_similarities(query_embedding, embeddings)
        
        # Get indices and scores
        indexed_similarities = [
            (i, score) for i, score in enumerate(similarities)
            if score >= threshold
        ]
        
        # Sort by similarity (descending)
        indexed_similarities.sort(key=lambda x: x[1], reverse=True)
        
        return indexed_similarities[:top_k]
    
    def get_model_info(self) -> Dict[str, Any]:
        """Get information about the current embedding model.
        
        Returns:
            Dictionary with model information
        """
        return {
            "model_name": self.model_name,
            "embedding_dimension": self.embedding_dim,
            "is_initialized": self.model is not None,
            "type": "FastEmbed" if self.model else "Fallback"
        }