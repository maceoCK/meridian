"""Insight extraction service for analyzing content and extracting insights."""

import re
import json
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime
import hashlib
from dataclasses import dataclass

from app.services.llm import LLMProvider as LLMService, LLMConfig


@dataclass
class ExtractedInsight:
    """Represents an extracted insight."""
    content: str
    type: str  # trend, finding, anomaly, prediction, concern
    confidence_score: float
    importance_score: int  # 1-10
    source_snippets: List[str]
    entities: List[str]
    keywords: List[str]
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "content": self.content,
            "type": self.type,
            "confidence_score": self.confidence_score,
            "importance_score": self.importance_score,
            "source_snippets": self.source_snippets,
            "entities": self.entities,
            "keywords": self.keywords
        }


class InsightExtractor:
    """Service for extracting insights from content."""
    
    INSIGHT_TYPES = ["trend", "finding", "anomaly", "prediction", "concern"]
    
    def __init__(self, llm_service: LLMService):
        """Initialize the insight extractor.
        
        Args:
            llm_service: LLM service for analysis
        """
        self.llm = llm_service
    
    async def extract_insights(
        self,
        content: str,
        context: Optional[str] = None,
        max_insights: int = 10
    ) -> List[ExtractedInsight]:
        """Extract insights from content.
        
        Args:
            content: Content to analyze
            context: Additional context or user prompt
            max_insights: Maximum number of insights to extract
            
        Returns:
            List of extracted insights
        """
        prompt = self._build_extraction_prompt(content, context, max_insights)
        
        try:
            response = await self.llm.generate(prompt)
            insights = self._parse_insights(response)
            
            # Enhance insights with entity extraction
            for insight in insights:
                insight.entities = self._extract_entities(insight.content)
                insight.keywords = self._extract_keywords(insight.content)
            
            return insights
            
        except Exception as e:
            print(f"Error extracting insights: {e}")
            return []
    
    def _build_extraction_prompt(
        self,
        content: str,
        context: Optional[str],
        max_insights: int
    ) -> str:
        """Build the prompt for insight extraction."""
        
        context_str = f"\nUser Context: {context}" if context else ""
        
        return f"""Analyze the following content and extract up to {max_insights} key insights.
{context_str}

Content to analyze:
{content[:8000]}  # Truncate to avoid token limits

Extract insights in the following JSON format:
{{
    "insights": [
        {{
            "content": "Clear, actionable insight statement",
            "type": "trend|finding|anomaly|prediction|concern",
            "confidence_score": 0.0-1.0,
            "importance_score": 1-10,
            "source_snippets": ["relevant quote 1", "relevant quote 2"]
        }}
    ]
}}

Focus on:
1. Significant trends or patterns
2. Notable findings or discoveries
3. Unusual anomalies or outliers
4. Future predictions or forecasts
5. Important concerns or risks

Ensure insights are:
- Specific and actionable
- Supported by evidence from the content
- Ranked by importance
- Diverse in type and perspective"""
    
    def _parse_insights(self, response: str) -> List[ExtractedInsight]:
        """Parse insights from LLM response."""
        insights = []
        
        try:
            # Try to parse as JSON first
            data = json.loads(response)
            if "insights" in data:
                for item in data["insights"]:
                    insight = ExtractedInsight(
                        content=item.get("content", ""),
                        type=item.get("type", "finding"),
                        confidence_score=float(item.get("confidence_score", 0.5)),
                        importance_score=int(item.get("importance_score", 5)),
                        source_snippets=item.get("source_snippets", []),
                        entities=[],  # Will be extracted separately
                        keywords=[]   # Will be extracted separately
                    )
                    insights.append(insight)
        except json.JSONDecodeError:
            # Fallback to text parsing if JSON fails
            insights = self._parse_text_insights(response)
        
        return insights
    
    def _parse_text_insights(self, text: str) -> List[ExtractedInsight]:
        """Fallback text parsing for insights."""
        insights = []
        
        # Simple pattern matching for bullet points or numbered items
        patterns = [
            r'[-•*]\s*(.*?)(?=\n[-•*]|\n\n|\Z)',
            r'\d+\.\s*(.*?)(?=\n\d+\.|\n\n|\Z)'
        ]
        
        for pattern in patterns:
            matches = re.findall(pattern, text, re.DOTALL)
            for match in matches[:5]:  # Limit to 5 insights
                insight = ExtractedInsight(
                    content=match.strip(),
                    type="finding",
                    confidence_score=0.7,
                    importance_score=5,
                    source_snippets=[],
                    entities=[],
                    keywords=[]
                )
                insights.append(insight)
        
        return insights
    
    def _extract_entities(self, text: str) -> List[str]:
        """Extract named entities from text.
        
        Simple regex-based extraction for:
        - Capitalized words (proper nouns)
        - Acronyms
        - Numbers with units
        """
        entities = set()
        
        # Capitalized words (2+ consecutive)
        cap_pattern = r'\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)+\b'
        entities.update(re.findall(cap_pattern, text))
        
        # Acronyms
        acronym_pattern = r'\b[A-Z]{2,}\b'
        entities.update(re.findall(acronym_pattern, text))
        
        # Percentages and numbers with units
        number_pattern = r'\b\d+(?:\.\d+)?%|\$\d+(?:,\d{3})*(?:\.\d+)?[BMK]?\b'
        entities.update(re.findall(number_pattern, text))
        
        return list(entities)[:10]  # Limit to 10 entities
    
    def _extract_keywords(self, text: str) -> List[str]:
        """Extract keywords from text."""
        # Common stop words to exclude
        stop_words = {
            'the', 'is', 'at', 'which', 'on', 'a', 'an', 'as', 'are',
            'was', 'were', 'to', 'of', 'for', 'with', 'in', 'by', 'from'
        }
        
        # Extract words
        words = re.findall(r'\b[a-z]+\b', text.lower())
        
        # Count frequency
        word_freq = {}
        for word in words:
            if word not in stop_words and len(word) > 3:
                word_freq[word] = word_freq.get(word, 0) + 1
        
        # Get top keywords
        keywords = sorted(word_freq.items(), key=lambda x: x[1], reverse=True)
        return [word for word, _ in keywords[:8]]  # Top 8 keywords


