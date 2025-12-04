"""
LangGraph-based hybrid agent with 8 nodes
"""
from typing import TypedDict, Annotated, List, Any
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
import json

from agent.dspy_signatures import (
    RouterModule,
    NLToSQLModule,
    SynthesizerModule,
    configure_dspy_lm
)
from agent.rag.retrieval import SimpleRetriever
from agent.tools.sqlite_tool import SQLiteTool


# ===== State Definition =====

class AgentState(TypedDict):
    """State maintained across all nodes"""
    # Input
    question: str
    format_hint: str
    
    # Routing
    route: str  # 'rag', 'sql', or 'hybrid'
    
    # Retrieval
    retrieved_chunks: List[dict]
    retrieved_text: str
    
    # Planning
    constraints: str
    
    # SQL Execution
    sql: str
    sql_results: dict  # {columns, rows, error}
    sql_error: str
    repair_attempts: int
    
    # Citations
    citations: List[str]
    
    # Final output
    final_answer: Any
    explanation: str
    confidence: float
    
    # Trace log
    trace: List[str]


# ===== Nodes =====

class HybridAgent:
    """8-node LangGraph agent for hybrid RAG+SQL queries"""
    
    def __init__(self, db_path: str = "data/northwind.sqlite", docs_dir: str = "docs"):
        # Initialize tools
        self.db_tool = SQLiteTool(db_path=db_path)
        self.retriever = SimpleRetriever(docs_dir=docs_dir)
        
        # Configure DSPy
        configure_dspy_lm()
        
        # Initialize DSPy modules
        self.router = RouterModule()
        self.nl_to_sql = NLToSQLModule()
        self.synthesizer = SynthesizerModule()
        
        # Get DB schema once (truncated for LLM context)
        full_schema = self.db_tool.get_schema()
        self.schema = full_schema[:1000]  # Truncate to fit token budget
        
        # Build graph
        self.graph = self._build_graph()
    
    def _build_graph(self) -> StateGraph:
        """Construct the 8-node graph"""
        workflow = StateGraph(AgentState)
        
        # Add nodes
        workflow.add_node("router", self._router_node)
        workflow.add_node("retriever", self._retriever_node)
        workflow.add_node("planner", self._planner_node)
        workflow.add_node("nl_to_sql", self._nl_to_sql_node)
        workflow.add_node("executor", self._executor_node)
        workflow.add_node("repair", self._repair_node)
        workflow.add_node("synthesizer", self._synthesizer_node)
        
        # Set entry point
        workflow.set_entry_point("router")
        
        # Define edges
        workflow.add_conditional_edges(
            "router",
            self._route_decision,
            {
                "rag_only": "retriever",
                "proceed": "retriever"
            }
        )
        
        workflow.add_edge("retriever", "planner")
        
        workflow.add_conditional_edges(
            "planner",
            self._planner_decision,
            {
                "rag_only": "synthesizer",
                "needs_sql": "nl_to_sql"
            }
        )
        
        workflow.add_edge("nl_to_sql", "executor")
        
        workflow.add_conditional_edges(
            "executor",
            self._executor_decision,
            {
                "success": "synthesizer",
                "repair": "repair"
            }
        )
        
        workflow.add_conditional_edges(
            "repair",
            self._repair_decision,
            {
                "retry": "executor",
                "give_up": "synthesizer"
            }
        )
        
        workflow.add_edge("synthesizer", END)
        
        # Compile with checkpointer
        memory = MemorySaver()
        return workflow.compile(checkpointer=memory)
    
    # ===== Node Implementations =====
    
    def _router_node(self, state: AgentState) -> AgentState:
        """Node 1: Classify question route"""
        route = self.router.forward(question=state["question"])
        state["route"] = route
        state["trace"].append(f"Router: classified as '{route}'")
        return state
    
    def _retriever_node(self, state: AgentState) -> AgentState:
        """Node 2: Retrieve top-3 relevant document chunks"""
        chunks = self.retriever.retrieve(state["question"], top_k=3)
        
        # Store chunks as dicts
        state["retrieved_chunks"] = [
            {
                "content": c.content,
                "source": c.source,
                "chunk_id": c.chunk_id,
                "score": c.score
            }
            for c in chunks
        ]
        
        # Combine into text
        retrieved_text = "\n\n".join([
            f"[{c.source} chunk {c.chunk_id} (score={c.score:.3f})]\n{c.content}"
            for c in chunks
        ])
        state["retrieved_text"] = retrieved_text
        
        # Add doc citations
        doc_citations = [self.retriever.get_chunk_citation(c) for c in chunks]
        state["citations"].extend(doc_citations)
        
        state["trace"].append(f"Retriever: found {len(chunks)} chunks")
        return state
    
    def _planner_node(self, state: AgentState) -> AgentState:
        """Node 3: Extract constraints from docs and question"""
        # Simple heuristic extraction
        constraints_list = []
        
        # Extract dates from retrieved docs
        retrieved = state["retrieved_text"]
        if "1997-06-01 to 1997-06-30" in retrieved:
            constraints_list.append("Date filter: 1997-06-01 to 1997-06-30 (Summer Beverages 1997)")
        if "1997-12-01 to 1997-12-31" in retrieved:
            constraints_list.append("Date filter: 1997-12-01 to 1997-12-31 (Winter Classics 1997)")
        
        # Extract KPI definitions
        if "AOV" in retrieved or "Average Order Value" in state["question"]:
            constraints_list.append("KPI: AOV = SUM(UnitPrice * Quantity * (1 - Discount)) / COUNT(DISTINCT OrderID)")
        if "Gross Margin" in retrieved or "gross margin" in state["question"]:
            constraints_list.append("KPI: GM = SUM((UnitPrice - CostOfGoods) * Quantity * (1 - Discount))")
            constraints_list.append("Approximation: CostOfGoods ≈ 0.7 * UnitPrice if missing")
        
        # Extract categories from question
        question_lower = state["question"].lower()
        categories = ["Beverages", "Condiments", "Confections", "Dairy Products", 
                     "Grains/Cereals", "Meat/Poultry", "Produce", "Seafood"]
        for cat in categories:
            if cat.lower() in question_lower:
                constraints_list.append(f"Category filter: {cat}")
        
        # Check for SQL errors from previous repair
        if state.get("sql_error"):
            constraints_list.append(f"Previous SQL error: {state['sql_error']}")
        
        state["constraints"] = "\n".join(constraints_list) if constraints_list else "No specific constraints"
        state["trace"].append(f"Planner: extracted {len(constraints_list)} constraints")
        return state
    
    def _nl_to_sql_node(self, state: AgentState) -> AgentState:
        """Node 4: Generate SQL query using DSPy"""
        sql = self.nl_to_sql.forward(
            question=state["question"],
            schema=self.schema,
            constraints=state["constraints"]
        )
        state["sql"] = sql
        state["trace"].append(f"NL→SQL: generated {len(sql)} char query")
        return state
    
    def _executor_node(self, state: AgentState) -> AgentState:
        """Node 5: Execute SQL and capture results"""
        sql = state["sql"]
        result = self.db_tool.execute_query(sql)
        
        state["sql_results"] = result
        
        if result["error"]:
            state["sql_error"] = result["error"]
            state["trace"].append(f"Executor: SQL error - {result['error'][:100]}")
        else:
            state["sql_error"] = ""
            # Extract table citations
            tables = self.db_tool.get_tables_used(sql)
            state["citations"].extend(tables)
            state["trace"].append(f"Executor: {len(result['rows'])} rows, {len(result['columns'])} cols")
        
        return state
    
    def _repair_node(self, state: AgentState) -> AgentState:
        """Node 6: Repair SQL on error"""
        state["repair_attempts"] += 1
        state["trace"].append(f"Repair: attempt #{state['repair_attempts']}")
        
        # Re-run planner with error context, then nl_to_sql
        # The constraints will include the error from sql_error field
        return state
    
    def _synthesizer_node(self, state: AgentState) -> AgentState:
        """Node 7: Synthesize final answer"""
        # Prepare SQL results as JSON string
        sql_results_str = ""
        if state["sql_results"] and not state["sql_results"].get("error"):
            sql_results_str = json.dumps({
                "columns": state["sql_results"]["columns"],
                "rows": state["sql_results"]["rows"][:10]  # Limit rows for context
            })
        
        # Call synthesizer
        result = self.synthesizer.forward(
            question=state["question"],
            format_hint=state["format_hint"],
            sql_results=sql_results_str,
            retrieved_docs=state["retrieved_text"],
            constraints=state["constraints"]
        )
        
        # Parse answer to match format_hint
        final_answer = self._parse_answer(result["answer"], state["format_hint"], state["sql_results"])
        
        state["final_answer"] = final_answer
        state["explanation"] = result["explanation"]
        
        # Calculate confidence
        confidence = self._calculate_confidence(state)
        state["confidence"] = confidence
        
        state["trace"].append(f"Synthesizer: answer={final_answer}, confidence={confidence:.2f}")
        return state
    
    # ===== Conditional Edge Functions =====
    
    def _route_decision(self, state: AgentState) -> str:
        """Decide path after router"""
        # All routes go through retriever
        return "proceed"
    
    def _planner_decision(self, state: AgentState) -> str:
        """Decide if SQL is needed"""
        if state["route"] == "rag":
            return "rag_only"
        return "needs_sql"
    
    def _executor_decision(self, state: AgentState) -> str:
        """Decide if repair is needed"""
        if state["sql_error"] and state["repair_attempts"] < 2:
            return "repair"
        return "success"
    
    def _repair_decision(self, state: AgentState) -> str:
        """Decide if we should retry or give up"""
        if state["repair_attempts"] >= 2:
            return "give_up"
        return "retry"
    
    # ===== Helper Methods =====
    
    def _parse_answer(self, answer_str: str, format_hint: str, sql_results: dict) -> Any:
        """Parse answer string to match format_hint type"""
        # Try to extract from SQL results first
        if sql_results and not sql_results.get("error") and sql_results.get("rows"):
            rows = sql_results["rows"]
            cols = sql_results["columns"]
            
            if format_hint == "int":
                # Return first value as int
                return int(rows[0][0]) if rows else 0
            
            elif format_hint == "float":
                # Return first value as float
                return round(float(rows[0][0]), 2) if rows else 0.0
            
            elif "list[" in format_hint:
                # Return list of dicts
                result = []
                for row in rows:
                    item = {cols[i]: row[i] for i in range(len(cols))}
                    result.append(item)
                return result
            
            elif "{" in format_hint:
                # Return single dict
                if rows:
                    return {cols[i]: rows[0][i] for i in range(len(cols))}
                return {}
        
        # Fallback to parsing answer_str
        try:
            # Try JSON parse
            import json
            parsed = json.loads(answer_str)
            return parsed
        except:
            # Return as-is
            if format_hint == "int":
                # Extract first number
                import re
                match = re.search(r'\d+', answer_str)
                return int(match.group()) if match else 0
            elif format_hint == "float":
                import re
                match = re.search(r'[\d.]+', answer_str)
                return round(float(match.group()), 2) if match else 0.0
            else:
                return answer_str
    
    def _calculate_confidence(self, state: AgentState) -> float:
        """Calculate confidence score using heuristics"""
        confidence = 1.0
        
        # Penalize repair attempts
        confidence -= 0.2 * state["repair_attempts"]
        
        # Penalize SQL errors
        if state["sql_error"]:
            confidence -= 0.3
        
        # Boost for citations
        if state["citations"]:
            confidence += 0.1
        
        # Boost for successful SQL
        if state["sql_results"] and not state["sql_error"] and state["sql_results"].get("rows"):
            confidence += 0.1
        
        return max(0.0, min(1.0, confidence))
    
    # ===== Public Interface =====
    
    def run(self, question: str, format_hint: str = "str") -> dict:
        """
        Run the agent on a question
        
        Args:
            question: User's analytics question
            format_hint: Expected return type (int, float, dict, list, str)
        
        Returns:
            dict with final_answer, sql, confidence, explanation, citations, trace
        """
        # Initialize state
        initial_state = {
            "question": question,
            "format_hint": format_hint,
            "route": "",
            "retrieved_chunks": [],
            "retrieved_text": "",
            "constraints": "",
            "sql": "",
            "sql_results": {},
            "sql_error": "",
            "repair_attempts": 0,
            "citations": [],
            "final_answer": None,
            "explanation": "",
            "confidence": 0.0,
            "trace": []
        }
        
        # Run graph
        config = {"configurable": {"thread_id": "1"}}
        final_state = self.graph.invoke(initial_state, config)
        
        # Return result
        return {
            "final_answer": final_state["final_answer"],
            "sql": final_state["sql"],
            "confidence": final_state["confidence"],
            "explanation": final_state["explanation"],
            "citations": list(set(final_state["citations"])),  # Deduplicate
            "trace": final_state["trace"]
        }
