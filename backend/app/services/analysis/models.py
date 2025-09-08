"""
Data models for analysis service
"""

from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from datetime import datetime
from enum import Enum


class InsightType(str, Enum):
    """Types of insights"""
    TREND = "trend"
    COMPARISON = "comparison"
    RECOMMENDATION = "recommendation"
    WARNING = "warning"
    OPPORTUNITY = "opportunity"
    FACT = "fact"
    PREDICTION = "prediction"


class ConfidenceLevel(str, Enum):
    """Confidence levels"""
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


@dataclass
class Entity:
    """Named entity extracted from text"""
    text: str
    type: str  # company, product, person, technology, location
    canonical_name: Optional[str] = None
    aliases: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Evidence:
    """Evidence supporting an insight"""
    text: str
    source_id: str
    source_url: str
    start_char: int
    end_char: int
    strength: float  # 0-1
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ConfidenceFactors:
    """Factors contributing to confidence score"""
    evidence_strength: float  # 0-1
    source_credibility: float  # 0-1
    corroboration: float  # 0-1
    recency: float  # 0-1
    consistency: float  # 0-1
    
    def calculate_weighted_score(self, weights: Dict[str, float] = None) -> float:
        """Calculate weighted confidence score"""
        if weights is None:
            weights = {
                "evidence_strength": 0.25,
                "source_credibility": 0.25,
                "corroboration": 0.20,
                "recency": 0.15,
                "consistency": 0.15
            }
        
        score = (
            self.evidence_strength * weights.get("evidence_strength", 0.25) +
            self.source_credibility * weights.get("source_credibility", 0.25) +
            self.corroboration * weights.get("corroboration", 0.20) +
            self.recency * weights.get("recency", 0.15) +
            self.consistency * weights.get("consistency", 0.15)
        )
        
        return min(max(score, 0.0), 1.0)


@dataclass
class Insight:
    """A single insight extracted from content"""
    id: str
    content: str
    type: InsightType
    confidence_score: float  # 0-1
    confidence_level: ConfidenceLevel
    confidence_factors: ConfidenceFactors
    evidence: List[Evidence]
    entities: List[Entity]
    source_ids: List[str]
    importance_score: int  # 1-10
    tags: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            "id": self.id,
            "content": self.content,
            "type": self.type.value,
            "confidence_score": self.confidence_score,
            "confidence_level": self.confidence_level.value,
            "confidence_factors": {
                "evidence_strength": self.confidence_factors.evidence_strength,
                "source_credibility": self.confidence_factors.source_credibility,
                "corroboration": self.confidence_factors.corroboration,
                "recency": self.confidence_factors.recency,
                "consistency": self.confidence_factors.consistency
            },
            "evidence": [
                {
                    "text": e.text,
                    "source_id": e.source_id,
                    "source_url": e.source_url,
                    "strength": e.strength
                }
                for e in self.evidence
            ],
            "entities": [
                {
                    "text": e.text,
                    "type": e.type,
                    "canonical_name": e.canonical_name
                }
                for e in self.entities
            ],
            "source_ids": self.source_ids,
            "importance_score": self.importance_score,
            "tags": self.tags,
            "metadata": self.metadata,
            "created_at": self.created_at.isoformat()
        }


@dataclass
class InsightCluster:
    """Cluster of similar insights"""
    id: str
    insights: List[Insight]
    representative_insight: Insight
    similarity_threshold: float
    size: int
    
    def merge_insights(self) -> Insight:
        """Merge insights in cluster into a single insight"""
        # Take the best phrasing (usually the representative)
        merged = self.representative_insight
        
        # Combine all evidence
        all_evidence = []
        for insight in self.insights:
            all_evidence.extend(insight.evidence)
        
        # Deduplicate evidence
        seen = set()
        unique_evidence = []
        for e in all_evidence:
            key = (e.source_id, e.start_char, e.end_char)
            if key not in seen:
                seen.add(key)
                unique_evidence.append(e)
        
        merged.evidence = unique_evidence
        
        # Combine all entities
        all_entities = []
        for insight in self.insights:
            all_entities.extend(insight.entities)
        
        # Deduplicate entities
        entity_map = {}
        for e in all_entities:
            if e.canonical_name not in entity_map:
                entity_map[e.canonical_name or e.text] = e
        
        merged.entities = list(entity_map.values())
        
        # Update confidence based on cluster size
        cluster_boost = min(0.1 * (self.size - 1), 0.3)  # Max 30% boost
        merged.confidence_score = min(merged.confidence_score + cluster_boost, 1.0)
        
        # Update confidence level
        if merged.confidence_score >= 0.8:
            merged.confidence_level = ConfidenceLevel.HIGH
        elif merged.confidence_score >= 0.5:
            merged.confidence_level = ConfidenceLevel.MEDIUM
        else:
            merged.confidence_level = ConfidenceLevel.LOW
        
        return merged
    
    def get_combined_insight(self) -> Insight:
        """Get the merged/representative insight for this cluster"""
        if self.size == 1:
            return self.representative_insight
        else:
            return self.merge_insights()


@dataclass
class AnalysisResult:
    """Result of the complete analysis pipeline"""
    insights: List[Insight]
    summary: str
    total_sources: int
    total_insights_extracted: int
    total_insights_final: int
    cross_source_patterns: Dict[str, List[Insight]]
    key_themes: List[Dict[str, Any]]
    topic_distribution: Dict[str, float]
    processing_time: float
    total_cost: float
    metadata: Dict[str, Any] = field(default_factory=dict)