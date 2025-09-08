"""
Content extraction utilities
"""
import re
import logging
from typing import Dict, Any, Optional, List
from datetime import datetime
from bs4 import BeautifulSoup
import json

logger = logging.getLogger(__name__)


class TextExtractor:
    """
    Extracts clean text from HTML content.
    """
    
    # Tags to remove entirely (including content)
    REMOVE_TAGS = [
        'script', 'style', 'noscript', 'iframe', 'embed', 
        'object', 'param', 'svg', 'canvas', 'map', 'area'
    ]
    
    # Tags that typically contain navigation/ads
    BOILERPLATE_TAGS = [
        'nav', 'header', 'footer', 'aside', 'menu',
        'menuitem', 'advertisement'
    ]
    
    # Classes/IDs that indicate non-content
    BOILERPLATE_PATTERNS = [
        r'nav', r'menu', r'footer', r'header', r'sidebar',
        r'widget', r'advertisement', r'ads?', r'social',
        r'share', r'comment', r'discuss', r'cookie', r'banner'
    ]
    
    def __init__(self, remove_boilerplate: bool = True):
        """
        Initialize text extractor.
        
        Args:
            remove_boilerplate: Whether to remove navigation/ads
        """
        self.remove_boilerplate = remove_boilerplate
        self.boilerplate_regex = re.compile(
            '|'.join(self.BOILERPLATE_PATTERNS),
            re.IGNORECASE
        )
    
    def extract(self, html: str) -> str:
        """
        Extract clean text from HTML.
        
        Args:
            html: HTML content
            
        Returns:
            Cleaned text
        """
        try:
            if html is None:
                return ""
            # Support bytes input
            if isinstance(html, (bytes, bytearray)):
                html = html.decode('utf-8', errors='ignore')
            soup = BeautifulSoup(html, 'html.parser')
            
            # Remove unwanted tags (defensive)
            try:
                for tag in soup.find_all(self.REMOVE_TAGS):
                    try:
                        tag.decompose()
                    except Exception:
                        continue
                # Also explicitly remove common non-content tags via CSS selector
                for tag in soup.select('script,style,noscript,iframe,embed,object,param,svg,canvas,map,area'):
                    try:
                        tag.decompose()
                    except Exception:
                        continue
            except Exception:
                pass
            
            # Remove boilerplate if enabled
            if self.remove_boilerplate:
                self._remove_boilerplate(soup)
            
            # Extract text from main content if possible to reduce boilerplate
            main = self.extract_main_content(str(soup))
            if main:
                text = main
            else:
                text = soup.get_text(separator=' ', strip=True)
            
            # Clean up whitespace
            text = self._clean_whitespace(text)
            
            return text
            
        except Exception as e:
            logger.error(f"Error extracting text: {e}")
            # Fallback to basic extraction
            safe_html = html if isinstance(html, str) else (html.decode('utf-8', errors='ignore') if html is not None else '')
            text = re.sub(r'<[^>]+>', ' ', safe_html)
            return self._clean_whitespace(text)
    
    def extract_main_content(self, html: str) -> Optional[str]:
        """
        Extract main content area using readability-like algorithm.
        
        Args:
            html: HTML content
            
        Returns:
            Main content text or None
        """
        try:
            if html is None:
                return None
            if isinstance(html, (bytes, bytearray)):
                html = html.decode('utf-8', errors='ignore')
            soup = BeautifulSoup(html, 'html.parser')
            
            # Look for main content indicators
            main_content = None
            
            # Try common content containers
            for selector in ['main', 'article', '[role="main"]', '#content', '.content']:
                main_content = soup.select_one(selector)
                if main_content:
                    break
            
            # If no specific container, find largest text block
            if not main_content:
                main_content = self._find_largest_text_block(soup)
            
            if main_content:
                # Clean the content
                for tag in main_content.find_all(self.REMOVE_TAGS):
                    try:
                        tag.decompose()
                    except Exception:
                        continue
                
                text = main_content.get_text(separator=' ', strip=True)
                return self._clean_whitespace(text)
            
            return None
            
        except Exception as e:
            logger.error(f"Error extracting main content: {e}")
            return None
    
    def _remove_boilerplate(self, soup: BeautifulSoup):
        """Remove boilerplate content from soup."""
        # Remove by tag name
        for tag_name in self.BOILERPLATE_TAGS:
            for tag in soup.find_all(tag_name):
                tag.decompose()
        
        # Remove by class/id pattern
        for tag in soup.find_all(True):  # All tags
            # Check class attribute
            classes_attr = tag.get('class')
            if classes_attr:
                try:
                    classes = ' '.join(classes_attr)
                except Exception:
                    classes = str(classes_attr)
                if self.boilerplate_regex.search(classes):
                    try:
                        tag.decompose()
                    except Exception:
                        pass
                    continue
            
            # Check id attribute
            tag_id = tag.get('id')
            if tag_id:
                if self.boilerplate_regex.search(str(tag_id)):
                    try:
                        tag.decompose()
                    except Exception:
                        pass
    
    def _find_largest_text_block(self, soup: BeautifulSoup) -> Optional[BeautifulSoup]:
        """Find the largest text block in the page."""
        candidates = []
        
        for tag in soup.find_all(['div', 'section', 'article']):
            text_length = len(tag.get_text(strip=True))
            if text_length > 100:  # Minimum content length
                candidates.append((tag, text_length))
        
        if candidates:
            # Return tag with most text
            candidates.sort(key=lambda x: x[1], reverse=True)
            return candidates[0][0]
        
        return None
    
    def _clean_whitespace(self, text: str) -> str:
        """Clean up whitespace in text."""
        # Replace multiple spaces with single space
        text = re.sub(r'\s+', ' ', text)
        # Remove leading/trailing whitespace
        text = text.strip()
        return text


