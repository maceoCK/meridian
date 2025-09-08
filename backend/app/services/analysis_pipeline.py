"""Analysis pipeline for processing search results and generating insights."""

from typing import List, Dict, Any, Optional
from datetime import datetime
import asyncio
import json

from app.services.llm import LLMProvider as LLMService, LLMConfig
from app.services.embedding import EmbeddingService
from app.services.insight_extractor import (
    InsightExtractor,
    ConfidenceScorer,
    InsightAggregator,
    EntityRecognizer
)
from app.models.insight import Insight
# Source, Entity, Evidence models would be imported if fully implemented


class AnalysisPipeline:
    """Main pipeline for analyzing content and generating insights."""
    
    def __init__(
        self,
        llm_service: LLMService,
        embedding_service: Optional[EmbeddingService] = None
    ):
        """Initialize the analysis pipeline.
        
        Args:
            llm_service: LLM service for text generation
            embedding_service: Optional embedding service for similarity
        """
        self.llm = llm_service
        self.embedding = embedding_service
        
        # Initialize pipeline components
        self.extractor = InsightExtractor(llm_service)
        self.scorer = ConfidenceScorer()
        self.aggregator = InsightAggregator(similarity_threshold=0.75)
        self.entity_recognizer = EntityRecognizer()
    
    async def analyze(
        self,
        sources: List[Dict[str, Any]],
        prompt: str,
        options: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Analyze sources and generate insights.
        
        Args:
            sources: List of source documents with content
            prompt: User's analysis prompt
            options: Analysis options (extract_entities, cluster_insights, etc.)
            
        Returns:
            Analysis results including insights, summary, and metadata
        """
        options = options or {}
        start_time = datetime.utcnow()
        
        try:
            # Phase 1: Prepare content
            combined_content = self._prepare_content(sources)
            
            # Phase 2: Extract insights
            raw_insights = await self.extractor.extract_insights(
                content=combined_content,
                context=prompt,
                max_insights=options.get("max_insights", 15)
            )
            
            # Phase 3: Calculate confidence scores
            scored_insights = []
            for insight in raw_insights:
                # Calculate confidence based on source quality
                source_quality = self._assess_source_quality(sources)
                confidence = self.scorer.calculate_confidence(
                    insight,
                    source_quality=source_quality,
                    corroboration_count=len(sources)
                )
                insight.confidence_score = confidence
                scored_insights.append(insight)
            
            # Phase 4: Extract entities if requested
            entities = {}
            if options.get("extract_entities", True):
                for insight in scored_insights:
                    insight_entities = self.entity_recognizer.recognize_entities(
                        insight.content
                    )
                    # Merge entities
                    for entity_type, entity_list in insight_entities.items():
                        if entity_type not in entities:
                            entities[entity_type] = set()
                        entities[entity_type].update(entity_list)
                
                # Convert sets to lists
                entities = {k: list(v) for k, v in entities.items()}
            
            # Phase 5: Aggregate and deduplicate
            if options.get("merge_similar", True):
                final_insights = self.aggregator.aggregate_insights(scored_insights)
            else:
                final_insights = scored_insights
            
            # Filter by confidence threshold
            min_confidence = options.get("confidence_threshold", 0.5)
            final_insights = [
                i for i in final_insights 
                if i.confidence_score >= min_confidence
            ]
            
            # Sort by importance and limit
            final_insights.sort(key=lambda x: x.importance_score, reverse=True)
            max_final = options.get("max_final_insights", 10)
            final_insights = final_insights[:max_final]
            
            # Generate summary
            summary = await self._generate_summary(final_insights, prompt)
            
            # Calculate metrics
            end_time = datetime.utcnow()
            processing_time = (end_time - start_time).total_seconds()
            
            # Build results
            results = {
                "insights": [i.to_dict() for i in final_insights],
                "summary": summary,
                "entities": entities,
                "total_sources": len(sources),
                "total_insights_extracted": len(raw_insights),
                "total_insights_final": len(final_insights),
                "analysis_timestamp": end_time.isoformat(),
                "processing_time": processing_time,
                "prompt": prompt,
                "options": options
            }
            
            # Add embeddings if requested
            if self.embedding and options.get("generate_embeddings", False):
                results = await self._add_embeddings(results)
            
            # Estimate cost
            results["total_cost"] = self._estimate_cost(combined_content, summary)
            
            return results
            
        except Exception as e:
            return {
                "error": str(e),
                "insights": [],
                "summary": "Analysis failed",
                "total_sources": len(sources),
                "analysis_timestamp": datetime.utcnow().isoformat()
            }
    
    def _prepare_content(self, sources: List[Dict[str, Any]]) -> str:
        """Prepare and combine content from sources."""
        content_parts = []
        
        for i, source in enumerate(sources, 1):
            content = source.get("content", "")
            url = source.get("url", "Unknown")
            title = source.get("title", "Untitled")
            
            # Truncate very long content
            max_length = 3000
            if len(content) > max_length:
                content = content[:max_length] + "..."
            
            content_parts.append(
                f"Source {i}: {title}\n"
                f"URL: {url}\n"
                f"Content: {content}\n"
                f"{'-' * 50}\n"
            )
        
        return "\n".join(content_parts)
    
    def _assess_source_quality(self, sources: List[Dict[str, Any]]) -> float:
        """Assess the overall quality of sources."""
        if not sources:
            return 0.5
        
        quality_score = 0.0
        
        for source in sources:
            # Check for various quality indicators
            score = 0.5  # Base score
            
            # Has content
            if source.get("content") and len(source["content"]) > 100:
                score += 0.2
            
            # Has title
            if source.get("title"):
                score += 0.1
            
            # Has URL from known domain
            url = source.get("url", "")
            if any(domain in url for domain in [".edu", ".gov", ".org"]):
                score += 0.2
            
            quality_score += score
        
        return min(1.0, quality_score / len(sources))
    
    async def _generate_summary(
        self,
        insights: List,
        prompt: str
    ) -> str:
        """Generate a summary of the insights."""
        if not insights:
            return "No significant insights were extracted from the provided sources."
        
        # Build summary prompt
        insight_texts = [f"- {i.content}" for i in insights[:5]]
        summary_prompt = f"""Based on the user's request: "{prompt}"

Key insights discovered:
{chr(10).join(insight_texts)}

Provide a concise 2-3 sentence summary of the main findings."""
        
        try:
            summary = await self.llm.generate(summary_prompt, max_tokens=200)
            return summary.strip()
        except:
            # Fallback summary
            return f"Analysis identified {len(insights)} key insights related to {prompt}. " \
                   f"The top finding is: {insights[0].content if insights else 'N/A'}"
    
    async def _add_embeddings(self, results: Dict[str, Any]) -> Dict[str, Any]:
        """Add embeddings to insights for similarity search."""
        if not self.embedding:
            return results
        
        for insight in results.get("insights", []):
            try:
                embedding = await self.embedding.generate_embedding(
                    insight.get("content", "")
                )
                insight["embedding"] = embedding
            except:
                pass  # Skip if embedding fails
        
        return results
    
    def _estimate_cost(self, input_text: str, output_text: str) -> float:
        """Estimate the cost of the analysis."""
        # Rough token estimation (1 token ≈ 4 characters)
        input_tokens = len(input_text) / 4
        output_tokens = len(output_text) / 4
        
        # Rough cost estimate (varies by model)
        # Assuming ~$0.01 per 1K input tokens, $0.03 per 1K output tokens
        input_cost = (input_tokens / 1000) * 0.01
        output_cost = (output_tokens / 1000) * 0.03
        
        return round(input_cost + output_cost, 4)