"""
DSPy signatures and modules for the hybrid agent
"""
import dspy
from typing import Literal


# ===== Signatures =====

class RouteClassifier(dspy.Signature):
    """Classify question into rag, sql, or hybrid route"""
    question = dspy.InputField(desc="User's analytics question")
    route = dspy.OutputField(
        desc="One of: 'rag' (lookup policy/definition), 'sql' (pure data query), 'hybrid' (needs both docs and data)"
    )


class NLToSQL(dspy.Signature):
    """Generate SQL query from natural language"""
    question = dspy.InputField(desc="User's question")
    db_schema = dspy.InputField(desc="Database schema information")
    constraints = dspy.InputField(desc="Additional constraints from documents (dates, filters, KPIs)")
    sql = dspy.OutputField(desc="SQLite query to answer the question")


class Synthesizer(dspy.Signature):
    """Synthesize final answer from SQL results and documents"""
    question = dspy.InputField(desc="Original user question")
    format_hint = dspy.InputField(desc="Expected output type (int, float, dict, list)")
    sql_results = dspy.InputField(desc="Results from SQL query execution (JSON)")
    retrieved_docs = dspy.InputField(desc="Retrieved document chunks")
    constraints = dspy.InputField(desc="Extracted constraints from planner")
    answer = dspy.OutputField(desc="Final answer matching format_hint")
    explanation = dspy.OutputField(desc="Brief explanation of how answer was derived")


# ===== Modules =====

class RouterModule(dspy.Module):
    """Routes questions to rag, sql, or hybrid paths"""
    
    def __init__(self):
        super().__init__()
        self.classify = dspy.ChainOfThought(RouteClassifier)
    
    def forward(self, question: str) -> str:
        """
        Returns: 'rag', 'sql', or 'hybrid'
        """
        result = self.classify(question=question)
        route = result.route.lower().strip()
        
        # Normalize route
        if route not in ['rag', 'sql', 'hybrid']:
            # Default to hybrid if unclear
            route = 'hybrid'
        
        return route


class NLToSQLModule(dspy.Module):
    """Converts natural language to SQL using schema and constraints"""
    
    def __init__(self):
        super().__init__()
        self.generate = dspy.ChainOfThought(NLToSQL)
    
    def forward(self, question: str, schema: str, constraints: str = "") -> str:
        """
        Returns: SQL query string
        """
        result = self.generate(
            question=question,
            db_schema=schema,
            constraints=constraints or "No additional constraints"
        )
        
        # Extract SQL (remove markdown if present)
        sql = result.sql.strip()
        
        # Clean up markdown code blocks
        if sql.startswith("```"):
            lines = sql.split("\n")
            # Remove first and last lines if they're markdown markers
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].startswith("```"):
                lines = lines[:-1]
            sql = "\n".join(lines).strip()
        
        return sql


class SynthesizerModule(dspy.Module):
    """Synthesizes final answer from all available information"""
    
    def __init__(self):
        super().__init__()
        self.synthesize = dspy.ChainOfThought(Synthesizer)
    
    def forward(
        self,
        question: str,
        format_hint: str,
        sql_results: str = "",
        retrieved_docs: str = "",
        constraints: str = ""
    ) -> dict:
        """
        Returns: dict with 'answer' and 'explanation'
        """
        result = self.synthesize(
            question=question,
            format_hint=format_hint,
            sql_results=sql_results or "No SQL results",
            retrieved_docs=retrieved_docs or "No retrieved documents",
            constraints=constraints or "No constraints"
        )
        
        return {
            "answer": result.answer,
            "explanation": result.explanation
        }


# ===== Helper Functions =====

def configure_dspy_lm(model_name: str = "ollama/phi3.5:3.8b-mini-instruct-q4_K_M"):
    """Configure DSPy to use Ollama model"""
    # Ensure model name has ollama/ prefix if using dspy.LM with Ollama
    if not model_name.startswith("ollama/") and not model_name.startswith("openai/"):
        model_name = f"ollama/{model_name}"
        
    lm = dspy.LM(
        model=model_name,
        max_tokens=1000,
        temperature=0.1,
        api_base="http://localhost:11434"
    )
    dspy.settings.configure(lm=lm)
    return lm
