"""
Main content cleaning service
"""
import logging
from dataclasses import dataclass
from typing import Optional, Dict, Any, List
from datetime import datetime

from .extractors import TextExtractor, MetadataExtractor
from .filters import ContentFilter, QualityChecker

logger = logging.getLogger(__name__)


@dataclass
class CleanedContent:
    """Result of content cleaning"""
    url: str
    raw_content: str
    clean_text: str
    main_content: Optional[str]
    metadata: Dict[str, Any]
    quality_metrics: Dict[str, Any]
    is_valid: bool
    cleaning_time: datetime
    cleaning_duration_ms: float
    word_count: int
    language: Optional[str]
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for storage"""
        return {
            "url": self.url,
            "clean_text_length": len(self.clean_text),
            "main_content_length": len(self.main_content) if self.main_content else 0,
            "metadata": self.metadata,
            "quality_metrics": self.quality_metrics,
            "is_valid": self.is_valid,
            "cleaning_time": self.cleaning_time.isoformat(),
            "cleaning_duration_ms": self.cleaning_duration_ms,
            "word_count": self.word_count,
            "language": self.language,
        }


class ContentCleaner:
    """
    Cleans and processes fetched web content.
    """
    
    def __init__(
        self,
        remove_boilerplate: bool = True,
        extract_main_content: bool = True,
        min_content_length: int = 100,
        max_content_length: int = 1000000,
        allowed_languages: Optional[List[str]] = None,
        check_quality: bool = True,
        min_quality_score: float = 0.3,
    ):
        """
        Initialize content cleaner.
        
        Args:
            remove_boilerplate: Whether to remove navigation/ads
            extract_main_content: Whether to extract main content area
            min_content_length: Minimum content length
            max_content_length: Maximum content length
            allowed_languages: List of allowed language codes
            check_quality: Whether to check content quality
            min_quality_score: Minimum quality score (0-1)
        """
        self.remove_boilerplate = remove_boilerplate
        self.extract_main_content = extract_main_content
        self.min_quality_score = min_quality_score
        self.check_quality = check_quality
        
        # Initialize components
        self.text_extractor = TextExtractor(remove_boilerplate=remove_boilerplate)
        self.metadata_extractor = MetadataExtractor()
        self.content_filter = ContentFilter(
            min_length=min_content_length,
            max_length=max_content_length,
            allowed_languages=allowed_languages or ["en"],
        )
        self.quality_checker = QualityChecker()
        
        # Statistics
        self.stats = {
            "total_cleaned": 0,
            "valid_content": 0,
            "invalid_content": 0,
            "avg_quality_score": 0,
            "total_words": 0,
        }
    
    def clean(self, content: str, url: str, content_type: str = "text/html") -> CleanedContent:
        """
        Clean and process content.
        
        Args:
            content: Raw content to clean
            url: URL of the content
            content_type: MIME type of content
            
        Returns:
            CleanedContent object
        """
        start_time = datetime.now()
        self.stats["total_cleaned"] += 1
        
        # Extract metadata first
        metadata = {}
        if "html" in content_type:
            metadata = self.metadata_extractor.extract(content, url)
        
        # Extract clean text
        if "html" in content_type:
            clean_text = self.text_extractor.extract(content)
        else:
            # For non-HTML, just clean whitespace
            clean_text = self._clean_plain_text(content)
        
        # Extract main content if enabled
        main_content = None
        if self.extract_main_content and "html" in content_type:
            main_content = self.text_extractor.extract_main_content(content)
        
        # Use main content if available, otherwise use all clean text
        text_to_check = main_content if main_content else clean_text
        
        # Check if content is valid
        is_valid = self.content_filter.is_valid(text_to_check, metadata)
        
        # Check quality
        quality_metrics = {}
        if self.check_quality:
            quality_metrics = self.quality_checker.check_quality(text_to_check)
            
            # Update validity based on quality
            if quality_metrics["quality_score"] < self.min_quality_score:
                is_valid = False
        
        # Extract language
        language = metadata.get("language")
        if not language and text_to_check:
            try:
                from langdetect import detect
                language = detect(text_to_check[:1000])
            except Exception:
                language = None
        
        # Count words
        word_count = quality_metrics.get("word_count", 0)
        if not word_count:
            import re
            words = re.findall(r'\b\w+\b', text_to_check.lower())
            word_count = len(words)
        
        # Update statistics
        if is_valid:
            self.stats["valid_content"] += 1
        else:
            self.stats["invalid_content"] += 1
        
        self.stats["total_words"] += word_count
        
        # Update average quality score
        if quality_metrics.get("quality_score"):
            current_avg = self.stats["avg_quality_score"]
            new_avg = (
                (current_avg * (self.stats["total_cleaned"] - 1) + 
                 quality_metrics["quality_score"]) / 
                self.stats["total_cleaned"]
            )
            self.stats["avg_quality_score"] = new_avg
        
        # Calculate cleaning duration
        cleaning_duration = (datetime.now() - start_time).total_seconds() * 1000
        
        return CleanedContent(
            url=url,
            raw_content=content,
            clean_text=clean_text,
            main_content=main_content,
            metadata=metadata,
            quality_metrics=quality_metrics,
            is_valid=is_valid,
            cleaning_time=start_time,
            cleaning_duration_ms=cleaning_duration,
            word_count=word_count,
            language=language,
        )
    
    def _clean_plain_text(self, text: str) -> str:
        """Clean plain text content."""
        import re
        # Remove excessive whitespace
        text = re.sub(r'\s+', ' ', text)
        # Remove control characters
        text = ''.join(char for char in text if ord(char) >= 32 or char == '\n')
        return text.strip()
    
    def batch_clean(self, contents: List[tuple]) -> List[CleanedContent]:
        """
        Clean multiple contents.
        
        Args:
            contents: List of (content, url, content_type) tuples
            
        Returns:
            List of CleanedContent objects
        """
        results = []
        for content, url, content_type in contents:
            result = self.clean(content, url, content_type)
            results.append(result)
        return results
    
    def get_stats(self) -> Dict[str, Any]:
        """
        Get cleaner statistics.
        
        Returns:
            Dictionary of statistics
        """
        validity_rate = 0
        if self.stats["total_cleaned"] > 0:
            validity_rate = (
                self.stats["valid_content"] / self.stats["total_cleaned"]
            )
        
        avg_words = 0
        if self.stats["valid_content"] > 0:
            avg_words = self.stats["total_words"] / self.stats["valid_content"]
        
        return {
            **self.stats,
            "validity_rate": validity_rate,
            "avg_words_per_document": avg_words,
        }