class ConfidenceScorer:
    """Service for calculating confidence scores for insights."""
    
    def calculate_confidence(
        self,
        insight: ExtractedInsight,
        source_quality: float = 0.8,
        corroboration_count: int = 1
    ) -> float:
        """Calculate confidence score for an insight.
        
        Args:
            insight: The insight to score
            source_quality: Quality score of the source (0-1)
            corroboration_count: Number of sources supporting this insight
            
        Returns:
            Confidence score between 0 and 1
        """
        base_score = insight.confidence_score
        
        # Adjust based on evidence
        evidence_factor = min(1.0, len(insight.source_snippets) * 0.2)
        
        # Adjust based on source quality
        quality_factor = source_quality
        
        # Adjust based on corroboration
        corroboration_factor = min(1.0, 0.5 + (corroboration_count * 0.1))
        
        # Calculate final score
        confidence = (
            base_score * 0.4 +
            evidence_factor * 0.2 +
            quality_factor * 0.2 +
            corroboration_factor * 0.2
        )
        
        return min(1.0, max(0.0, confidence))


class InsightAggregator:
    """Service for aggregating and deduplicating insights."""
    
    def __init__(self, similarity_threshold: float = 0.8):
        """Initialize the aggregator.
        
        Args:
            similarity_threshold: Threshold for considering insights similar
        """
        self.similarity_threshold = similarity_threshold
    
    def aggregate_insights(
        self,
        insights: List[ExtractedInsight]
    ) -> List[ExtractedInsight]:
        """Aggregate and deduplicate insights.
        
        Args:
            insights: List of insights to aggregate
            
        Returns:
            Aggregated list of unique insights
        """
        if not insights:
            return []
        
        # Group similar insights
        groups = []
        for insight in insights:
            added = False
            for group in groups:
                if self._are_similar(insight, group[0]):
                    group.append(insight)
                    added = True
                    break
            
            if not added:
                groups.append([insight])
        
        # Merge each group into a single insight
        aggregated = []
        for group in groups:
            merged = self._merge_insights(group)
            aggregated.append(merged)
        
        # Sort by importance
        aggregated.sort(key=lambda x: x.importance_score, reverse=True)
        
        return aggregated
    
    def _are_similar(
        self,
        insight1: ExtractedInsight,
        insight2: ExtractedInsight
    ) -> bool:
        """Check if two insights are similar."""
        # Simple text similarity based on common words
        words1 = set(insight1.content.lower().split())
        words2 = set(insight2.content.lower().split())
        
        if not words1 or not words2:
            return False
        
        intersection = words1.intersection(words2)
        union = words1.union(words2)
        
        jaccard = len(intersection) / len(union)
        return jaccard >= self.similarity_threshold
    
    def _merge_insights(
        self,
        group: List[ExtractedInsight]
    ) -> ExtractedInsight:
        """Merge a group of similar insights."""
        if len(group) == 1:
            return group[0]
        
        # Use the highest quality insight as base
        base = max(group, key=lambda x: x.confidence_score * x.importance_score)
        
        # Merge evidence and entities
        all_snippets = []
        all_entities = set()
        all_keywords = set()
        
        for insight in group:
            all_snippets.extend(insight.source_snippets)
            all_entities.update(insight.entities)
            all_keywords.update(insight.keywords)
        
        # Update base insight
        base.source_snippets = list(set(all_snippets))[:5]  # Unique, max 5
        base.entities = list(all_entities)[:10]  # Max 10 entities
        base.keywords = list(all_keywords)[:8]   # Max 8 keywords
        
        # Boost confidence based on corroboration
        base.confidence_score = min(1.0, base.confidence_score + (len(group) - 1) * 0.05)
        
        return base