class MetadataExtractor:
    """
    Extracts metadata from HTML content.
    """
    
    def extract(self, html: str, url: Optional[str] = None) -> Dict[str, Any]:
        """
        Extract metadata from HTML.
        
        Args:
            html: HTML content
            url: Optional URL for context
            
        Returns:
            Dictionary of metadata
        """
        metadata = {
            "title": None,
            "description": None,
            "keywords": [],
            "author": None,
            "published_date": None,
            "modified_date": None,
            "language": None,
            "image": None,
            "site_name": None,
            "type": None,
            "structured_data": {},
        }
        
        try:
            soup = BeautifulSoup(html, 'html.parser')
            
            # Extract basic metadata
            metadata["title"] = self._extract_title(soup)
            metadata["description"] = self._extract_description(soup)
            metadata["keywords"] = self._extract_keywords(soup)
            metadata["author"] = self._extract_author(soup)
            metadata["language"] = self._extract_language(soup)
            
            # Extract dates
            metadata["published_date"] = self._extract_published_date(soup)
            metadata["modified_date"] = self._extract_modified_date(soup)
            
            # Extract Open Graph data
            og_data = self._extract_open_graph(soup)
            if og_data:
                metadata.update(og_data)
            
            # Extract structured data (JSON-LD, etc.)
            metadata["structured_data"] = self._extract_structured_data(soup)
            
            # Use URL as fallback for site name
            if not metadata["site_name"] and url:
                from urllib.parse import urlparse
                parsed = urlparse(url)
                metadata["site_name"] = parsed.netloc
            
        except Exception as e:
            logger.error(f"Error extracting metadata: {e}")
        
        return metadata
    
    def _extract_title(self, soup: BeautifulSoup) -> Optional[str]:
        """Extract page title."""
        # Try Open Graph first
        og_title = soup.find("meta", property="og:title")
        if og_title and og_title.get("content"):
            return og_title["content"]
        
        # Try Twitter card
        twitter_title = soup.find("meta", attrs={"name": "twitter:title"})
        if twitter_title and twitter_title.get("content"):
            return twitter_title["content"]
        
        # Fall back to title tag
        title_tag = soup.find("title")
        if title_tag:
            return title_tag.get_text(strip=True)
        
        # Try h1 as last resort
        h1 = soup.find("h1")
        if h1:
            return h1.get_text(strip=True)
        
        return None
    
    def _extract_description(self, soup: BeautifulSoup) -> Optional[str]:
        """Extract page description."""
        # Try meta description
        meta_desc = soup.find("meta", attrs={"name": "description"})
        if meta_desc and meta_desc.get("content"):
            return meta_desc["content"]
        
        # Try Open Graph
        og_desc = soup.find("meta", property="og:description")
        if og_desc and og_desc.get("content"):
            return og_desc["content"]
        
        # Try Twitter
        twitter_desc = soup.find("meta", attrs={"name": "twitter:description"})
        if twitter_desc and twitter_desc.get("content"):
            return twitter_desc["content"]
        
        return None
    
    def _extract_keywords(self, soup: BeautifulSoup) -> List[str]:
        """Extract keywords."""
        keywords = []
        
        # Try meta keywords
        meta_keywords = soup.find("meta", attrs={"name": "keywords"})
        if meta_keywords and meta_keywords.get("content"):
            keywords = [k.strip() for k in meta_keywords["content"].split(",")]
        
        # Try article tags
        article_tags = soup.find_all("meta", property="article:tag")
        for tag in article_tags:
            if tag.get("content"):
                keywords.append(tag["content"])
        
        return list(set(keywords))  # Deduplicate
    
    def _extract_author(self, soup: BeautifulSoup) -> Optional[str]:
        """Extract author information."""
        # Try meta author
        meta_author = soup.find("meta", attrs={"name": "author"})
        if meta_author and meta_author.get("content"):
            return meta_author["content"]
        
        # Try Open Graph
        og_author = soup.find("meta", property="article:author")
        if og_author and og_author.get("content"):
            return og_author["content"]
        
        # Try schema.org
        schema_author = soup.find("span", itemprop="author")
        if schema_author:
            return schema_author.get_text(strip=True)
        
        return None
    
    def _extract_language(self, soup: BeautifulSoup) -> Optional[str]:
        """Extract language."""
        # Try html lang attribute
        html_tag = soup.find("html")
        if html_tag and html_tag.get("lang"):
            return html_tag["lang"]
        
        # Try meta language
        meta_lang = soup.find("meta", attrs={"name": "language"})
        if meta_lang and meta_lang.get("content"):
            return meta_lang["content"]
        
        # Try Open Graph
        og_lang = soup.find("meta", property="og:locale")
        if og_lang and og_lang.get("content"):
            return og_lang["content"]
        
        return None
    
    def _extract_published_date(self, soup: BeautifulSoup) -> Optional[str]:
        """Extract published date."""
        # Try various meta tags
        date_properties = [
            "article:published_time",
            "datePublished",
            "publish_date",
            "publication_date"
        ]
        
        for prop in date_properties:
            tag = soup.find("meta", property=prop) or soup.find("meta", attrs={"name": prop})
            if tag and tag.get("content"):
                return tag["content"]
        
        # Try time tag
        time_tag = soup.find("time", attrs={"datetime": True})
        if time_tag:
            return time_tag["datetime"]
        
        return None
    
    def _extract_modified_date(self, soup: BeautifulSoup) -> Optional[str]:
        """Extract modified date."""
        # Try various meta tags
        date_properties = [
            "article:modified_time",
            "dateModified",
            "last_modified",
            "updated_time"
        ]
        
        for prop in date_properties:
            tag = soup.find("meta", property=prop) or soup.find("meta", attrs={"name": prop})
            if tag and tag.get("content"):
                return tag["content"]
        
        return None
    
    def _extract_open_graph(self, soup: BeautifulSoup) -> Dict[str, Any]:
        """Extract Open Graph metadata."""
        og_data = {}
        
        # Common OG properties
        og_properties = {
            "og:title": "og_title",
            "og:description": "og_description",
            "og:image": "image",
            "og:url": "canonical_url",
            "og:site_name": "site_name",
            "og:type": "type",
        }
        
        for og_prop, key in og_properties.items():
            tag = soup.find("meta", property=og_prop)
            if tag and tag.get("content"):
                og_data[key] = tag["content"]
        
        return og_data
    
    def _extract_structured_data(self, soup: BeautifulSoup) -> Dict[str, Any]:
        """Extract structured data (JSON-LD, etc.)."""
        structured_data = {}
        
        # Find JSON-LD scripts
        json_ld_scripts = soup.find_all("script", type="application/ld+json")
        for idx, script in enumerate(json_ld_scripts):
            try:
                data = json.loads(script.string)
                structured_data[f"json_ld_{idx}"] = data
            except (json.JSONDecodeError, AttributeError):
                pass


