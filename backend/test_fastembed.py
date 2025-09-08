#!/usr/bin/env python
"""Test FastEmbed integration."""

import asyncio
import time
import numpy as np
from app.services.embedding import EmbeddingService


async def test_fastembed():
    """Test FastEmbed functionality."""
    print("="*60)
    print("TESTING FASTEMBED INTEGRATION")
    print("="*60)
    
    # Initialize embedding service
    print("\n1. Initializing EmbeddingService...")
    service = EmbeddingService()
    
    # Get model info
    info = service.get_model_info()
    print(f"\nModel Info:")
    for key, value in info.items():
        print(f"  {key}: {value}")
    
    # Test single embedding
    print("\n2. Testing single text embedding...")
    text = "Artificial intelligence is transforming healthcare"
    
    start = time.time()
    embedding = await service.generate_embedding(text)
    elapsed = time.time() - start
    
    print(f"  Text: '{text[:50]}...'")
    print(f"  Embedding shape: {len(embedding)} dimensions")
    print(f"  First 5 values: {embedding[:5]}")
    print(f"  Time: {elapsed:.3f} seconds")
    
    # Test batch embeddings
    print("\n3. Testing batch embeddings...")
    texts = [
        "Machine learning algorithms detect diseases",
        "AI helps doctors make better diagnoses",
        "Healthcare data analysis improves outcomes",
        "The weather today is sunny and warm",  # Unrelated
        "Machine learning in medical imaging"
    ]
    
    start = time.time()
    embeddings = await service.generate_embeddings(texts)
    elapsed = time.time() - start
    
    print(f"  Batch size: {len(texts)} texts")
    print(f"  Generated: {len(embeddings)} embeddings")
    print(f"  Time: {elapsed:.3f} seconds ({elapsed/len(texts):.3f} per text)")
    
    # Test similarity calculation
    print("\n4. Testing similarity calculation...")
    query = "AI in healthcare diagnosis"
    query_embedding = await service.generate_embedding(query)
    
    similarities = service.calculate_similarities(query_embedding, embeddings)
    
    print(f"  Query: '{query}'")
    print(f"  Similarities to batch texts:")
    for i, (text, sim) in enumerate(zip(texts, similarities)):
        print(f"    [{i}] {sim:.3f} - '{text[:50]}...'")
    
    # Test finding most similar
    print("\n5. Testing find_most_similar...")
    top_results = service.find_most_similar(
        query_embedding,
        embeddings,
        top_k=3,
        threshold=0.5
    )
    
    print(f"  Top 3 most similar (threshold=0.5):")
    for idx, score in top_results:
        print(f"    [{idx}] Score: {score:.3f} - '{texts[idx][:50]}...'")
    
    # Test semantic similarity
    print("\n6. Testing semantic similarity...")
    pairs = [
        ("AI in healthcare", "Machine learning in medicine"),
        ("AI in healthcare", "The weather is nice today"),
        ("Dog", "Cat"),
        ("Dog", "Puppy")
    ]
    
    for text1, text2 in pairs:
        emb1 = await service.generate_embedding(text1)
        emb2 = await service.generate_embedding(text2)
        similarity = service.calculate_similarity(emb1, emb2)
        print(f"  '{text1}' <-> '{text2}'")
        print(f"    Similarity: {similarity:.3f}")
    
    # Performance test
    print("\n7. Performance test...")
    test_texts = ["Test text " + str(i) for i in range(100)]
    
    start = time.time()
    batch_embeddings = await service.generate_embeddings(test_texts)
    batch_time = time.time() - start
    
    print(f"  Batch processing 100 texts: {batch_time:.3f} seconds")
    print(f"  Average per text: {batch_time/100*1000:.1f} ms")
    
    # Verify embedding quality
    print("\n8. Embedding quality check...")
    test_emb = batch_embeddings[0]
    
    # Check properties
    is_normalized = abs(np.linalg.norm(test_emb) - 1.0) < 0.1
    has_variance = np.std(test_emb) > 0.01
    in_range = all(-10 < x < 10 for x in test_emb)
    
    print(f"  Approximately normalized: {is_normalized}")
    print(f"  Has variance: {has_variance}")
    print(f"  Values in reasonable range: {in_range}")
    
    print("\n" + "="*60)
    print("FASTEMBED TEST COMPLETE")
    print("="*60)
    
    # Summary
    if info["is_initialized"]:
        print("\n✅ FastEmbed is working properly!")
        print(f"   Model: {info['model_name']}")
        print(f"   Dimensions: {info['embedding_dimension']}")
    else:
        print("\n⚠️ FastEmbed failed to initialize, using fallback")
    
    return info["is_initialized"]


if __name__ == "__main__":
    success = asyncio.run(test_fastembed())
    exit(0 if success else 1)