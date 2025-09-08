"""
Factory for creating search provider instances
"""
from typing import Dict, Type, Optional
import logging

from .base import SearchProvider, SearchConfig
from .exceptions import ProviderNotFoundError, ProviderConfigError

logger = logging.getLogger(__name__)


class SearchProviderFactory:
    """
    Factory for creating and managing search provider instances.
    Implements a registry pattern for provider registration.
    """
    
    _providers: Dict[str, Type[SearchProvider]] = {}
    _instances: Dict[str, SearchProvider] = {}
    
    @classmethod
    def register(cls, name: str, provider_class: Type[SearchProvider]) -> None:
        """
        Register a search provider.
        
        Args:
            name: Provider name (e.g., 'tavily', 'serper')
            provider_class: Provider class that extends SearchProvider
        """
        if not issubclass(provider_class, SearchProvider):
            raise ValueError(f"{provider_class} must be a subclass of SearchProvider")
        
        cls._providers[name.lower()] = provider_class
        logger.info(f"Registered search provider: {name}")
    
    @classmethod
    def create(
        cls,
        provider_name: str,
        config: Optional[SearchConfig] = None,
        use_singleton: bool = True
    ) -> SearchProvider:
        """
        Create or retrieve a search provider instance.
        
        Args:
            provider_name: Name of the provider
            config: Provider configuration (if None, loads from environment)
            use_singleton: If True, reuses existing instances
            
        Returns:
            SearchProvider instance
            
        Raises:
            ProviderNotFoundError: If provider is not registered
            ProviderConfigError: If configuration is invalid
        """
        provider_name = provider_name.lower()
        
        # Check if provider is registered
        if provider_name not in cls._providers:
            available = ", ".join(cls._providers.keys())
            raise ProviderNotFoundError(
                f"Provider '{provider_name}' not found. "
                f"Available providers: {available}"
            )
        
        # Return existing instance if using singleton
        if use_singleton and provider_name in cls._instances:
            return cls._instances[provider_name]
        
        # Create configuration if not provided
        if config is None:
            config = SearchConfig.from_env(provider_name)
        
        # Validate configuration
        try:
            config.validate()
        except ValueError as e:
            raise ProviderConfigError(f"Invalid configuration for {provider_name}: {e}")
        
        # Create provider instance
        provider_class = cls._providers[provider_name]
        provider = provider_class(config)
        
        # Store instance if using singleton
        if use_singleton:
            cls._instances[provider_name] = provider
        
        logger.info(f"Created {provider_name} provider instance")
        return provider
    
    @classmethod
    def get_available_providers(cls) -> list[str]:
        """
        Get list of registered provider names.
        
        Returns:
            List of provider names
        """
        return list(cls._providers.keys())
    
    @classmethod
    def is_registered(cls, provider_name: str) -> bool:
        """
        Check if a provider is registered.
        
        Args:
            provider_name: Provider name to check
            
        Returns:
            True if provider is registered
        """
        return provider_name.lower() in cls._providers
    
    @classmethod
    def clear_instances(cls) -> None:
        """Clear all cached provider instances"""
        cls._instances.clear()
        logger.info("Cleared all provider instances")
    
    @classmethod
    def get_instance(cls, provider_name: str) -> Optional[SearchProvider]:
        """
        Get an existing provider instance if it exists.
        
        Args:
            provider_name: Provider name
            
        Returns:
            Provider instance or None
        """
        return cls._instances.get(provider_name.lower())
    
    @classmethod
    async def validate_all_providers(cls) -> Dict[str, bool]:
        """
        Validate configuration for all registered providers.
        
        Returns:
            Dictionary mapping provider names to validation status
        """
        results = {}
        
        for provider_name in cls._providers.keys():
            try:
                provider = cls.create(provider_name, use_singleton=False)
                results[provider_name] = await provider.validate_config()
            except Exception as e:
                logger.error(f"Validation failed for {provider_name}: {e}")
                results[provider_name] = False
        
        return results