class MarkdownExtractor:
    """Extract text from Markdown files."""
    
    def extract(self, content: str) -> str:
        """
        Extract text from markdown, removing formatting.
        
        Args:
            content: Markdown content
            
        Returns:
            Plain text
        """
        # Remove code blocks
        content = re.sub(r'```[^`]*```', '', content)
        content = re.sub(r'`[^`]+`', '', content)
        
        # Remove images and links
        content = re.sub(r'!\[([^\]]*)\]\([^)]+\)', r'\1', content)
        content = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', content)
        
        # Remove headers
        content = re.sub(r'^#{1,6}\s+', '', content, flags=re.MULTILINE)
        
        # Remove emphasis
        content = re.sub(r'[*_]{1,3}([^*_]+)[*_]{1,3}', r'\1', content)
        
        # Remove lists markers
        content = re.sub(r'^\s*[-*+]\s+', '', content, flags=re.MULTILINE)
        content = re.sub(r'^\s*\d+\.\s+', '', content, flags=re.MULTILINE)
        
        # Remove horizontal rules
        content = re.sub(r'^---+$', '', content, flags=re.MULTILINE)
        content = re.sub(r'^\*\*\*+$', '', content, flags=re.MULTILINE)
        
        # Clean up whitespace
        content = re.sub(r'\n{3,}', '\n\n', content)
        content = content.strip()
        
        return content


