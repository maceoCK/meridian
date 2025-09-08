"""
Confidence scoring system for insights
"""

import logging
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
from collections import defaultdict
import json

from ..llm import LLMProvider, LLMRequest
from ..llm.prompts import InsightExtractionPrompts
from .models import Insight, InsightType, ConfidenceLevel, ConfidenceFactors

logger = logging.getLogger(__name__)


class ConfidenceScorer:
    """Score confidence levels for insights based on multiple factors"""
    
    # Domain authority scores (examples)
    DOMAIN_AUTHORITY = {
        "harvard.edu": 0.95,
        "stanford.edu": 0.95,
        "mit.edu": 0.95,
        "reuters.com": 0.90,
        "bloomberg.com": 0.90,
        "wsj.com": 0.90,
        "techcrunch.com": 0.80,
        "forbes.com": 0.75,
        "medium.com": 0.50,
        "reddit.com": 0.40,
        "twitter.com": 0.35,
    }
    
    def __init__(
        self,
        llm_provider: Optional[LLMProvider] = None,
        min_confidence_threshold: float = 0.3,
        corroboration_threshold: float = 0.7
    ):
        """
        Initialize confidence scorer
        
        Args:
            llm_provider: Optional LLM provider for advanced scoring
            min_confidence_threshold: Minimum confidence score
            corroboration_threshold: Similarity threshold for corroboration
        """
        self.llm_provider = llm_provider
        self.prompts = InsightExtractionPrompts() if llm_provider else None
        self.min_confidence_threshold = min_confidence_threshold
        self.corroboration_threshold = corroboration_threshold
        
        # Metrics
        self.total_scored = 0
        self.avg_confidence = 0.0
        self.confidence_distribution = defaultdict(int)
    
    async def score_insight(
        self,
        insight: Insight,
        all_insights: Optional[List[Insight]] = None,
        source_metadata: Optional[Dict[str, Any]] = None
    ) -> Insight:
        """
        Calculate confidence score for an insight
        
        Args:
            insight: Insight to score
            all_insights: All insights for corroboration check
            source_metadata: Metadata about the source
            
        Returns:
            Insight with updated confidence score
        """
        # Calculate individual factors
        evidence_strength = self._calculate_evidence_strength(insight)
        source_credibility = self._calculate_source_credibility(
            insight, source_metadata
        )
        corroboration = await self._calculate_corroboration(
            insight, all_insights
        ) if all_insights else 0.0
        recency = self._calculate_recency(insight, source_metadata)
        consistency = self._calculate_consistency(insight)
        
        # Create confidence factors
        factors = ConfidenceFactors(
            evidence_strength=evidence_strength,
            source_credibility=source_credibility,
            corroboration=corroboration,
            recency=recency,
            consistency=consistency
        )
        
        # Calculate weighted score
        confidence_score = factors.calculate_weighted_score()
        
        # Apply minimum threshold
        confidence_score = max(confidence_score, self.min_confidence_threshold)
        
        # Determine confidence level
        if confidence_score >= 0.8:
            confidence_level = ConfidenceLevel.HIGH
        elif confidence_score >= 0.5:
            confidence_level = ConfidenceLevel.MEDIUM
        else:
            confidence_level = ConfidenceLevel.LOW
        
        # Update insight
        insight.confidence_factors = factors
        insight.confidence_score = confidence_score
        insight.confidence_level = confidence_level
        
        # Update metrics
        self.total_scored += 1
        self.avg_confidence = (
            (self.avg_confidence * (self.total_scored - 1) + confidence_score) 
            / self.total_scored
        )
        self.confidence_distribution[confidence_level.value] += 1
        
        logger.debug(
            f"Scored insight: {confidence_score:.2f} "
            f"(E:{evidence_strength:.2f}, S:{source_credibility:.2f}, "
            f"C:{corroboration:.2f}, R:{recency:.2f}, Co:{consistency:.2f})"
        )
        
        return insight
    
    def _calculate_evidence_strength(self, insight: Insight) -> float:
        """
        Calculate evidence strength based on quantity and quality
        
        Args:
            insight: Insight to evaluate
            
        Returns:
            Evidence strength score (0-1)
        """
        if not insight.evidence:
            return 0.2  # Base score for no evidence
        
        # Factors to consider
        num_evidence = len(insight.evidence)
        avg_strength = sum(e.strength for e in insight.evidence) / num_evidence
        
        # Check for diverse evidence types
        evidence_types = set()
        for e in insight.evidence:
            if e.metadata:
                evidence_types.add(e.metadata.get("type", "unknown"))
        
        type_diversity_bonus = min(len(evidence_types) * 0.1, 0.3)
        
        # Calculate score
        quantity_score = min(num_evidence / 5, 1.0)  # Max at 5 pieces
        quality_score = avg_strength
        
        score = (quantity_score * 0.4 + quality_score * 0.6) + type_diversity_bonus
        
        return min(score, 1.0)
    
    def _calculate_source_credibility(
        self,
        insight: Insight,
        source_metadata: Optional[Dict[str, Any]] = None
    ) -> float:
        """
        Calculate source credibility based on domain and metadata
        
        Args:
            insight: Insight to evaluate
            source_metadata: Source metadata
            
        Returns:
            Source credibility score (0-1)
        """
        base_score = 0.5  # Default credibility
        
        # Check domain authority
        if insight.evidence:
            domains = []
            for e in insight.evidence:
                url = e.source_url
                if url:
                    # Extract domain
                    from urllib.parse import urlparse
                    domain = urlparse(url).netloc.lower()
                    domain = domain.replace("www.", "")
                    domains.append(domain)
            
            if domains:
                # Get highest authority score
                authority_scores = [
                    self.DOMAIN_AUTHORITY.get(d, 0.5) for d in domains
                ]
                base_score = max(authority_scores)
        
        # Adjust based on metadata if available
        if source_metadata:
            # Check for author credibility
            if source_metadata.get("author"):
                base_score += 0.1
            
            # Check for publication date
            if source_metadata.get("published_date"):
                base_score += 0.05
            
            # Check for citations/references
            if source_metadata.get("citations_count", 0) > 5:
                base_score += 0.1
        
        return min(base_score, 1.0)
    
    async def _calculate_corroboration(
        self,
        insight: Insight,
        all_insights: List[Insight]
    ) -> float:
        """
        Calculate corroboration score based on similar insights
        
        Args:
            insight: Insight to evaluate
            all_insights: All insights to check against
            
        Returns:
            Corroboration score (0-1)
        """
        if not all_insights or len(all_insights) < 2:
            return 0.0
        
        corroborating_insights = []
        
        for other in all_insights:
            if other.id == insight.id:
                continue
            
            # Simple similarity check (could use embeddings for better accuracy)
            similarity = self._calculate_text_similarity(
                insight.content,
                other.content
            )
            
            if similarity > self.corroboration_threshold:
                corroborating_insights.append(other)
        
        if not corroborating_insights:
            return 0.0
        
        # Calculate corroboration score
        num_corroborating = len(corroborating_insights)
        unique_sources = len(set(
            source_id 
            for i in corroborating_insights 
            for source_id in i.source_ids
        ))
        
        # More sources = higher confidence
        source_diversity_score = min(unique_sources / 3, 1.0)
        quantity_score = min(num_corroborating / 3, 1.0)
        
        return (source_diversity_score * 0.7 + quantity_score * 0.3)
    
    def _calculate_recency(
        self,
        insight: Insight,
        source_metadata: Optional[Dict[str, Any]] = None
    ) -> float:
        """
        Calculate recency score based on content age
        
        Args:
            insight: Insight to evaluate
            source_metadata: Source metadata
            
        Returns:
            Recency score (0-1)
        """
        # Check insight creation time
        now = datetime.now()
        insight_age = now - insight.created_at
        
        # Check source publication date if available
        if source_metadata and source_metadata.get("published_date"):
            try:
                pub_date = datetime.fromisoformat(
                    source_metadata["published_date"]
                )
                content_age = now - pub_date
                
                # Score based on age
                if content_age < timedelta(days=7):
                    return 1.0  # Very recent
                elif content_age < timedelta(days=30):
                    return 0.9  # Recent
                elif content_age < timedelta(days=90):
                    return 0.7  # Somewhat recent
                elif content_age < timedelta(days=365):
                    return 0.5  # Within a year
                else:
                    return 0.3  # Old
            except:
                pass
        
        # Default based on extraction time
        if insight_age < timedelta(hours=1):
            return 0.9
        elif insight_age < timedelta(days=1):
            return 0.8
        else:
            return 0.7
    
    def _calculate_consistency(self, insight: Insight) -> float:
        """
        Calculate internal consistency of the insight
        
        Args:
            insight: Insight to evaluate
            
        Returns:
            Consistency score (0-1)
        """
        score = 0.5  # Base score
        
        # Check if evidence supports the insight
        if insight.evidence:
            # All evidence from same source is consistent
            unique_sources = len(set(e.source_id for e in insight.evidence))
            if unique_sources == 1:
                score += 0.2
            
            # High evidence strength indicates consistency
            avg_strength = sum(e.strength for e in insight.evidence) / len(insight.evidence)
            score += avg_strength * 0.3
        
        # Check if entities are relevant to insight type
        if insight.entities:
            if insight.type in [InsightType.COMPARISON, InsightType.TREND]:
                # These types should have entities
                score += 0.1
        
        # Check importance score alignment
        if insight.importance_score >= 7 and insight.type in [
            InsightType.WARNING, InsightType.OPPORTUNITY
        ]:
            score += 0.1  # Important warnings/opportunities are consistent
        
        return min(score, 1.0)
    
    def _calculate_text_similarity(self, text1: str, text2: str) -> float:
        """
        Calculate simple text similarity (Jaccard similarity)
        
        Args:
            text1: First text
            text2: Second text
            
        Returns:
            Similarity score (0-1)
        """
        # Simple word-based similarity
        words1 = set(text1.lower().split())
        words2 = set(text2.lower().split())
        
        if not words1 or not words2:
            return 0.0
        
        intersection = words1.intersection(words2)
        union = words1.union(words2)
        
        return len(intersection) / len(union) if union else 0.0
    
    async def score_with_llm(
        self,
        insight: Insight,
        evidence: List[str],
        source_quality: str,
        num_sources: int
    ) -> Dict[str, Any]:
        """
        Use LLM for advanced confidence scoring
        
        Args:
            insight: Insight to score
            evidence: Evidence texts
            source_quality: Description of source quality
            num_sources: Number of corroborating sources
            
        Returns:
            Detailed confidence assessment
        """
        if not self.llm_provider:
            return {}
        
        prompt = self.prompts.get_prompt(
            "score_confidence",
            insight=insight.content,
            evidence="\n".join(evidence[:3]),  # Limit evidence
            source_quality=source_quality,
            num_sources=str(num_sources)
        )
        
        request = LLMRequest(
            prompt=prompt,
            temperature=0.2,
            max_tokens=300
        )
        
        response = await self.llm_provider.complete(request)
        
        try:
            return json.loads(response.text)
        except json.JSONDecodeError:
            logger.error(f"Failed to parse LLM confidence score: {response.text[:200]}")
            return {}
    
    async def batch_score_insights(
        self,
        insights: List[Insight],
        source_metadata: Optional[Dict[str, Dict[str, Any]]] = None
    ) -> List[Insight]:
        """
        Score multiple insights with corroboration check
        
        Args:
            insights: List of insights to score
            source_metadata: Metadata keyed by source_id
            
        Returns:
            List of scored insights
        """
        scored_insights = []
        
        for insight in insights:
            # Get metadata for this insight's sources
            metadata = None
            if source_metadata and insight.source_ids:
                metadata = source_metadata.get(insight.source_ids[0])
            
            # Score with corroboration check
            scored = await self.score_insight(
                insight,
                all_insights=insights,
                source_metadata=metadata
            )
            scored_insights.append(scored)
        
        return scored_insights
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get scoring metrics"""
        return {
            "total_scored": self.total_scored,
            "avg_confidence": round(self.avg_confidence, 3),
            "confidence_distribution": dict(self.confidence_distribution),
            "high_confidence_rate": (
                self.confidence_distribution.get("high", 0) / 
                max(self.total_scored, 1)
            ),
            "low_confidence_rate": (
                self.confidence_distribution.get("low", 0) / 
                max(self.total_scored, 1)
            )
        }