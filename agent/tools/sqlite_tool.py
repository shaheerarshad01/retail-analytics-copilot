"""
SQLite tool for Northwind database access
"""
import sqlite3
from typing import Dict, List, Any, Optional
from pathlib import Path


class SQLiteTool:
    """Tool for executing SQL queries against Northwind database"""
    
    def __init__(self, db_path: str = "data/northwind.sqlite"):
        self.db_path = Path(db_path)
        if not self.db_path.exists():
            raise FileNotFoundError(f"Database not found at {db_path}")
    
    def get_schema(self) -> str:
        """Get database schema information"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Get all tables
        cursor.execute("""
            SELECT name FROM sqlite_master 
            WHERE type='table' AND name NOT LIKE 'sqlite_%'
            ORDER BY name
        """)
        tables = [row[0] for row in cursor.fetchall()]
        
        schema_info = []
        for table in tables:
            # Get column info
            # Quote table name to handle spaces (e.g. "Order Details")
            cursor.execute(f'PRAGMA table_info("{table}")')
            columns = cursor.fetchall()
            col_defs = [f"{col[1]} {col[2]}" for col in columns]
            schema_info.append(f"{table}({', '.join(col_defs)})")
        
        conn.close()
        return "\n".join(schema_info)
    
    def execute_query(self, sql: str) -> Dict[str, Any]:
        """
        Execute SQL query and return results
        
        Returns:
            Dict with keys: columns, rows, error
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute(sql)
            
            columns = [desc[0] for desc in cursor.description] if cursor.description else []
            rows = cursor.fetchall()
            
            conn.close()
            
            return {
                "columns": columns,
                "rows": rows,
                "error": None
            }
        except Exception as e:
            return {
                "columns": [],
                "rows": [],
                "error": str(e)
            }
    
    def get_tables_used(self, sql: str) -> List[str]:
        """Extract table names from SQL query"""
        sql_upper = sql.upper()
        tables = []
        
        # Common Northwind tables
        known_tables = [
            "Orders", "Order Details", "Products", "Customers",
            "Categories", "Suppliers", "Employees", "Shippers"
        ]
        
        for table in known_tables:
            if table.upper() in sql_upper or table.upper().replace(" ", "") in sql_upper:
                tables.append(table)
        
        return list(set(tables))