class PDFExtractor:
    """Extract text from PDF files."""
    
    def __init__(self):
        """Initialize PDF extractor."""
        self.pypdf2_available = False
        self.pdfplumber_available = False
        
        try:
            import PyPDF2
            self.pypdf2_available = True
        except ImportError:
            pass
        
        try:
            import pdfplumber
            self.pdfplumber_available = True
        except ImportError:
            pass
    
    def extract(self, file_path: str) -> str:
        """
        Extract text from PDF file.
        
        Args:
            file_path: Path to PDF file
            
        Returns:
            Extracted text
        """
        if self.pdfplumber_available:
            return self._extract_with_pdfplumber(file_path)
        elif self.pypdf2_available:
            return self._extract_with_pypdf2(file_path)
        else:
            raise ImportError("No PDF library available. Install pdfplumber or PyPDF2")
    
    def _extract_with_pdfplumber(self, file_path: str) -> str:
        """Extract using pdfplumber."""
        import pdfplumber
        
        text_parts = []
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text_parts.append(page_text)
        
        return '\n\n'.join(text_parts)
    
    def _extract_with_pypdf2(self, file_path: str) -> str:
        """Extract using PyPDF2."""
        import PyPDF2
        
        text_parts = []
        with open(file_path, 'rb') as file:
            pdf_reader = PyPDF2.PdfReader(file)
            for page_num in range(len(pdf_reader.pages)):
                page = pdf_reader.pages[page_num]
                text = page.extract_text()
                if text:
                    text_parts.append(text)
        
        return '\n\n'.join(text_parts)
    
    async def extract_async(self, file_path: str) -> str:
        """
        Async wrapper for extract.
        
        Args:
            file_path: Path to PDF file
            
        Returns:
            Extracted text
        """
        # Run sync method in thread pool to avoid blocking
        import asyncio
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self.extract, file_path)
        
        return structured_data