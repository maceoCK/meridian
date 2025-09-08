"""
HTTP header management for web fetching
"""
import random
from typing import Dict, List, Optional


class HeaderManager:
    """
    Manages HTTP headers for web fetching, including user agent rotation.
    """
    
    # Common user agents for rotation
    USER_AGENTS = [
        # Chrome on Windows
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        # Chrome on Mac
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        # Firefox on Windows
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/121.0",
        # Safari on Mac
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15",
        # Edge on Windows
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0",
    ]
    
    # Bot user agent for transparent crawling
    BOT_USER_AGENT = "Meridian-Bot/1.0 (+https://meridian.ai/bot)"
    
    def __init__(
        self,
        use_bot_agent: bool = True,
        custom_user_agent: Optional[str] = None,
        rotate_agents: bool = False
    ):
        """
        Initialize header manager.
        
        Args:
            use_bot_agent: If True, use transparent bot user agent
            custom_user_agent: Custom user agent to use
            rotate_agents: If True, rotate through user agents
        """
        self.use_bot_agent = use_bot_agent
        self.custom_user_agent = custom_user_agent
        self.rotate_agents = rotate_agents
        self._request_count = 0
    
    def get_headers(self, url: Optional[str] = None) -> Dict[str, str]:
        """
        Get HTTP headers for a request.
        
        Args:
            url: Optional URL for context-specific headers
            
        Returns:
            Dictionary of HTTP headers
        """
        headers = {
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "DNT": "1",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
            "Cache-Control": "no-cache",
            "Pragma": "no-cache",
        }
        
        # Set user agent
        headers["User-Agent"] = self._get_user_agent()
        
        # Add referer for some sites that check it
        if url:
            from urllib.parse import urlparse
            parsed = urlparse(url)
            if parsed.scheme and parsed.netloc:
                headers["Referer"] = f"{parsed.scheme}://{parsed.netloc}/"
        
        self._request_count += 1
        
        return headers
    
    def _get_user_agent(self) -> str:
        """
        Get user agent string based on configuration.
        
        Returns:
            User agent string
        """
        if self.custom_user_agent:
            return self.custom_user_agent
        
        if self.use_bot_agent:
            return self.BOT_USER_AGENT
        
        if self.rotate_agents:
            # Rotate through user agents
            return random.choice(self.USER_AGENTS)
        
        # Default to first user agent
        return self.USER_AGENTS[0]
    
    def get_bot_user_agent(self) -> str:
        """
        Get the bot user agent for robots.txt checking.
        
        Returns:
            Bot user agent string
        """
        if self.custom_user_agent:
            return self.custom_user_agent
        return self.BOT_USER_AGENT
    
    @classmethod
    def get_mobile_headers(cls) -> Dict[str, str]:
        """
        Get mobile browser headers.
        
        Returns:
            Dictionary of mobile headers
        """
        return {
            "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Mobile/15E148 Safari/604.1",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
        }
    
    @classmethod
    def get_api_headers(cls, api_key: Optional[str] = None) -> Dict[str, str]:
        """
        Get headers for API requests.
        
        Args:
            api_key: Optional API key to include
            
        Returns:
            Dictionary of API headers
        """
        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "User-Agent": cls.BOT_USER_AGENT,
        }
        
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        
        return headers