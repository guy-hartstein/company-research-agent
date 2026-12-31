from langchain_core.messages import AIMessage

from ...classes import ResearchState
from ...prompts import ACQUISITION_ANALYST_QUERY_PROMPT
from ...llm import LLMConfig
from .base import BaseResearcher


class AcquisitionAnalyst(BaseResearcher):
    def __init__(self, tavily_api_key: str | None = None, llm_config: LLMConfig | None = None) -> None:
        super().__init__(tavily_api_key, llm_config)
        self.analyst_type = "acquisition_analyzer"

    async def analyze(self, state: ResearchState):
        """Research the company as an acquisition target and yield events"""
        company = state.get('company', 'Unknown Company')
        
        # Generate search queries and yield events
        queries = []
        async for event in self.generate_queries(state, ACQUISITION_ANALYST_QUERY_PROMPT):
            yield event
            if event.get("type") == "queries_complete":
                queries = event.get("queries", [])
        
        # Log subqueries
        subqueries_msg = "🔍 Subqueries for acquisition analysis:\n" + "\n".join([f"• {query}" for query in queries])
        state.setdefault('messages', []).append(AIMessage(content=subqueries_msg))
        
        # Start with site scrape data
        acquisition_data = dict(state.get('site_scrape', {}))
        
        # Search and merge documents, yielding events
        documents = {}
        async for event in self.search_documents(state, queries):
            yield event
            if event.get("type") == "search_complete":
                documents = event.get("merged_docs", {})
        
        acquisition_data.update(documents)
        
        # Update state
        completion_msg = f"🤝 Acquisition Analyst found {len(acquisition_data)} documents for {company}"
        state.setdefault('messages', []).append(AIMessage(content=completion_msg))
        state['acquisition_data'] = acquisition_data
        
        yield {"type": "analysis_complete", "data_type": "acquisition_data", "count": len(acquisition_data)}
        yield {'message': [completion_msg], 'acquisition_data': acquisition_data}

    async def run(self, state: ResearchState):
        """Run analysis and yield all events"""
        result = None
        async for event in self.analyze(state):
            yield event
            if "message" in event or "acquisition_data" in event:
                result = event
        yield result or {}
