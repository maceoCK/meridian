"""
Content filtering and quality checking
"""
import re
import logging
from typing import Optional, Dict, Any
from langdetect import detect, LangDetectException

logger = logging.getLogger(__name__)


class ContentFilter:
    """
    Filters content based on various criteria.
    """
    
    def __init__(
        self,
        min_length: int = 100,
        max_length: int = 1000000,
        allowed_languages: Optional[list] = None,
        blocked_patterns: Optional[list] = None
    ):
        """
        Initialize content filter.
        
        Args:
            min_length: Minimum content length
            max_length: Maximum content length
            allowed_languages: List of allowed language codes
            blocked_patterns: List of regex patterns to block
        """
        self.min_length = min_length
        self.max_length = max_length
        self.allowed_languages = allowed_languages or ["en"]
        self.blocked_patterns = blocked_patterns or []
        
        # Compile regex patterns
        self.compiled_patterns = [
            re.compile(pattern, re.IGNORECASE) 
            for pattern in self.blocked_patterns
        ]
    
    def is_valid(self, content: str, metadata: Optional[Dict[str, Any]] = None) -> bool:
        """
        Check if content is valid according to filters.
        
        Args:
            content: Text content to check
            metadata: Optional metadata for additional checks
            
        Returns:
            True if content passes all filters
        """
        # Check length
        if not self._check_length(content):
            return False
        
        # Check language
        if not self._check_language(content, metadata):
            return False
        
        # Check blocked patterns
        if self._contains_blocked_patterns(content):
            return False
        
        return True
    
    def _check_length(self, content: str) -> bool:
        """Check if content length is within bounds."""
        content_length = len(content)
        
        if content_length < self.min_length:
            logger.debug(f"Content too short: {content_length} < {self.min_length}")
            return False
        
        if content_length > self.max_length:
            logger.debug(f"Content too long: {content_length} > {self.max_length}")
            return False
        
        return True
    
    def _check_language(self, content: str, metadata: Optional[Dict[str, Any]]) -> bool:
        """Check if content language is allowed."""
        # Try to get language from metadata first
        language = None
        if metadata and metadata.get("language"):
            language = metadata["language"][:2].lower()  # Get language code
        
        # Detect language if not in metadata
        if not language:
            try:
                # Take sample for detection (first 1000 chars)
                sample = content[:1000] if len(content) > 1000 else content
                language = detect(sample)
            except LangDetectException:
                logger.warning("Could not detect language")
                # Allow if detection fails
                return True
        
        if language not in self.allowed_languages:
            logger.debug(f"Language not allowed: {language} not in {self.allowed_languages}")
            return False
        
        return True
    
    def _contains_blocked_patterns(self, content: str) -> bool:
        """Check if content contains blocked patterns."""
        for pattern in self.compiled_patterns:
            if pattern.search(content):
                logger.debug(f"Blocked pattern found: {pattern.pattern}")
                return True
        return False


class QualityChecker:
    """
    Checks content quality metrics.
    """
    
    def __init__(
        self,
        min_word_count: int = 50,
        min_sentence_count: int = 3,
        max_duplicate_ratio: float = 0.5,
        min_unique_words: int = 20
    ):
        """
        Initialize quality checker.
        
        Args:
            min_word_count: Minimum number of words
            min_sentence_count: Minimum number of sentences
            max_duplicate_ratio: Maximum ratio of duplicate content
            min_unique_words: Minimum number of unique words
        """
        self.min_word_count = min_word_count
        self.min_sentence_count = min_sentence_count
        self.max_duplicate_ratio = max_duplicate_ratio
        self.min_unique_words = min_unique_words
    
    def check_quality(self, content: str) -> Dict[str, Any]:
        """
        Check content quality and return metrics.
        
        Args:
            content: Text content to check
            
        Returns:
            Dictionary with quality metrics and overall score
        """
        metrics = {
            "word_count": self._count_words(content),
            "sentence_count": self._count_sentences(content),
            "unique_word_count": self._count_unique_words(content),
            "duplicate_ratio": self._calculate_duplicate_ratio(content),
            "avg_sentence_length": 0,
            "readability_score": 0,
            "has_structure": self._check_structure(content),
            "quality_score": 0,
            "is_valid": False,
        }
        
        # Calculate average sentence length
        if metrics["sentence_count"] > 0:
            metrics["avg_sentence_length"] = (
                metrics["word_count"] / metrics["sentence_count"]
            )
        
        # Calculate readability (simplified)
        metrics["readability_score"] = self._calculate_readability(content)
        
        # Check validity
        is_valid = (
            metrics["word_count"] >= self.min_word_count and
            metrics["sentence_count"] >= self.min_sentence_count and
            metrics["unique_word_count"] >= self.min_unique_words and
            metrics["duplicate_ratio"] <= self.max_duplicate_ratio
        )
        metrics["is_valid"] = is_valid
        
        # Calculate overall quality score (0-1)
        quality_score = 0
        
        # Word count score (up to 0.25)
        word_score = min(metrics["word_count"] / 500, 1.0) * 0.25
        quality_score += word_score
        
        # Unique words score (up to 0.25)
        unique_score = min(metrics["unique_word_count"] / 100, 1.0) * 0.25
        quality_score += unique_score
        
        # Structure score (up to 0.25)
        if metrics["has_structure"]:
            quality_score += 0.25
        
        # Readability score (up to 0.25)
        quality_score += metrics["readability_score"] * 0.25
        
        metrics["quality_score"] = round(quality_score, 2)
        
        return metrics
    
    def _count_words(self, content: str) -> int:
        """Count words in content."""
        words = re.findall(r'\b\w+\b', content.lower())
        return len(words)
    
    def _count_sentences(self, content: str) -> int:
        """Count sentences in content."""
        # Simple sentence splitting
        sentences = re.split(r'[.!?]+', content)
        # Filter out empty strings
        sentences = [s.strip() for s in sentences if s.strip()]
        return len(sentences)
    
    def _count_unique_words(self, content: str) -> int:
        """Count unique words in content."""
        words = re.findall(r'\b\w+\b', content.lower())
        return len(set(words))
    
    def _calculate_duplicate_ratio(self, content: str) -> float:
        """Calculate ratio of duplicate content."""
        words = re.findall(r'\b\w+\b', content.lower())
        if not words:
            return 0
        
        unique_words = set(words)
        duplicate_count = len(words) - len(unique_words)
        return duplicate_count / len(words)
    
    def _check_structure(self, content: str) -> bool:
        """Check if content has structure (paragraphs, headings, etc.)."""
        # Check for multiple paragraphs
        paragraphs = content.split('\n\n')
        if len(paragraphs) > 2:
            return True
        
        # Check for list items
        if re.search(r'^\s*[-*•]\s+', content, re.MULTILINE):
            return True
        
        # Check for numbered lists
        if re.search(r'^\s*\d+\.\s+', content, re.MULTILINE):
            return True
        
        return False
    
    def _calculate_readability(self, content: str) -> float:
        """
        Calculate simplified readability score (0-1).
        Higher is better.
        """
        words = self._count_words(content)
        sentences = self._count_sentences(content)
        
        if words == 0 or sentences == 0:
            return 0
        
        # Average sentence length
        avg_sentence_length = words / sentences
        
        # Ideal range is 15-20 words per sentence
        if 15 <= avg_sentence_length <= 20:
            return 1.0
        elif avg_sentence_length < 15:
            # Too short
            return max(0.5, avg_sentence_length / 15)
        else:
            # Too long
            return max(0.3, 1.0 - (avg_sentence_length - 20) / 30)