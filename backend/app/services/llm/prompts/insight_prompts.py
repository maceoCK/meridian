"""
Prompts for insight extraction
"""

from .templates import PromptTemplate, PromptLibrary


class InsightExtractionPrompts:
    """Prompts for extracting insights from content"""
    
    def __init__(self):
        self.library = PromptLibrary()
        self._register_prompts()
    
    def _register_prompts(self):
        """Register all insight extraction prompts"""
        
        # Main insight extraction prompt
        self.library.register(PromptTemplate(
            name="extract_insights",
            template="""Analyze the following content and extract key business insights.

Content:
$content

Extract insights following these guidelines:
1. Focus on factual claims, trends, and significant findings
2. Each insight should be self-contained and actionable
3. Preserve specific numbers, dates, and company names
4. Categorize insights by type (trend, comparison, recommendation, warning, opportunity)

Output format (JSON array):
[
  {
    "insight": "The main claim or finding",
    "type": "trend|comparison|recommendation|warning|opportunity",
    "evidence": "Direct quote or paraphrase from the content",
    "entities": ["Company A", "Product B"],
    "confidence": "high|medium|low",
    "importance": 1-10
  }
]

Provide only the JSON array, no additional text.""",
            variables=["content"],
            description="Extract structured insights from content"
        ))
        
        # Claim identification prompt
        self.library.register(PromptTemplate(
            name="identify_claims",
            template="""Identify all factual claims in the following text.

Text:
$text

For each claim, determine:
1. Is it a fact or opinion?
2. Is it verifiable?
3. Does it contain specific data points?

Output format (JSON):
[
  {
    "claim": "The claim text",
    "type": "fact|opinion",
    "verifiable": true|false,
    "has_data": true|false,
    "data_points": ["specific numbers or dates if present"]
  }
]""",
            variables=["text"],
            description="Identify and classify claims in text"
        ))
        
        # Evidence extraction prompt
        self.library.register(PromptTemplate(
            name="extract_evidence",
            template="""Find supporting evidence for the following insight in the provided content.

Insight: $insight

Content:
$content

Find:
1. Direct quotes that support this insight
2. Related statistics or data points
3. Context that validates the insight

Output format (JSON):
{
  "direct_quotes": ["quote1", "quote2"],
  "statistics": ["stat1", "stat2"],
  "context": "Brief contextual explanation",
  "strength": "strong|moderate|weak"
}""",
            variables=["insight", "content"],
            description="Extract evidence for a specific insight"
        ))
        
        # Insight type classification
        self.library.register(PromptTemplate(
            name="classify_insight_type",
            template="""Classify the following business insight into the most appropriate category.

Insight: $insight

Categories:
- trend: Describes a pattern or direction over time
- comparison: Compares entities, metrics, or time periods
- recommendation: Suggests an action or strategy
- warning: Highlights a risk or concern
- opportunity: Identifies a potential benefit or advantage
- fact: States a verifiable fact or statistic
- prediction: Makes a forecast about the future

Output only the category name.""",
            variables=["insight"],
            description="Classify insight type"
        ))
        
        # Confidence scoring prompt
        self.library.register(PromptTemplate(
            name="score_confidence",
            template="""Assess the confidence level for the following insight based on the provided evidence.

Insight: $insight

Evidence:
$evidence

Source quality: $source_quality
Number of corroborating sources: $num_sources

Consider:
1. Strength of evidence
2. Source credibility
3. Corroboration from multiple sources
4. Recency of information

Output format (JSON):
{
  "confidence_score": 0.0-1.0,
  "confidence_level": "high|medium|low",
  "factors": {
    "evidence_strength": 0.0-1.0,
    "source_credibility": 0.0-1.0,
    "corroboration": 0.0-1.0,
    "recency": 0.0-1.0
  },
  "explanation": "Brief explanation of scoring"
}""",
            variables=["insight", "evidence", "source_quality", "num_sources"],
            description="Score confidence level of an insight"
        ))
        
        # Insight summarization
        self.library.register(PromptTemplate(
            name="summarize_insights",
            template="""Summarize the following collection of insights into key takeaways.

Insights:
$insights

Create:
1. Executive summary (2-3 sentences)
2. Top 5 most important findings
3. Key trends identified
4. Recommended actions (if any)

Keep the summary concise and actionable.""",
            variables=["insights"],
            description="Summarize a collection of insights"
        ))
    
    def get_prompt(self, name: str, **kwargs) -> str:
        """Get a formatted prompt by name"""
        return self.library.format(name, **kwargs)