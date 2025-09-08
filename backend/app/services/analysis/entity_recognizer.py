"""
Entity recognition and normalization service
"""

import logging
import json
from typing import List, Dict, Any, Optional, Set, Tuple
from collections import defaultdict
import re

logger = logging.getLogger(__name__)

try:
    import spacy
    from spacy.tokens import Doc
    SPACY_AVAILABLE = True
except ImportError:
    SPACY_AVAILABLE = False
    logger.warning("spaCy not available, using LLM-only entity recognition")

from ..llm import LLMProvider, LLMRequest
from ..llm.prompts import AnalysisPrompts
from .models import Entity, Insight

logger = logging.getLogger(__name__)


class EntityRecognizer:
    """Recognize and normalize entities in text"""
    
    # Entity type mappings
    SPACY_TO_CUSTOM_TYPE = {
        "ORG": "company",
        "PERSON": "person",
        "GPE": "location",  # Geopolitical entity
        "LOC": "location",
        "PRODUCT": "product",
        "MONEY": "monetary",
        "DATE": "date",
        "TIME": "time",
        "PERCENT": "percentage",
        "QUANTITY": "quantity",
        "CARDINAL": "number",
        "FAC": "facility",
        "EVENT": "event",
        "LAW": "law",
        "LANGUAGE": "language",
        "WORK_OF_ART": "work_of_art",
    }
    
    # Common entity aliases and normalizations
    ENTITY_ALIASES = {
        # Companies
        "google": ["alphabet", "google inc", "google llc", "googl"],
        "microsoft": ["msft", "microsoft corp", "microsoft corporation"],
        "apple": ["aapl", "apple inc", "apple computer"],
        "amazon": ["amzn", "amazon.com", "aws", "amazon web services"],
        "meta": ["facebook", "fb", "meta platforms"],
        "openai": ["open ai", "gpt", "chatgpt"],
        "anthropic": ["claude", "anthropic ai"],
        
        # Technologies
        "artificial intelligence": ["ai", "a.i.", "machine intelligence"],
        "machine learning": ["ml", "deep learning", "neural networks"],
        "natural language processing": ["nlp", "language models"],
        "large language model": ["llm", "llms", "language model"],
    }
    
    def __init__(
        self,
        llm_provider: Optional[LLMProvider] = None,
        use_spacy: bool = True,
        spacy_model: str = "en_core_web_sm"
    ):
        """
        Initialize entity recognizer
        
        Args:
            llm_provider: Optional LLM provider for entity extraction
            use_spacy: Whether to use spaCy for NER
            spacy_model: spaCy model to use
        """
        self.llm_provider = llm_provider
        self.prompts = AnalysisPrompts() if llm_provider else None
        
        # Initialize spaCy if available and requested
        self.nlp = None
        if use_spacy and SPACY_AVAILABLE:
            try:
                self.nlp = spacy.load(spacy_model)
                logger.info(f"Loaded spaCy model: {spacy_model}")
            except Exception as e:
                logger.error(f"Failed to load spaCy model: {e}")
                self.nlp = None
        
        # Build reverse alias mapping
        self.alias_to_canonical = {}
        for canonical, aliases in self.ENTITY_ALIASES.items():
            for alias in aliases:
                self.alias_to_canonical[alias.lower()] = canonical
        
        # Metrics
        self.total_processed = 0
        self.total_entities = 0
        self.entity_type_counts = defaultdict(int)
    
    async def extract_entities(
        self,
        text: str,
        use_llm_fallback: bool = True
    ) -> List[Entity]:
        """
        Extract entities from text using spaCy and/or LLM
        
        Args:
            text: Text to extract entities from
            use_llm_fallback: Use LLM if spaCy not available
            
        Returns:
            List of extracted entities
        """
        entities = []
        
        # Try spaCy first
        if self.nlp:
            entities.extend(self._extract_with_spacy(text))
        
        # Use LLM as fallback or enhancement
        if (not entities and use_llm_fallback) or (not self.nlp and self.llm_provider):
            llm_entities = await self._extract_with_llm(text)
            entities.extend(llm_entities)
        
        # Normalize and deduplicate
        entities = self._normalize_entities(entities)
        entities = self._deduplicate_entities(entities)
        
        # Update metrics
        self.total_processed += 1
        self.total_entities += len(entities)
        for entity in entities:
            self.entity_type_counts[entity.type] += 1
        
        return entities
    
    def _extract_with_spacy(self, text: str) -> List[Entity]:
        """Extract entities using spaCy NER"""
        if not self.nlp:
            return []
        
        entities = []
        doc = self.nlp(text[:1000000])  # Limit text length for spaCy
        
        for ent in doc.ents:
            entity_type = self.SPACY_TO_CUSTOM_TYPE.get(ent.label_, "other")
            
            entity = Entity(
                text=ent.text,
                type=entity_type,
                canonical_name=None,  # Will be set during normalization
                aliases=[],
                metadata={
                    "spacy_label": ent.label_,
                    "start_char": ent.start_char,
                    "end_char": ent.end_char
                }
            )
            entities.append(entity)
        
        # Also extract custom patterns
        entities.extend(self._extract_custom_patterns(text))
        
        return entities
    
    def _extract_custom_patterns(self, text: str) -> List[Entity]:
        """Extract entities using custom regex patterns"""
        entities = []
        
        # Money patterns
        money_pattern = r'\$[\d,]+(?:\.\d{2})?(?:\s*(?:million|billion|trillion|M|B|T))?'
        for match in re.finditer(money_pattern, text, re.IGNORECASE):
            entities.append(Entity(
                text=match.group(),
                type="monetary",
                canonical_name=match.group(),
                metadata={"pattern": "money"}
            ))
        
        # Percentage patterns
        percent_pattern = r'\d+(?:\.\d+)?%'
        for match in re.finditer(percent_pattern, text):
            entities.append(Entity(
                text=match.group(),
                type="percentage",
                canonical_name=match.group(),
                metadata={"pattern": "percentage"}
            ))
        
        # Email patterns
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        for match in re.finditer(email_pattern, text):
            entities.append(Entity(
                text=match.group(),
                type="email",
                canonical_name=match.group().lower(),
                metadata={"pattern": "email"}
            ))
        
        # Stock ticker patterns
        ticker_pattern = r'\b[A-Z]{2,5}\b(?:\s*:\s*[A-Z]{2,5})?'
        for match in re.finditer(ticker_pattern, text):
            # Filter out common words
            if match.group() not in ["AI", "IT", "US", "UK", "EU", "CEO", "CTO"]:
                entities.append(Entity(
                    text=match.group(),
                    type="ticker",
                    canonical_name=match.group(),
                    metadata={"pattern": "ticker"}
                ))
        
        return entities
    
    async def _extract_with_llm(self, text: str) -> List[Entity]:
        """Extract entities using LLM"""
        if not self.llm_provider:
            return []
        
        # Truncate text for LLM
        text_for_llm = text[:2000] if len(text) > 2000 else text
        
        prompt = self.prompts.get_prompt("extract_entities", text=text_for_llm)
        
        request = LLMRequest(
            prompt=prompt,
            temperature=0.2,
            max_tokens=500
        )
        
        try:
            response = await self.llm_provider.complete(request)
            raw_text = (response.text or "").strip()
            if not raw_text:
                logger.warning("LLM returned empty response for entity extraction")
                return []

            # Strip markdown fences if present
            if raw_text.startswith("```"):
                try:
                    raw_text = re.sub(r'^```(?:json)?\s*|\s*```$', '', raw_text, flags=re.IGNORECASE | re.DOTALL).strip()
                except Exception:
                    pass

            # Try to parse JSON directly; if that fails, try to extract a JSON substring
            try:
                entity_data = json.loads(raw_text)
            except json.JSONDecodeError:
                # Attempt to find a JSON object/array within the text
                start_obj = raw_text.find('{')
                start_arr = raw_text.find('[')
                starts = [s for s in [start_obj, start_arr] if s != -1]
                if not starts:
                    logger.error("LLM response is not JSON and no JSON start found")
                    return []
                start = min(starts)
                end = max(raw_text.rfind('}'), raw_text.rfind(']'))
                if end == -1 or end <= start:
                    logger.error("LLM response JSON bounds not found")
                    return []
                candidate = raw_text[start:end + 1]
                try:
                    entity_data = json.loads(candidate)
                except Exception as inner_e:
                    logger.error(f"Failed to parse LLM JSON candidate: {inner_e}")
                    return []
            
            entities = []
            
            # Process each entity type
            for entity_type, values in entity_data.items():
                if not isinstance(values, list):
                    continue
                
                # Map LLM entity types to our types
                custom_type = {
                    "companies": "company",
                    "products": "product",
                    "people": "person",
                    "technologies": "technology",
                    "locations": "location",
                    "monetary_values": "monetary",
                    "dates": "date"
                }.get(entity_type, "other")
                
                for value in values:
                    # Accept string values or objects with a 'name' field
                    text_value = None
                    if isinstance(value, str):
                        text_value = value
                    elif isinstance(value, dict):
                        text_value = value.get('name') or value.get('text') or value.get('value')
                    if text_value:
                        entities.append(Entity(
                            text=str(text_value),
                            type=custom_type,
                            canonical_name=None,
                            metadata={"source": "llm"}
                        ))
            
            return entities
            
        except Exception as e:
            logger.error(f"Error extracting entities with LLM: {e}")
            return []
    
    def _normalize_entities(self, entities: List[Entity]) -> List[Entity]:
        """Normalize entity names and set canonical forms"""
        normalized = []
        
        for entity in entities:
            # Clean text
            clean_text = entity.text.strip()
            
            # Skip very short entities
            if len(clean_text) < 2:
                continue
            
            # Set canonical name
            canonical = self._get_canonical_name(clean_text, entity.type)
            entity.canonical_name = canonical
            
            # Find aliases
            if canonical in self.ENTITY_ALIASES:
                entity.aliases = self.ENTITY_ALIASES[canonical]
            
            normalized.append(entity)
        
        return normalized
    
    def _get_canonical_name(self, text: str, entity_type: str) -> str:
        """Get canonical form of an entity"""
        lower_text = text.lower().strip()
        
        # Check alias mapping
        if lower_text in self.alias_to_canonical:
            return self.alias_to_canonical[lower_text]
        
        # Type-specific normalization
        if entity_type == "company":
            # Remove common suffixes
            for suffix in [" inc.", " inc", " llc", " ltd", " corp", " corporation", " co."]:
                if lower_text.endswith(suffix):
                    lower_text = lower_text[:-len(suffix)].strip()
                    break
        
        elif entity_type == "person":
            # Capitalize properly
            return " ".join(word.capitalize() for word in text.split())
        
        elif entity_type == "monetary":
            # Standardize format
            return text.upper().replace(",", "")
        
        elif entity_type == "date":
            # Keep original format for dates
            return text
        
        # Default: return cleaned version
        return text.strip()
    
    def _deduplicate_entities(self, entities: List[Entity]) -> List[Entity]:
        """Remove duplicate entities"""
        seen = set()
        unique_entities = []
        
        for entity in entities:
            # Create unique key
            key = (entity.canonical_name or entity.text, entity.type)
            
            if key not in seen:
                seen.add(key)
                unique_entities.append(entity)
            else:
                # Merge metadata if duplicate
                for existing in unique_entities:
                    if (existing.canonical_name or existing.text, existing.type) == key:
                        # Merge metadata
                        if entity.metadata:
                            existing.metadata.update(entity.metadata)
                        # Merge aliases
                        if entity.aliases:
                            existing.aliases = list(set(existing.aliases + entity.aliases))
                        break
        
        return unique_entities
    
    async def enhance_insights_with_entities(
        self,
        insights: List[Insight]
    ) -> List[Insight]:
        """
        Extract and add entities to insights
        
        Args:
            insights: List of insights to enhance
            
        Returns:
            Insights with entities added
        """
        for insight in insights:
            # Extract entities from insight content
            entities = await self.extract_entities(insight.content)
            
            # Also extract from evidence if available
            for evidence in insight.evidence:
                evidence_entities = await self.extract_entities(evidence.text)
                entities.extend(evidence_entities)
            
            # Deduplicate across all sources
            all_entities = insight.entities + entities
            insight.entities = self._deduplicate_entities(all_entities)
        
        return insights
    
    def find_entity_relationships(
        self,
        entities: List[Entity],
        text: str
    ) -> List[Tuple[Entity, Entity, str]]:
        """
        Find relationships between entities
        
        Args:
            entities: List of entities
            text: Text to analyze
            
        Returns:
            List of (entity1, entity2, relationship_type) tuples
        """
        relationships = []
        
        # Simple proximity-based relationship detection
        entity_positions = {}
        for entity in entities:
            # Find entity position in text
            pos = text.lower().find(entity.text.lower())
            if pos != -1:
                entity_positions[entity] = pos
        
        # Check for entities that appear close together
        for e1 in entities:
            for e2 in entities:
                if e1 == e2:
                    continue
                
                pos1 = entity_positions.get(e1)
                pos2 = entity_positions.get(e2)
                
                if pos1 is not None and pos2 is not None:
                    distance = abs(pos1 - pos2)
                    
                    # If entities are within 100 characters
                    if distance < 100:
                        # Determine relationship type based on entity types
                        rel_type = self._infer_relationship_type(e1, e2, text, pos1, pos2)
                        if rel_type:
                            relationships.append((e1, e2, rel_type))
        
        return relationships
    
    def _infer_relationship_type(
        self,
        e1: Entity,
        e2: Entity,
        text: str,
        pos1: int,
        pos2: int
    ) -> Optional[str]:
        """Infer relationship type between entities"""
        # Get text between entities
        start = min(pos1, pos2)
        end = max(pos1, pos2)
        between_text = text[start:end].lower()
        
        # Check for specific patterns
        if e1.type == "company" and e2.type == "company":
            if "acquired" in between_text or "bought" in between_text:
                return "acquisition"
            elif "partner" in between_text:
                return "partnership"
            elif "compet" in between_text:
                return "competitor"
        
        elif e1.type == "person" and e2.type == "company":
            if "ceo" in between_text or "chief executive" in between_text:
                return "ceo_of"
            elif "founder" in between_text:
                return "founder_of"
            elif "work" in between_text or "employ" in between_text:
                return "works_at"
        
        elif e1.type == "company" and e2.type == "product":
            if "launch" in between_text or "releas" in between_text:
                return "produces"
            elif "develop" in between_text:
                return "develops"
        
        elif e1.type == "company" and e2.type == "monetary":
            if "revenue" in between_text:
                return "revenue"
            elif "funding" in between_text or "raise" in between_text:
                return "funding"
            elif "valuation" in between_text:
                return "valuation"
        
        return None
    
    def get_entity_statistics(self, entities: List[Entity]) -> Dict[str, Any]:
        """Get statistics about extracted entities"""
        stats = {
            "total_entities": len(entities),
            "unique_entities": len(set(e.canonical_name or e.text for e in entities)),
            "entity_types": defaultdict(int),
            "most_common": [],
        }
        
        # Count by type
        for entity in entities:
            stats["entity_types"][entity.type] += 1
        
        # Find most common entities
        entity_counts = defaultdict(int)
        for entity in entities:
            key = entity.canonical_name or entity.text
            entity_counts[key] += 1
        
        # Get top 10 most common
        stats["most_common"] = sorted(
            entity_counts.items(),
            key=lambda x: x[1],
            reverse=True
        )[:10]
        
        return stats
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get entity recognition metrics"""
        return {
            "total_processed": self.total_processed,
            "total_entities": self.total_entities,
            "avg_entities_per_text": (
                self.total_entities / max(self.total_processed, 1)
            ),
            "entity_type_distribution": dict(self.entity_type_counts),
            "using_spacy": self.nlp is not None,
            "using_llm": self.llm_provider is not None
        }