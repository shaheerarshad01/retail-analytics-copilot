#!/bin/bash
# Complete setup script for Retail Analytics Copilot

set -e

echo "=========================================="
echo "Retail Analytics Copilot - Setup"
echo "=========================================="

# Check Python version
echo ""
echo "[1/6] Checking Python version..."
python3 --version

# Install dependencies
echo ""
echo "[2/6] Installing Python dependencies..."
pip install -q -r requirements.txt
echo "✓ Dependencies installed"

# Download database
echo ""
echo "[3/6] Downloading Northwind database..."
mkdir -p data
if [ ! -f data/northwind.sqlite ]; then
    curl -L -o data/northwind.sqlite \
    https://raw.githubusercontent.com/jpwhite3/northwind-SQLite3/main/dist/northwind.db
    echo "✓ Database downloaded"
else
    echo "✓ Database already exists"
fi

# Create compatibility views
echo ""
echo "[4/6] Creating database views..."
sqlite3 data/northwind.sqlite <<'SQL'
CREATE VIEW IF NOT EXISTS orders AS SELECT * FROM Orders;
CREATE VIEW IF NOT EXISTS order_items AS SELECT * FROM "Order Details";
CREATE VIEW IF NOT EXISTS products AS SELECT * FROM Products;
CREATE VIEW IF NOT EXISTS customers AS SELECT * FROM Customers;
SQL
echo "✓ Views created"

# Create docs directory
echo ""
echo "[5/6] Creating document corpus..."
mkdir -p docs

# marketing_calendar.md
cat > docs/marketing_calendar.md <<'EOF'
# Northwind Marketing Calendar (1997)

## Summer Beverages 1997
- Dates: 1997-06-01 to 1997-06-30
- Notes: Focus on Beverages and Condiments.

## Winter Classics 1997
- Dates: 1997-12-01 to 1997-12-31
- Notes: Push Dairy Products and Confections for holiday gifting.
EOF

# kpi_definitions.md
cat > docs/kpi_definitions.md <<'EOF'
# KPI Definitions

## Average Order Value (AOV)
- AOV = SUM(UnitPrice * Quantity * (1 - Discount)) / COUNT(DISTINCT OrderID)

## Gross Margin
- GM = SUM((UnitPrice - CostOfGoods) * Quantity * (1 - Discount))
- If cost is missing, approximate with category-level average (document your approach).
EOF

# catalog.md
cat > docs/catalog.md <<'EOF'
# Catalog Snapshot
- Categories include Beverages, Condiments, Confections, Dairy Products, Grains/Cereals, Meat/Poultry, Produce, Seafood.
- Products map to categories as in the Northwind DB.
EOF

# product_policy.md
cat > docs/product_policy.md <<'EOF'
# Returns & Policy
- Perishables (Produce, Seafood, Dairy): 3–7 days.
- Beverages unopened: 14 days; opened: no returns.
- Non-perishables: 30 days.
EOF

echo "✓ Documents created"

# Create eval file
echo ""
echo "[6/6] Creating evaluation file..."
cat > sample_questions_hybrid_eval.jsonl <<'EOF'
{"id":"rag_policy_beverages_return_days","question":"According to the product policy, what is the return window (days) for unopened Beverages? Return an integer.","format_hint":"int"}
{"id":"hybrid_top_category_qty_summer_1997","question":"During 'Summer Beverages 1997' as defined in the marketing calendar, which product category had the highest total quantity sold? Return {category:str, quantity:int}.","format_hint":"{category:str, quantity:int}"}
{"id":"hybrid_aov_winter_1997","question":"Using the AOV definition from the KPI docs, what was the Average Order Value during 'Winter Classics 1997'? Return a float rounded to 2 decimals.","format_hint":"float"}
{"id":"sql_top3_products_by_revenue_alltime","question":"Top 3 products by total revenue all-time. Revenue uses Order Details: SUM(UnitPrice*Quantity*(1-Discount)). Return list[{product:str, revenue:float}].","format_hint":"list[{product:str, revenue:float}]"}
{"id":"hybrid_revenue_beverages_summer_1997","question":"Total revenue from the 'Beverages' category during 'Summer Beverages 1997' dates. Return a float rounded to 2 decimals.","format_hint":"float"}
{"id":"hybrid_best_customer_margin_1997","question":"Per the KPI definition of gross margin, who was the top customer by gross margin in 1997? Assume CostOfGoods is approximated by 70% of UnitPrice if not available. Return {customer:str, margin:float}.","format_hint":"{customer:str, margin:float}"}
EOF
echo "✓ Evaluation file created"

echo ""
echo "=========================================="
echo "✓ Setup complete!"
echo "=========================================="
echo ""
echo "Next steps:"
echo "1. Install Ollama from https://ollama.com"
echo "2. Run: ollama pull phi3.5:3.8b-mini-instruct-q4_K_M"
echo "3. Run the agent:"
echo "   python run_agent_hybrid.py --batch sample_questions_hybrid_eval.jsonl --out outputs_hybrid.jsonl"
echo ""
echo "Optional: Run DSPy optimization:"
echo "   python optimize_router.py"
echo ""