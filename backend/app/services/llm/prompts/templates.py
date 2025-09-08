"""
Base template classes for prompts
"""

from typing import Dict, Any, Optional
from dataclasses import dataclass
from string import Template
import json


@dataclass
class PromptTemplate:
    """A reusable prompt template"""
    name: str
    template: str
    system_prompt: Optional[str] = None
    variables: list = None
    description: str = ""
    
    def __post_init__(self):
        if self.variables is None:
            self.variables = []
    
    def format(self, **kwargs) -> str:
        """Format the template with provided variables"""
        # Use Template for safe substitution
        t = Template(self.template)
        return t.safe_substitute(**kwargs)
    
    def validate_variables(self, **kwargs) -> bool:
        """Check if all required variables are provided"""
        provided = set(kwargs.keys())
        required = set(self.variables)
        return required.issubset(provided)


class PromptLibrary:
    """Collection of prompt templates"""
    
    def __init__(self):
        self.templates: Dict[str, PromptTemplate] = {}
    
    def register(self, template: PromptTemplate):
        """Register a new template"""
        self.templates[template.name] = template
    
    def get(self, name: str) -> PromptTemplate:
        """Get a template by name"""
        if name not in self.templates:
            raise ValueError(f"Template '{name}' not found")
        return self.templates[name]
    
    def list_templates(self) -> list:
        """List all available templates"""
        return list(self.templates.keys())
    
    def format(self, name: str, **kwargs) -> str:
        """Format a template by name"""
        template = self.get(name)
        if not template.validate_variables(**kwargs):
            missing = set(template.variables) - set(kwargs.keys())
            raise ValueError(f"Missing variables for template '{name}': {missing}")
        return template.format(**kwargs)