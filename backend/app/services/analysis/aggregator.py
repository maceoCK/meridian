"""
Insight aggregation and deduplication service
"""

import logging
from typing import List, Dict, Any, Optional, Tuple
from collections import defaultdict
import hashlib

logger = logging.getLogger(__name__)

try:
    import numpy as np
    from sklearn.metrics.pairwise import cosine_similarity
    from sklearn.cluster import DBSCAN
    SKLEARN_AVAILABLE = True
except ImportError:
    SKLEARN_AVAILABLE = False
    np = None
    cosine_similarity = None
    DBSCAN = None

try:
    from sentence_transformers import SentenceTransformer
    TRANSFORMERS_AVAILABLE = True
except ImportError:
    TRANSFORMERS_AVAILABLE = False
    SentenceTransformer = None
    logger.warning("sentence-transformers not available, using simple deduplication")

from .models import Insight, InsightCluster, Entity, Evidence


class InsightAggregator:
    """Aggregate and deduplicate insights using embeddings and clustering"""
    
    def __init__(
        self,
        embedding_model: str = "all-MiniLM-L6-v2",
        similarity_threshold: float = 0.75,
        min_cluster_size: int = 2,
        use_embeddings: bool = True
    ):
        """
        Initialize aggregator
        
        Args:
            embedding_model: Model for generating embeddings
            similarity_threshold: Threshold for considering insights similar
            min_cluster_size: Minimum size for a cluster
            use_embeddings: Whether to use embeddings for similarity
        """
        self.similarity_threshold = similarity_threshold
        self.min_cluster_size = min_cluster_size
        self.use_embeddings = use_embeddings and TRANSFORMERS_AVAILABLE
        
        # Initialize embedding model if available
        self.embedding_model = None
        if self.use_embeddings:
            try:
                self.embedding_model = SentenceTransformer(embedding_model)
                logger.info(f"Loaded embedding model: {embedding_model}")
            except Exception as e:
                logger.error(f"Failed to load embedding model: {e}")
                self.use_embeddings = False
        
        # Metrics
        self.total_aggregated = 0
        self.total_clusters = 0
        self.total_duplicates = 0
        self.embeddings_cache = {}
    
    async def aggregate_insights(
        self,
        insights: List[Insight],
        merge_similar: bool = True,
        cluster_insights: bool = True
    ) -> List[Insight]:
        """
        Aggregate and deduplicate insights
        
        Args:
            insights: List of insights to aggregate
            merge_similar: Whether to merge similar insights
            cluster_insights: Whether to cluster insights
            
        Returns:
            List of aggregated insights
        """
        if not insights:
            return []
        
        # Step 1: Remove exact duplicates
        unique_insights = self._remove_exact_duplicates(insights)
        
        # Step 2: Generate embeddings if using them
        if self.use_embeddings and len(unique_insights) > 1:
            embeddings = self._generate_embeddings(unique_insights)
        else:
            embeddings = None
        
        # Step 3: Cluster similar insights
        if cluster_insights and len(unique_insights) > 1:
            clusters = self._cluster_insights(unique_insights, embeddings)
        else:
            # Each insight is its own cluster
            clusters = [
                InsightCluster(
                    id=f"cluster_{i}",
                    insights=[insight],
                    representative_insight=insight,
                    similarity_threshold=self.similarity_threshold,
                    size=1
                )
                for i, insight in enumerate(unique_insights)
            ]
        
        # Step 4: Merge insights within clusters if requested
        if merge_similar:
            merged_insights = []
            for cluster in clusters:
                if cluster.size > 1:
                    # Merge insights in cluster
                    merged = cluster.merge_insights()
                    merged_insights.append(merged)
                    self.total_duplicates += cluster.size - 1
                else:
                    # Single insight, no merging needed
                    merged_insights.append(cluster.representative_insight)
        else:
            # Return representative insights without merging
            merged_insights = [c.representative_insight for c in clusters]
        
        # Step 5: Rank insights by importance and confidence
        ranked_insights = self._rank_insights(merged_insights)
        
        # Update metrics
        self.total_aggregated += len(insights)
        self.total_clusters += len(clusters)
        
        logger.info(
            f"Aggregated {len(insights)} insights into {len(ranked_insights)} "
            f"({self.total_duplicates} duplicates removed)"
        )
        
        return ranked_insights
    
    def _remove_exact_duplicates(self, insights: List[Insight]) -> List[Insight]:
        """Remove insights with identical content"""
        seen_hashes = set()
        unique = []
        
        for insight in insights:
            # Create hash of content
            content_hash = hashlib.md5(
                insight.content.lower().strip().encode()
            ).hexdigest()
            
            if content_hash not in seen_hashes:
                seen_hashes.add(content_hash)
                unique.append(insight)
            else:
                self.total_duplicates += 1
        
        return unique
    
    def _generate_embeddings(self, insights: List[Insight]) -> Optional[Any]:
        """Generate embeddings for insights"""
        if not self.embedding_model:
            return None
        
        texts = []
        for insight in insights:
            # Check cache
            cache_key = hashlib.md5(insight.content.encode()).hexdigest()
            if cache_key not in self.embeddings_cache:
                texts.append(insight.content)
            else:
                texts.append(None)  # Placeholder
        
        # Generate embeddings for uncached texts
        if any(t is not None for t in texts):
            non_cached_texts = [t for t in texts if t is not None]
            new_embeddings = self.embedding_model.encode(
                non_cached_texts,
                convert_to_numpy=True,
                show_progress_bar=False
            )
            
            # Build full embeddings array
            embeddings = []
            new_idx = 0
            for i, text in enumerate(texts):
                if text is not None:
                    # New embedding
                    embedding = new_embeddings[new_idx]
                    new_idx += 1
                    # Cache it
                    cache_key = hashlib.md5(insights[i].content.encode()).hexdigest()
                    self.embeddings_cache[cache_key] = embedding
                    embeddings.append(embedding)
                else:
                    # Use cached embedding
                    cache_key = hashlib.md5(insights[i].content.encode()).hexdigest()
                    embeddings.append(self.embeddings_cache[cache_key])
            
            return np.array(embeddings)
        else:
            # All cached
            embeddings = []
            for insight in insights:
                cache_key = hashlib.md5(insight.content.encode()).hexdigest()
                embeddings.append(self.embeddings_cache[cache_key])
            return np.array(embeddings)
    
    def _cluster_insights(
        self,
        insights: List[Insight],
        embeddings: Optional[Any] = None
    ) -> List[InsightCluster]:
        """Cluster similar insights"""
        if len(insights) < 2:
            return [
                InsightCluster(
                    id="cluster_0",
                    insights=insights,
                    representative_insight=insights[0],
                    similarity_threshold=self.similarity_threshold,
                    size=len(insights)
                )
            ]
        
        # Calculate similarity matrix
        if embeddings is not None:
            # Use embeddings for similarity
            similarity_matrix = cosine_similarity(embeddings)
        else:
            # Use simple text similarity
            similarity_matrix = self._calculate_text_similarity_matrix(insights)
        
        # Apply clustering
        if len(insights) > 2:
            # Use DBSCAN for clustering
            clustering = DBSCAN(
                eps=1 - self.similarity_threshold,  # Convert similarity to distance
                min_samples=self.min_cluster_size,
                metric="precomputed"
            )
            
            # Convert similarity to distance for DBSCAN
            distance_matrix = 1 - similarity_matrix
            labels = clustering.fit_predict(distance_matrix)
        else:
            # Simple clustering for 2 insights
            if similarity_matrix[0, 1] >= self.similarity_threshold:
                labels = [0, 0]  # Same cluster
            else:
                labels = [0, 1]  # Different clusters
        
        # Group insights by cluster
        clusters_dict = defaultdict(list)
        for i, label in enumerate(labels):
            clusters_dict[label].append(insights[i])
        
        # Create InsightCluster objects
        clusters = []
        for cluster_id, cluster_insights in clusters_dict.items():
            # Select representative insight (highest confidence)
            representative = max(
                cluster_insights,
                key=lambda i: (i.confidence_score, i.importance_score)
            )
            
            cluster = InsightCluster(
                id=f"cluster_{cluster_id}",
                insights=cluster_insights,
                representative_insight=representative,
                similarity_threshold=self.similarity_threshold,
                size=len(cluster_insights)
            )
            clusters.append(cluster)
        
        return clusters
    
    def _calculate_text_similarity_matrix(
        self,
        insights: List[Insight]
    ) -> Any:
        """Calculate pairwise text similarity using Jaccard similarity"""
        n = len(insights)
        similarity_matrix = np.zeros((n, n))
        
        for i in range(n):
            for j in range(i, n):
                if i == j:
                    similarity_matrix[i, j] = 1.0
                else:
                    sim = self._jaccard_similarity(
                        insights[i].content,
                        insights[j].content
                    )
                    similarity_matrix[i, j] = sim
                    similarity_matrix[j, i] = sim
        
        return similarity_matrix
    
    def _jaccard_similarity(self, text1: str, text2: str) -> float:
        """Calculate Jaccard similarity between two texts"""
        words1 = set(text1.lower().split())
        words2 = set(text2.lower().split())
        
        if not words1 or not words2:
            return 0.0
        
        intersection = words1.intersection(words2)
        union = words1.union(words2)
        
        return len(intersection) / len(union) if union else 0.0
    
    def _rank_insights(self, insights: List[Insight]) -> List[Insight]:
        """Rank insights by importance and confidence"""
        # Calculate composite score
        for insight in insights:
            # Weighted score: importance (40%) + confidence (60%)
            insight.metadata["ranking_score"] = (
                insight.importance_score / 10 * 0.4 +
                insight.confidence_score * 0.6
            )
        
        # Sort by composite score
        ranked = sorted(
            insights,
            key=lambda i: i.metadata.get("ranking_score", 0),
            reverse=True
        )
        
        return ranked
    
    def find_cross_source_patterns(
        self,
        insights: List[Insight]
    ) -> Dict[str, List[Insight]]:
        """
        Find patterns that appear across multiple sources
        
        Args:
            insights: List of insights to analyze
            
        Returns:
            Dictionary of patterns to insights
        """
        patterns = defaultdict(list)
        
        # Group by insight type
        for insight in insights:
            patterns[f"type:{insight.type.value}"].append(insight)
        
        # Group by entities mentioned
        entity_insights = defaultdict(list)
        for insight in insights:
            for entity in insight.entities:
                key = entity.canonical_name or entity.text
                entity_insights[f"entity:{key}"].append(insight)
        
        # Only keep patterns with multiple sources
        cross_source_patterns = {}
        for pattern_key, pattern_insights in {**patterns, **entity_insights}.items():
            unique_sources = set()
            for insight in pattern_insights:
                unique_sources.update(insight.source_ids)
            
            if len(unique_sources) > 1:
                cross_source_patterns[pattern_key] = pattern_insights
        
        return cross_source_patterns
    
    def calculate_topic_distribution(
        self,
        insights: List[Insight]
    ) -> Dict[str, float]:
        """
        Calculate distribution of insight types/topics
        
        Args:
            insights: List of insights
            
        Returns:
            Distribution of topics
        """
        total = len(insights)
        if total == 0:
            return {}
        
        type_counts = defaultdict(int)
        for insight in insights:
            type_counts[insight.type.value] += 1
        
        distribution = {
            type_name: count / total
            for type_name, count in type_counts.items()
        }
        
        return distribution
    
    def identify_key_themes(
        self,
        insights: List[Insight],
        top_n: int = 5
    ) -> List[Tuple[str, List[Insight]]]:
        """
        Identify key themes from insights
        
        Args:
            insights: List of insights
            top_n: Number of top themes to return
            
        Returns:
            List of (theme, insights) tuples
        """
        # Extract key terms from high-confidence insights
        term_insights = defaultdict(list)
        
        for insight in insights:
            if insight.confidence_score < 0.5:
                continue
            
            # Extract key terms (simple approach - could use TF-IDF)
            words = insight.content.lower().split()
            
            # Filter common words
            stop_words = {
                "the", "is", "at", "which", "on", "a", "an", "as", "are",
                "was", "were", "been", "be", "have", "has", "had", "do",
                "does", "did", "will", "would", "could", "should", "may",
                "might", "must", "can", "this", "that", "these", "those",
                "i", "you", "he", "she", "it", "we", "they", "what", "who",
                "when", "where", "why", "how", "all", "each", "every", "both",
                "few", "more", "most", "other", "some", "such", "only", "own",
                "same", "so", "than", "too", "very", "just", "in", "of", "to",
                "for", "with", "about", "against", "between", "into", "through",
                "during", "before", "after", "above", "below", "from", "up",
                "down", "out", "off", "over", "under", "again", "further",
                "then", "once"
            }
            
            key_words = [
                w for w in words 
                if len(w) > 3 and w not in stop_words
            ]
            
            # Add to term insights
            for word in key_words[:5]:  # Top 5 words per insight
                term_insights[word].append(insight)
        
        # Sort by frequency and importance
        themes = []
        for term, term_insight_list in term_insights.items():
            if len(term_insight_list) < 2:
                continue
            
            avg_importance = sum(
                i.importance_score for i in term_insight_list
            ) / len(term_insight_list)
            
            themes.append((
                term,
                term_insight_list,
                len(term_insight_list) * avg_importance
            ))
        
        # Sort by score and return top N
        themes.sort(key=lambda x: x[2], reverse=True)
        
        return [(theme, insights) for theme, insights, _ in themes[:top_n]]
    
    def get_aggregation_summary(
        self,
        original_insights: List[Insight],
        aggregated_insights: List[Insight]
    ) -> Dict[str, Any]:
        """
        Get summary of aggregation results
        
        Args:
            original_insights: Original list of insights
            aggregated_insights: Aggregated list of insights
            
        Returns:
            Summary statistics
        """
        return {
            "original_count": len(original_insights),
            "aggregated_count": len(aggregated_insights),
            "reduction_rate": 1 - (len(aggregated_insights) / max(len(original_insights), 1)),
            "duplicates_removed": self.total_duplicates,
            "clusters_formed": self.total_clusters,
            "avg_cluster_size": len(original_insights) / max(self.total_clusters, 1),
            "high_confidence_insights": sum(
                1 for i in aggregated_insights 
                if i.confidence_score >= 0.8
            ),
            "topic_distribution": self.calculate_topic_distribution(aggregated_insights),
            "unique_sources": len(set(
                source_id 
                for i in aggregated_insights 
                for source_id in i.source_ids
            )),
            "unique_entities": len(set(
                e.canonical_name or e.text
                for i in aggregated_insights
                for e in i.entities
            ))
        }
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get aggregation metrics"""
        return {
            "total_aggregated": self.total_aggregated,
            "total_clusters": self.total_clusters,
            "total_duplicates": self.total_duplicates,
            "deduplication_rate": (
                self.total_duplicates / max(self.total_aggregated, 1)
            ),
            "using_embeddings": self.use_embeddings,
            "embeddings_cached": len(self.embeddings_cache),
            "similarity_threshold": self.similarity_threshold
        }