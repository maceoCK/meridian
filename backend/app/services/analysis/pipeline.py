"""
Integrated analysis pipeline orchestrating all Epic 3 components
"""

import logging
from typing import List, Dict, Any, Optional
from datetime import datetime
import asyncio

from ..llm import LLMProvider, LLMConfig
from ..llm.providers.openrouter import OpenRouterProvider
from .insight_extractor import InsightExtractor
from .confidence_scorer import ConfidenceScorer
from .entity_recognizer import EntityRecognizer
from .aggregator import InsightAggregator
from .models import Insight, AnalysisResult

logger = logging.getLogger(__name__)


class AnalysisPipeline:
    """Main orchestrator for the complete analysis pipeline"""
    
    def __init__(
        self,
        llm_config: Optional[LLMConfig] = None,
        llm_provider: Optional[LLMProvider] = None,
        use_spacy: bool = True,
        use_embeddings: bool = True,
        confidence_threshold: float = 0.3,
        similarity_threshold: float = 0.75
    ):
        """
        Initialize analysis pipeline
        
        Args:
            llm_config: Configuration for LLM provider
            llm_provider: Pre-configured LLM provider instance
            use_spacy: Whether to use spaCy for NER
            use_embeddings: Whether to use embeddings for deduplication
            confidence_threshold: Minimum confidence score for insights
            similarity_threshold: Threshold for insight similarity
        """
        # Setup LLM provider
        self.llm_provider = llm_provider
        if not self.llm_provider and llm_config:
            self.llm_provider = OpenRouterProvider(llm_config)
        elif not self.llm_provider:
            raise ValueError("Either llm_provider or llm_config must be provided")
        
        # Initialize pipeline components
        self.insight_extractor = InsightExtractor(
            llm_provider=self.llm_provider,
            min_importance_score=5
        )
        
        self.confidence_scorer = ConfidenceScorer(
            llm_provider=self.llm_provider,
            min_confidence_threshold=confidence_threshold
        )
        
        self.entity_recognizer = EntityRecognizer(
            llm_provider=self.llm_provider,
            use_spacy=use_spacy
        )
        
        self.aggregator = InsightAggregator(
            similarity_threshold=similarity_threshold,
            use_embeddings=use_embeddings
        )
        
        # Pipeline metrics
        self.total_analyses = 0
        self.total_sources = 0
        self.total_insights_generated = 0
        self.total_insights_final = 0
        self.total_cost = 0.0
        self.total_time = 0.0
    
    async def analyze(
        self,
        contents: List[Dict[str, Any]],
        merge_similar: bool = True,
        cluster_insights: bool = True,
        extract_entities: bool = True,
        calculate_confidence: bool = True
    ) -> AnalysisResult:
        """
        Run complete analysis pipeline on multiple content sources
        
        Args:
            contents: List of content dictionaries with 'text', 'url', 'source_id', 'metadata'
            merge_similar: Whether to merge similar insights
            cluster_insights: Whether to cluster insights
            extract_entities: Whether to extract entities
            calculate_confidence: Whether to calculate confidence scores
            
        Returns:
            AnalysisResult with all insights and metadata
        """
        start_time = datetime.now()
        all_insights = []
        source_metadata = {}
        
        logger.info(f"Starting analysis pipeline for {len(contents)} sources")
        
        # Phase 1: Extract insights from each source
        logger.info("Phase 1: Extracting insights from sources...")
        extraction_tasks = []
        
        for content_data in contents:
            task = self._extract_from_source(content_data)
            extraction_tasks.append(task)
        
        # Run extractions in parallel
        extracted_results = await asyncio.gather(*extraction_tasks, return_exceptions=True)
        
        # Collect successful extractions
        for i, result in enumerate(extracted_results):
            if isinstance(result, Exception):
                logger.error(f"Failed to extract from source {i}: {result}")
            else:
                insights, metadata = result
                all_insights.extend(insights)
                if metadata:
                    source_metadata.update(metadata)
        
        logger.info(f"Extracted {len(all_insights)} total insights")
        self.total_insights_generated += len(all_insights)
        
        if not all_insights:
            logger.warning("No insights extracted from any source")
            return self._create_empty_result()
        
        # Phase 2: Extract entities
        if extract_entities:
            logger.info("Phase 2: Extracting entities from insights...")
            all_insights = await self.entity_recognizer.enhance_insights_with_entities(
                all_insights
            )
            
            # Also extract entity relationships
            all_entities = []
            for insight in all_insights:
                all_entities.extend(insight.entities)
            
            entity_stats = self.entity_recognizer.get_entity_statistics(all_entities)
            logger.info(f"Found {entity_stats['total_entities']} entities")
        
        # Phase 3: Calculate confidence scores
        if calculate_confidence:
            logger.info("Phase 3: Calculating confidence scores...")
            all_insights = await self.confidence_scorer.batch_score_insights(
                all_insights,
                source_metadata
            )
            
            # Filter low confidence insights
            high_confidence = [
                i for i in all_insights 
                if i.confidence_score >= self.confidence_scorer.min_confidence_threshold
            ]
            logger.info(
                f"Kept {len(high_confidence)}/{len(all_insights)} insights "
                f"above confidence threshold"
            )
            all_insights = high_confidence
        
        # Phase 4: Aggregate and deduplicate
        logger.info("Phase 4: Aggregating and deduplicating insights...")
        aggregated_insights = await self.aggregator.aggregate_insights(
            all_insights,
            merge_similar=merge_similar,
            cluster_insights=cluster_insights
        )
        
        logger.info(f"Aggregated to {len(aggregated_insights)} final insights")
        self.total_insights_final += len(aggregated_insights)
        
        # Phase 5: Identify patterns and themes
        logger.info("Phase 5: Identifying patterns and themes...")
        cross_source_patterns = self.aggregator.find_cross_source_patterns(
            aggregated_insights
        )
        
        key_themes = self.aggregator.identify_key_themes(
            aggregated_insights,
            top_n=5
        )
        
        topic_distribution = self.aggregator.calculate_topic_distribution(
            aggregated_insights
        )
        
        # Phase 6: Generate summary
        logger.info("Phase 6: Generating executive summary...")
        summary = await self.insight_extractor.summarize_insights(
            aggregated_insights[:20]  # Top 20 insights
        )
        
        # Calculate pipeline metrics
        end_time = datetime.now()
        elapsed_time = (end_time - start_time).total_seconds()
        self.total_time += elapsed_time
        self.total_analyses += 1
        self.total_sources += len(contents)
        
        # Get component metrics
        extractor_metrics = self.insight_extractor.get_metrics()
        scorer_metrics = self.confidence_scorer.get_metrics()
        recognizer_metrics = self.entity_recognizer.get_metrics()
        aggregator_metrics = self.aggregator.get_metrics()
        
        # Update total cost
        self.total_cost = extractor_metrics.get("total_cost", 0)
        
        # Create result
        result = AnalysisResult(
            insights=aggregated_insights,
            summary=summary,
            total_sources=len(contents),
            total_insights_extracted=len(all_insights),
            total_insights_final=len(aggregated_insights),
            cross_source_patterns=cross_source_patterns,
            key_themes=[
                {"theme": theme, "insight_count": len(insights)}
                for theme, insights in key_themes
            ],
            topic_distribution=topic_distribution,
            processing_time=elapsed_time,
            total_cost=self.total_cost,
            metadata={
                "pipeline_version": "1.0.0",
                "timestamp": datetime.now().isoformat(),
                "components": {
                    "extractor": extractor_metrics,
                    "scorer": scorer_metrics,
                    "recognizer": recognizer_metrics,
                    "aggregator": aggregator_metrics
                },
                "configuration": {
                    "merge_similar": merge_similar,
                    "cluster_insights": cluster_insights,
                    "extract_entities": extract_entities,
                    "calculate_confidence": calculate_confidence,
                    "confidence_threshold": self.confidence_scorer.min_confidence_threshold,
                    "similarity_threshold": self.aggregator.similarity_threshold
                }
            }
        )
        
        logger.info(
            f"Analysis complete: {len(aggregated_insights)} insights, "
            f"{len(key_themes)} themes, ${self.total_cost:.4f} cost, "
            f"{elapsed_time:.1f}s processing time"
        )
        
        return result
    
    async def _extract_from_source(
        self,
        content_data: Dict[str, Any]
    ) -> tuple[List[Insight], Dict[str, Any]]:
        """
        Extract insights from a single source
        
        Args:
            content_data: Dictionary with content information
            
        Returns:
            Tuple of (insights, metadata)
        """
        try:
            text = content_data.get("text", "")
            url = content_data.get("url", "")
            source_id = content_data.get("source_id", url)
            metadata = content_data.get("metadata", {})
            
            if not text:
                logger.warning(f"Empty text for source {source_id}")
                return [], {}
            
            # Extract insights
            insights = await self.insight_extractor.extract_insights(
                content=text,
                source_id=source_id,
                source_url=url,
                metadata=metadata
            )
            
            # Return insights and source metadata
            source_meta = {
                source_id: {
                    "url": url,
                    "extracted_at": datetime.now().isoformat(),
                    "insight_count": len(insights),
                    **metadata
                }
            }
            
            return insights, source_meta
            
        except Exception as e:
            logger.error(f"Error extracting from source: {e}")
            return [], {}
    
    def _create_empty_result(self) -> AnalysisResult:
        """Create an empty analysis result"""
        return AnalysisResult(
            insights=[],
            summary="No insights were extracted from the provided content.",
            total_sources=0,
            total_insights_extracted=0,
            total_insights_final=0,
            cross_source_patterns={},
            key_themes=[],
            topic_distribution={},
            processing_time=0.0,
            total_cost=0.0,
            metadata={
                "pipeline_version": "1.0.0",
                "timestamp": datetime.now().isoformat(),
                "error": "No insights extracted"
            }
        )
    
    async def analyze_single(
        self,
        text: str,
        source_url: str = "",
        source_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> AnalysisResult:
        """
        Convenience method to analyze a single piece of content
        
        Args:
            text: Content text to analyze
            source_url: URL of the content source
            source_id: Optional source identifier
            metadata: Optional metadata
            
        Returns:
            AnalysisResult
        """
        content_data = {
            "text": text,
            "url": source_url,
            "source_id": source_id or source_url,
            "metadata": metadata or {}
        }
        
        return await self.analyze([content_data])
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get pipeline metrics"""
        return {
            "total_analyses": self.total_analyses,
            "total_sources": self.total_sources,
            "total_insights_generated": self.total_insights_generated,
            "total_insights_final": self.total_insights_final,
            "insight_reduction_rate": 1 - (
                self.total_insights_final / max(self.total_insights_generated, 1)
            ),
            "avg_insights_per_source": (
                self.total_insights_final / max(self.total_sources, 1)
            ),
            "total_cost": round(self.total_cost, 4),
            "avg_cost_per_analysis": round(
                self.total_cost / max(self.total_analyses, 1), 4
            ),
            "total_processing_time": round(self.total_time, 1),
            "avg_processing_time": round(
                self.total_time / max(self.total_analyses, 1), 1
            )
        }
    
    async def close(self):
        """Clean up resources"""
        if self.llm_provider:
            await self.llm_provider.close()