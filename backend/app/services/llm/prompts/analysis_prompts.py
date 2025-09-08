"""
Prompts for content analysis
"""

from .templates import PromptTemplate, PromptLibrary


class AnalysisPrompts:
    """Prompts for analyzing content"""
    
    def __init__(self):
        self.library = PromptLibrary()
        self._register_prompts()
    
    def _register_prompts(self):
        """Register all analysis prompts"""
        
        # Entity extraction prompt
        self.library.register(PromptTemplate(
            name="extract_entities",
            template="""Extract all named entities from the following text.

Text:
$text

Extract:
1. Companies/Organizations
2. Products/Services
3. People
4. Technologies
5. Locations
6. Monetary values
7. Dates/Time periods

Output format (JSON):
{
  "companies": ["Company A", "Company B"],
  "products": ["Product X"],
  "people": ["Person Name"],
  "technologies": ["AI", "Machine Learning"],
  "locations": ["City", "Country"],
  "monetary_values": ["$X million"],
  "dates": ["Q4 2023", "2024"]
}""",
            variables=["text"],
            description="Extract named entities from text"
        ))
        
        # Sentiment analysis prompt
        self.library.register(PromptTemplate(
            name="analyze_sentiment",
            template="""Analyze the sentiment of the following text regarding $subject.

Text:
$text

Determine:
1. Overall sentiment (positive/negative/neutral)
2. Sentiment strength (0-1)
3. Key phrases indicating sentiment
4. Any sentiment changes throughout the text

Output format (JSON):
{
  "overall_sentiment": "positive|negative|neutral",
  "strength": 0.0-1.0,
  "key_phrases": {
    "positive": ["phrase1", "phrase2"],
    "negative": ["phrase3"],
    "neutral": ["phrase4"]
  },
  "sentiment_progression": "stable|improving|declining"
}""",
            variables=["text", "subject"],
            description="Analyze sentiment about a subject"
        ))
        
        # Key metrics extraction
        self.library.register(PromptTemplate(
            name="extract_metrics",
            template="""Extract all quantitative metrics and KPIs from the following business content.

Content:
$content

Extract:
1. Financial metrics (revenue, profit, costs)
2. Growth metrics (percentages, rates)
3. Performance indicators
4. Market metrics (share, size)
5. Operational metrics

Output format (JSON):
{
  "financial": [
    {"metric": "revenue", "value": "$X", "period": "Q4 2023", "change": "+X%"}
  ],
  "growth": [
    {"metric": "user growth", "value": "X%", "period": "YoY"}
  ],
  "performance": [],
  "market": [],
  "operational": []
}""",
            variables=["content"],
            description="Extract business metrics from content"
        ))
        
        # Competitive analysis prompt
        self.library.register(PromptTemplate(
            name="competitive_analysis",
            template="""Analyze competitive dynamics mentioned in the following content.

Content:
$content

Identify:
1. Companies mentioned and their relationships
2. Competitive advantages/disadvantages
3. Market positioning statements
4. Comparative metrics
5. Strategic moves or announcements

Output format (JSON):
{
  "competitors": {
    "company_a": {
      "mentions": 3,
      "relationship": "direct competitor",
      "advantages": ["advantage1"],
      "disadvantages": ["disadvantage1"]
    }
  },
  "market_position": "leader|challenger|follower",
  "strategic_moves": ["move1", "move2"],
  "comparative_metrics": [
    {"metric": "market share", "our_value": "X%", "competitor_value": "Y%"}
  ]
}""",
            variables=["content"],
            description="Analyze competitive landscape from content"
        ))
        
        # Trend identification prompt
        self.library.register(PromptTemplate(
            name="identify_trends",
            template="""Identify trends and patterns in the following content.

Content:
$content

Look for:
1. Time-based trends (growth, decline, stability)
2. Market trends
3. Technology trends
4. Consumer behavior trends
5. Industry shifts

For each trend, provide:
- Description
- Direction (increasing/decreasing/stable)
- Time frame
- Supporting evidence

Output format (JSON):
[
  {
    "trend": "Description of the trend",
    "category": "market|technology|consumer|industry",
    "direction": "increasing|decreasing|stable",
    "timeframe": "short-term|medium-term|long-term",
    "evidence": ["evidence1", "evidence2"],
    "impact": "high|medium|low"
  }
]""",
            variables=["content"],
            description="Identify trends in content"
        ))
        
        # Risk identification prompt
        self.library.register(PromptTemplate(
            name="identify_risks",
            template="""Identify potential risks and concerns mentioned in the following content.

Content:
$content

Identify:
1. Business risks
2. Market risks
3. Regulatory risks
4. Competitive risks
5. Operational risks

Output format (JSON):
[
  {
    "risk": "Description of the risk",
    "category": "business|market|regulatory|competitive|operational",
    "severity": "high|medium|low",
    "likelihood": "high|medium|low",
    "evidence": "Supporting text from content",
    "mitigation": "Any mentioned mitigation strategies"
  }
]""",
            variables=["content"],
            description="Identify risks mentioned in content"
        ))
        
        # Opportunity identification prompt
        self.library.register(PromptTemplate(
            name="identify_opportunities",
            template="""Identify business opportunities mentioned or implied in the following content.

Content:
$content

Look for:
1. Market opportunities
2. Product/service opportunities
3. Partnership opportunities
4. Expansion opportunities
5. Innovation opportunities

Output format (JSON):
[
  {
    "opportunity": "Description",
    "category": "market|product|partnership|expansion|innovation",
    "potential_value": "high|medium|low",
    "timeframe": "immediate|short-term|long-term",
    "requirements": ["requirement1", "requirement2"],
    "evidence": "Supporting text"
  }
]""",
            variables=["content"],
            description="Identify opportunities in content"
        ))
    
    def get_prompt(self, name: str, **kwargs) -> str:
        """Get a formatted prompt by name"""
        return self.library.format(name, **kwargs)