class EntityRecognizer:
    """Service for recognizing and classifying entities."""
    
    ENTITY_TYPES = {
        "PERSON": r'\b[A-Z][a-z]+\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?\b',
        "ORGANIZATION": r'\b(?:Inc|Corp|LLC|Ltd|Company|Corporation|Group|Institute|University)\b',
        "LOCATION": r'\b(?:Street|St|Avenue|Ave|Road|Rd|City|State|Country)\b',
        "DATE": r'\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b|\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2},?\s+\d{4}\b',
        "MONEY": r'\$\d+(?:,\d{3})*(?:\.\d+)?[BMK]?\b',
        "PERCENTAGE": r'\b\d+(?:\.\d+)?%\b',
        "PRODUCT": r'\b[A-Z][a-zA-Z]+\s+(?:v|V)\d+(?:\.\d+)*\b'
    }
    
    def recognize_entities(
        self,
        text: str
    ) -> Dict[str, List[str]]:
        """Recognize named entities in text.
        
        Args:
            text: Text to analyze
            
        Returns:
            Dictionary of entity types to entity lists
        """
        entities = {}
        
        for entity_type, pattern in self.ENTITY_TYPES.items():
            matches = re.findall(pattern, text)
            if matches:
                entities[entity_type] = list(set(matches))[:5]  # Max 5 per type
        
        return entities
    
    def extract_relationships(
        self,
        text: str,
        entities: Dict[str, List[str]]
    ) -> List[Tuple[str, str, str]]:
        """Extract relationships between entities.
        
        Args:
            text: Text containing entities
            entities: Previously identified entities
            
        Returns:
            List of (entity1, relationship, entity2) tuples
        """
        relationships = []
        
        # Simple pattern-based relationship extraction
        patterns = [
            (r'(\w+)\s+acquired\s+(\w+)', 'acquired'),
            (r'(\w+)\s+partnered with\s+(\w+)', 'partnered'),
            (r'(\w+)\s+launched\s+(\w+)', 'launched'),
            (r'(\w+)\s+invested in\s+(\w+)', 'invested'),
            (r'(\w+)\s+announced\s+(\w+)', 'announced')
        ]
        
        for pattern, rel_type in patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                relationships.append((match[0], rel_type, match[1]))
        
        return relationships[:10]  # Limit to 10 relationships