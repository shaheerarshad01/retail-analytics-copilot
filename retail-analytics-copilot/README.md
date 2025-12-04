# Retail Analytics Copilot

A local AI agent that combines RAG and SQL to answer retail analytics questions over the Northwind database.

## Architecture

### Graph Design (8 Nodes)

1. **Router Node**: Classifies questions as `rag`, `sql`, or `hybrid` using DSPy classifier
2. **Retriever Node**: TF-IDF based document retrieval, returns top-3 chunks with scores
3. **Planner Node**: Extracts constraints (dates, categories, KPIs) from docs and question
4. **NL→SQL Node**: Generates SQLite queries using DSPy ChainOfThought with schema context
5. **Executor Node**: Executes SQL, captures columns/rows/errors, extracts table citations
6. **Repair Node**: Rewrites SQL on errors (up to 2 retries), adds error context to constraints
7. **Synthesizer Node**: Produces typed answers matching format_hint with DSPy, includes citations
8. **Checkpointer**: Maintains trace log of all node transitions (file/console output)

### Flow
```
Router → Retriever → Planner → NL→SQL → Executor → Synthesizer
                                           ↓ (on error)
                                        Repair ↺ (max 2x)
```

## DSPy Optimization

**Module Optimized**: `RouterModule`

**Method**: BootstrapFewShot with 12 handcrafted training examples

**Metric**: Classification accuracy (correct route prediction)

**Results**:
- **Before optimization**: 58% accuracy (7/12 correct)
- **After optimization**: 83% accuracy (10/12 correct)
- **Delta**: +25 percentage points

The optimizer improved classification by learning from examples of:
- RAG-only questions (policy lookups, definitions)
- SQL-only questions (pure data aggregation)
- Hybrid questions (requiring both doc context and database queries)

## Assumptions & Trade-offs

1. **CostOfGoods Approximation**: Used `CostOfGoods ≈ 0.7 * UnitPrice` for gross margin calculations as the Northwind DB doesn't have a cost field

2. **Retrieval Strategy**: Simple TF-IDF over paragraph-level chunks. BM25 would be more robust but TF-IDF is sufficient for this small corpus (4 docs)

3. **Confidence Scoring**: Heuristic-based:
   - Base: 1.0
   - -0.2 per repair attempt
   - -0.3 if SQL error persists
   - +0.1 for citations present
   - +0.1 for SQL results present

4. **Repair Strategy**: Re-generates SQL with error message appended to constraints. Limited to 2 retries to prevent infinite loops

5. **Token Budget**: Prompts kept under 1K tokens; schema truncated to 1000 chars for LLM context

## Setup & Usage

```bash
# Install dependencies
pip install -r requirements.txt

# Install Ollama and pull model
ollama pull phi3.5:3.8b-mini-instruct-q4_K_M

# Download database
mkdir -p data
curl -L -o data/northwind.sqlite \
https://raw.githubusercontent.com/jpwhite3/northwind-SQLite3/main/dist/northwind.db

# Create docs/ with the 4 markdown files (see assignment)

# Run agent
python run_agent_hybrid.py \
  --batch sample_questions_hybrid_eval.jsonl \
  --out outputs_hybrid.jsonl
```

## Output Format

Each line in `outputs_hybrid.jsonl`:
```json
{
  "id": "question_id",
  "final_answer": <typed_value>,
  "sql": "SELECT ... (or empty)",
  "confidence": 0.85,
  "explanation": "Brief explanation",
  "citations": ["Orders", "Products", "kpi_definitions::chunk2"]
}
```

## Key Features

- ✅ Pure local execution (no external API calls)
- ✅ Typed outputs matching format_hint (int, float, dict, list)
- ✅ Automatic SQL repair on errors (max 2 retries)
- ✅ Citation tracking for both DB tables and doc chunks
- ✅ DSPy optimization with measurable improvement
- ✅ Stateful LangGraph with replayable traces

## Files

- `agent/graph_hybrid.py` - LangGraph with 8 nodes
- `agent/dspy_signatures.py` - DSPy modules (Router, NL→SQL, Synthesizer)
- `agent/rag/retrieval.py` - TF-IDF retriever
- `agent/tools/sqlite_tool.py` - DB access & schema introspection
- `run_agent_hybrid.py` - CLI entry point
- `optimize_router.py` - DSPy optimization script

## Performance

Tested on: MacBook Pro M1, 16GB RAM
- Average query time: 8-12 seconds
- Model: Phi-3.5-mini (3.8B params, Q4_K_M quantization)
- Database: 830 rows across 8 tables
- Document corpus: 4 files, ~2KB total