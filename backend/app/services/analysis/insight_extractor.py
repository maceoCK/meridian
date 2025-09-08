"""
Insight extraction service using LLM
"""

import json
import logging
import asyncio
from typing import List, Dict, Any, Optional
from datetime import datetime
from uuid import uuid4

from ..llm import LLMProvider, LLMRequest, LLMConfig
from ..llm.providers.openrouter import OpenRouterProvider
from ..llm.prompts import InsightExtractionPrompts
from .models import (
    Insight, InsightType, Evidence, Entity, 
    ConfidenceLevel, ConfidenceFactors
)

logger = logging.getLogger(__name__)


class InsightExtractor:
    """Extract insights from cleaned content using LLM"""
    
    def __init__(
        self,
        llm_provider: Optional[LLMProvider] = None,
        llm_config: Optional[LLMConfig] = None,
        max_content_length: int = 4000,
        min_importance_score: int = 5
    ):
        """
        Initialize insight extractor
        
        Args:
            llm_provider: LLM provider instance
            llm_config: LLM configuration if provider not given
            max_content_length: Maximum content length to process
            min_importance_score: Minimum importance score for insights
        """
        self.llm_provider = llm_provider
        if not self.llm_provider and llm_config:
            self.llm_provider = OpenRouterProvider(llm_config)
        
        self.prompts = InsightExtractionPrompts()
        self.max_content_length = max_content_length
        self.min_importance_score = min_importance_score
        
        # Metrics
        self.total_extractions = 0
        self.total_insights = 0
        self.total_cost = 0.0
        self.errors = 0
    
    async def extract_insights(
        self,
        content: str,
        source_id: str,
        source_url: str,
        metadata: Dict[str, Any] = None
    ) -> List[Insight]:
        """
        Extract insights from content
        
        Args:
            content: Cleaned content text
            source_id: Source identifier
            source_url: Source URL
            metadata: Additional metadata
            
        Returns:
            List of extracted insights
        """
        if not content or len(content.strip()) < 50:
            logger.warning(f"Content too short for extraction: {len(content)} chars")
            return []
        
        # Truncate content if too long
        if len(content) > self.max_content_length:
            content = content[:self.max_content_length]
            logger.info(f"Truncated content to {self.max_content_length} chars")
        
        try:
            # Get extraction prompt
            prompt = self.prompts.get_prompt("extract_insights", content=content)
            
            # Make LLM request
            request = LLMRequest(
                prompt=prompt,
                temperature=0.3,  # Lower for structured output
                max_tokens=1500
            )
            
            response = await self.llm_provider.complete(request)
            self.total_extractions += 1
            self.total_cost += response.cost
            
            # Parse JSON response
            try:
                insights_data = json.loads(response.text)
                if not isinstance(insights_data, list):
                    insights_data = [insights_data]
            except json.JSONDecodeError:
                logger.error(f"Failed to parse LLM response as JSON: {response.text[:200]}")
                self.errors += 1
                return []
            
            # Convert to Insight objects
            insights = []
            for data in insights_data:
                insight = await self._create_insight(
                    data, 
                    source_id, 
                    source_url,
                    content,
                    metadata
                )
                if insight and insight.importance_score >= self.min_importance_score:
                    insights.append(insight)
                    self.total_insights += 1
            
            logger.info(f"Extracted {len(insights)} insights from {source_url}")
            return insights
            
        except Exception as e:
            logger.error(f"Error extracting insights: {e}")
            self.errors += 1
            return []
    
    async def _create_insight(
        self,
        data: Dict[str, Any],
        source_id: str,
        source_url: str,
        full_content: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Optional[Insight]:
        """Create Insight object from extracted data"""
        try:
            # Parse insight type
            type_str = data.get("type", "fact").lower()
            insight_type = InsightType.FACT  # Default
            for itype in InsightType:
                if itype.value == type_str:
                    insight_type = itype
                    break
            
            # Parse confidence level
            confidence_str = data.get("confidence", "medium").lower()
            confidence_level = ConfidenceLevel.MEDIUM  # Default
            for clevel in ConfidenceLevel:
                if clevel.value == confidence_str:
                    confidence_level = clevel
                    break
            
            # Create evidence
            evidence_text = data.get("evidence", "")
            evidence = []
            if evidence_text:
                # Find evidence position in content
                start_pos = full_content.find(evidence_text[:50])
                end_pos = start_pos + len(evidence_text) if start_pos != -1 else -1
                
                evidence.append(Evidence(
                    text=evidence_text,
                    source_id=source_id,
                    source_url=source_url,
                    start_char=max(0, start_pos),
                    end_char=end_pos,
                    strength=0.8 if confidence_level == ConfidenceLevel.HIGH else 0.5,
                    metadata=metadata or {}
                ))
            
            # Parse entities
            entities = []
            for entity_name in data.get("entities", []):
                if entity_name:
                    entities.append(Entity(
                        text=entity_name,
                        type="unknown",  # Will be classified by entity recognizer
                        canonical_name=entity_name
                    ))
            
            # Initial confidence factors (will be refined by confidence scorer)
            confidence_factors = ConfidenceFactors(
                evidence_strength=0.7 if evidence else 0.3,
                source_credibility=0.5,  # Will be updated
                corroboration=0.0,  # Will be updated
                recency=0.8,  # Assuming recent
                consistency=0.5  # Will be updated
            )
            
            # Calculate initial confidence score
            initial_confidence = confidence_factors.calculate_weighted_score()
            
            # Create insight
            insight = Insight(
                id=str(uuid4()),
                content=data.get("insight", ""),
                type=insight_type,
                confidence_score=initial_confidence,
                confidence_level=confidence_level,
                confidence_factors=confidence_factors,
                evidence=evidence,
                entities=entities,
                source_ids=[source_id],
                importance_score=data.get("importance", 5),
                tags=[],
                metadata=metadata or {},
                created_at=datetime.now()
            )
            
            return insight
            
        except Exception as e:
            logger.error(f"Error creating insight: {e}")
            return None
    
    async def extract_claims(
        self,
        text: str
    ) -> List[Dict[str, Any]]:
        """
        Extract and classify claims from text
        
        Args:
            text: Text to analyze
            
        Returns:
            List of claims with classification
        """
        prompt = self.prompts.get_prompt("identify_claims", text=text[:2000])
        
        request = LLMRequest(
            prompt=prompt,
            temperature=0.2,
            max_tokens=800
        )
        
        response = await self.llm_provider.complete(request)
        self.total_cost += response.cost
        
        try:
            claims = json.loads(response.text)
            return claims if isinstance(claims, list) else [claims]
        except json.JSONDecodeError:
            logger.error(f"Failed to parse claims: {response.text[:200]}")
            return []
    
    async def extract_evidence_for_insight(
        self,
        insight_text: str,
        content: str,
        source_id: str,
        source_url: str
    ) -> List[Evidence]:
        """
        Extract supporting evidence for a specific insight
        
        Args:
            insight_text: The insight to find evidence for
            content: Content to search in
            source_id: Source identifier
            source_url: Source URL
            
        Returns:
            List of evidence objects
        """
        prompt = self.prompts.get_prompt(
            "extract_evidence",
            insight=insight_text,
            content=content[:2000]
        )
        
        request = LLMRequest(
            prompt=prompt,
            temperature=0.2,
            max_tokens=500
        )
        
        response = await self.llm_provider.complete(request)
        self.total_cost += response.cost
        
        try:
            evidence_data = json.loads(response.text)
            evidence_list = []
            
            # Process direct quotes
            for quote in evidence_data.get("direct_quotes", []):
                if quote:
                    start_pos = content.find(quote[:50])
                    end_pos = start_pos + len(quote) if start_pos != -1 else -1
                    
                    evidence_list.append(Evidence(
                        text=quote,
                        source_id=source_id,
                        source_url=source_url,
                        start_char=max(0, start_pos),
                        end_char=end_pos,
                        strength=0.9,  # Direct quotes have high strength
                        metadata={"type": "direct_quote"}
                    ))
            
            # Process statistics
            for stat in evidence_data.get("statistics", []):
                if stat:
                    evidence_list.append(Evidence(
                        text=stat,
                        source_id=source_id,
                        source_url=source_url,
                        start_char=0,
                        end_char=0,
                        strength=0.8,  # Statistics have good strength
                        metadata={"type": "statistic"}
                    ))
            
            return evidence_list
            
        except Exception as e:
            logger.error(f"Error extracting evidence: {e}")
            return []
    
    async def classify_insight_type(
        self,
        insight_text: str
    ) -> InsightType:
        """
        Classify an insight into a specific type
        
        Args:
            insight_text: The insight to classify
            
        Returns:
            InsightType enum value
        """
        prompt = self.prompts.get_prompt(
            "classify_insight_type",
            insight=insight_text
        )
        
        request = LLMRequest(
            prompt=prompt,
            temperature=0.1,
            max_tokens=20
        )
        
        response = await self.llm_provider.complete(request)
        self.total_cost += response.cost
        
        type_str = response.text.strip().lower()
        
        # Map to InsightType enum
        for itype in InsightType:
            if itype.value == type_str:
                return itype
        
        return InsightType.FACT  # Default
    
    async def summarize_insights(
        self,
        insights: List[Insight]
    ) -> str:
        """
        Create an executive summary of insights
        
        Args:
            insights: List of insights to summarize
            
        Returns:
            Summary text
        """
        if not insights:
            return "No insights to summarize."
        
        # Prepare insights text
        insights_text = "\n".join([
            f"- {i.content} (Type: {i.type.value}, Confidence: {i.confidence_level.value})"
            for i in insights[:20]  # Limit to 20 insights
        ])
        
        prompt = self.prompts.get_prompt(
            "summarize_insights",
            insights=insights_text
        )
        
        request = LLMRequest(
            prompt=prompt,
            temperature=0.5,
            max_tokens=500
        )
        
        response = await self.llm_provider.complete(request)
        self.total_cost += response.cost
        
        return response.text
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get extraction metrics"""
        return {
            "total_extractions": self.total_extractions,
            "total_insights": self.total_insights,
            "avg_insights_per_extraction": (
                self.total_insights / max(self.total_extractions, 1)
            ),
            "total_cost": round(self.total_cost, 4),
            "errors": self.errors,
            "error_rate": self.errors / max(self.total_extractions, 1)
        }
    
    async def close(self):
        """Close LLM provider connection"""
        if self.llm_provider:
            await self.llm_provider.close()