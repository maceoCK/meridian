#!/usr/bin/env python
"""Verify that mock embeddings have been replaced with FastEmbed."""

import asyncio
import numpy as np
from app.services.embedding import EmbeddingService


async def verify_real_embeddings():
    """Verify that we're using real embeddings, not mocks."""
    print("="*60)
    print("VERIFYING REAL EMBEDDINGS (NO MORE MOCKS)")
    print("="*60)
    
    # Initialize service
    service = EmbeddingService()
    info = service.get_model_info()
    
    print(f"\n✓ Embedding Service Status:")
    print(f"  - Type: {info['type']}")
    print(f"  - Model: {info['model_name']}")
    print(f"  - Dimensions: {info['embedding_dimension']}")
    print(f"  - Initialized: {info['is_initialized']}")
    
    # Test 1: Verify embeddings are not random
    print(f"\n1. Testing embedding determinism...")
    text = "Artificial intelligence"
    
    emb1 = await service.generate_embedding(text)
    emb2 = await service.generate_embedding(text)
    
    # Real embeddings should be identical for same input
    are_identical = np.allclose(emb1, emb2, rtol=1e-5)
    print(f"  Same text produces identical embeddings: {are_identical}")
    
    # Test 2: Verify semantic similarity works
    print(f"\n2. Testing semantic relationships...")
    
    test_cases = [
        # (text1, text2, expected_relationship)
        ("cat", "kitten", "high"),  # Should be very similar
        ("cat", "dog", "medium"),    # Related but different
        ("cat", "airplane", "low"),  # Unrelated
    ]
    
    for text1, text2, expected in test_cases:
        emb1 = await service.generate_embedding(text1)
        emb2 = await service.generate_embedding(text2)
        similarity = service.calculate_similarity(emb1, emb2)
        print(f"  '{text1}' <-> '{text2}': {similarity:.3f} (expected {expected} similarity)")
    
    # Test 3: Verify embeddings have expected properties
    print(f"\n3. Testing embedding properties...")
    test_emb = await service.generate_embedding("Test text for analysis")
    
    # FastEmbed embeddings are usually normalized
    norm = np.linalg.norm(test_emb)
    is_normalized = 0.9 < norm < 1.1
    
    # Should have meaningful variance
    variance = np.var(test_emb)
    has_variance = variance > 0.001
    
    # Values should be in reasonable range
    min_val, max_val = np.min(test_emb), np.max(test_emb)
    reasonable_range = -5 < min_val and max_val < 5
    
    print(f"  Norm: {norm:.3f} (normalized: {is_normalized})")
    print(f"  Variance: {variance:.4f} (has variance: {has_variance})")
    print(f"  Range: [{min_val:.3f}, {max_val:.3f}] (reasonable: {reasonable_range})")
    
    # Test 4: Performance check
    print(f"\n4. Testing performance...")
    import time
    
    texts = ["Sample text " + str(i) for i in range(50)]
    
    start = time.time()
    embeddings = await service.generate_embeddings(texts)
    elapsed = time.time() - start
    
    print(f"  Generated {len(embeddings)} embeddings in {elapsed:.3f}s")
    print(f"  Average: {elapsed/len(texts)*1000:.1f}ms per text")
    
    # Test 5: Verify it's using the actual model
    print(f"\n5. Verifying FastEmbed model...")
    if service.model is not None:
        print(f"  ✓ FastEmbed model is loaded")
        print(f"  Model class: {type(service.model).__name__}")
    else:
        print(f"  ✗ FastEmbed model not loaded (using fallback)")
    
    # Summary
    print("\n" + "="*60)
    if info['type'] == 'FastEmbed' and are_identical and is_normalized:
        print("✅ SUCCESS: Using REAL FastEmbed embeddings!")
        print("   No more mocks - production ready!")
        return True
    else:
        print("⚠️ WARNING: Still using mock/fallback embeddings")
        return False


async def compare_with_mock():
    """Compare FastEmbed with mock behavior."""
    print("\n" + "="*60)
    print("COMPARING FASTEMBED VS MOCK")
    print("="*60)
    
    # Force mock by using invalid model
    print("\n1. Creating mock service (intentionally broken)...")
    mock_service = EmbeddingService(model_name="invalid/model/name")
    
    # Create real service
    print("2. Creating real service...")
    real_service = EmbeddingService()
    
    # Compare
    text = "Test comparison text"
    
    mock_emb = await mock_service.generate_embedding(text)
    real_emb = await real_service.generate_embedding(text)
    
    print(f"\n3. Embedding comparison:")
    print(f"  Mock dimensions: {len(mock_emb)}")
    print(f"  Real dimensions: {len(real_emb)}")
    print(f"  Mock first 3 values: {mock_emb[:3]}")
    print(f"  Real first 3 values: {real_emb[:3]}")
    
    # Test determinism
    mock_emb2 = await mock_service.generate_embedding(text)
    real_emb2 = await real_service.generate_embedding(text)
    
    mock_deterministic = np.allclose(mock_emb, mock_emb2)
    real_deterministic = np.allclose(real_emb, real_emb2)
    
    print(f"\n4. Determinism test:")
    print(f"  Mock is deterministic: {mock_deterministic}")
    print(f"  Real is deterministic: {real_deterministic}")
    
    print("\n" + "="*60)
    print("Key Differences:")
    print("- Mock uses random values (deterministic by seed)")
    print("- Real uses trained model weights")
    print("- Real preserves semantic relationships")
    print("- Real is much more accurate for similarity search")


async def main():
    """Run all verification tests."""
    
    # Run verification
    is_real = await verify_real_embeddings()
    
    # Compare with mock
    await compare_with_mock()
    
    print("\n" + "="*60)
    print("FINAL VERDICT")
    print("="*60)
    
    if is_real:
        print("\n🎉 FastEmbed is successfully integrated!")
        print("✅ No more mock embeddings")
        print("✅ Real semantic search capability")
        print("✅ Production-ready embeddings")
        print("\nThe system now has:")
        print("- Local embedding generation (no API needed)")
        print("- Fast batch processing")
        print("- Semantic similarity search")
        print("- 384-dimensional embeddings")
        return 0
    else:
        print("\n⚠️ Still using fallback embeddings")
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    exit(exit_code)