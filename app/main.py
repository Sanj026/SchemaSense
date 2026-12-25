#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Tue Feb  3 14:00:19 2026

@author: sanjana
"""


from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from app.services.answer import answer
from fastapi import Request
from secrets import compare_digest
from dotenv import load_dotenv
from sqlalchemy import create_engine, text, inspect
from app.services.connections import Registry
from contextlib import asynccontextmanager
from typing import Dict, Any, List, Optional
import os
import re
import uuid
import pandas as pd
import numpy as np
import base64
from io import StringIO

from app.llm import generate_sql_with_tracking
from app.services.explanation_service import generate_sql_explanation
from app.services.chart_relevance_service import analyze_chart_relevance
from app.services.chart_explanation_service import generate_chart_explanation
from app.services.schema_service import extract_schema
from app.services.sql_policy import validate_read_query, execute_read_query
from app.services.demo_database import demo_engine

# ------------------------------------------------------------------
# INITIALIZATION
# ------------------------------------------------------------------
load_dotenv()
ACTIVE_CONNECTIONS = Registry()


@asynccontextmanager
async def lifespan(app):
    try:
        yield
    finally:
        ACTIVE_CONNECTIONS.close()


app = FastAPI(lifespan=lifespan, title="SchemaSense API", version="1.0.0")

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.middleware("http")
async def authorize(request: Request, call_next):
    from fastapi.responses import JSONResponse
    key = os.getenv("SCHEMASENSE_API_KEY")
    if key and not compare_digest(request.headers.get("Authorization", ""), "Bearer " + key):
        return JSONResponse({"error": "Unauthorized"}, status_code=401)
    if not key and request.client and request.client.host not in {"127.0.0.1", "::1", "testclient"}:
        return JSONResponse({"error": "Set SCHEMASENSE_API_KEY for remote use"}, status_code=403)
    return await call_next(request)


# Active connections


# ------------------------------------------------------------------
# HELPER FUNCTIONS
# ------------------------------------------------------------------

def extract_tables_from_sql(sql: str) -> set:
    """Extract table names from SQL query - CASE INSENSITIVE"""
    # Match FROM and JOIN clauses, accounting for optional double quotes
    pattern = r'(?:from|join)\s+"?([a-zA-Z_][a-zA-Z0-9_]*)"?'
    tables = set(re.findall(pattern, sql, re.IGNORECASE))
    return {t.lower() for t in tables}  # Normalize to lowercase


def get_demo_schema_text(db_type: str = "sqlite") -> str:
    schema = get_demo_schema_struct()
    return "\n".join(
        f"{table}({', '.join(col['column'] for col in columns)})"
        for table, columns in schema.items()
    )


def get_demo_schema_struct() -> Dict:
    inspector = inspect(demo_engine())
    return {
        table: [{"column": col["name"], "type": str(col["type"])}
                for col in inspector.get_columns(table)]
        for table in inspector.get_table_names()
    }


def detect_db_type(connection_string: str) -> str:
    """Detect database type from connection string"""
    conn_lower = connection_string.lower()
    
    if conn_lower.startswith("postgresql://") or conn_lower.startswith("postgres://"):
        return "postgresql"
    elif conn_lower.startswith("mysql://") or conn_lower.startswith("mysql+"):
        return "mysql"
    elif conn_lower.startswith("sqlite://") or conn_lower.endswith(".db") or conn_lower.endswith(".sqlite"):
        return "sqlite"
    else:
        return "postgresql"


# ------------------------------------------------------------------
# ENDPOINTS
# ------------------------------------------------------------------

@app.get("/")
def root():
    """Health check"""
    return {
        "status": "online",
        "service": "SchemaSense API",
        "version": "1.0.0"
    }


@app.post("/connect_db")
def connect_db(payload: dict):
    """Connect to database - SUPPORTS PostgreSQL, MySQL, SQLite"""
    try:
        # DEMO DATABASE
        if payload.get("demo"):
            schema_text = get_demo_schema_text()
            schema_struct = get_demo_schema_struct()
            
            return {
                "success": True,
                "schema_text": schema_text,
                "schema_struct": schema_struct,
                "connection_id": None,
                "db_type": "sqlite"
            }
        
        # CUSTOM DATABASE
        connection_string = payload.get("connection_string", "").strip()
        if not connection_string:
            return {"success": False, "error": "Connection string is required"}
        
        db_type = detect_db_type(connection_string)
        
        # Create engine
        if db_type == "sqlite":
            engine = create_engine(connection_string)
        else:
            engine = create_engine(connection_string, connect_args={"connect_timeout": 10})
        
        # Test connection
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        
        connection_id = str(uuid.uuid4())

        
        # Extract schema
        schema_struct = extract_schema(engine)
        
        schema_lines = []
        for table_name, table_info in schema_struct.get("tables", {}).items():
            columns = table_info.get("columns", [])
            columns_str = ", ".join(columns)
            schema_lines.append(f"{table_name}({columns_str})")
        
        schema_text = "\n".join(schema_lines)
        ACTIVE_CONNECTIONS.add(connection_id, engine)
        
        return {
            "success": True,
            "connection_id": connection_id,
            "schema_text": schema_text,
            "schema_struct": schema_struct,
            "db_type": db_type
        }
    
    except Exception:
        if "engine" in locals():
            engine.dispose()
        return {"success": False, "error": "Operation failed"}


@app.post("/generate")
def generate_query(payload: dict):
    """Generate SQL from natural language"""
    question = payload.get("question", "").strip()
    connection_id = payload.get("connection_id")
    
    if not question:
        raise HTTPException(status_code=400, detail="Question is required")
    
    # Intialize database dialect detection
    db_type = "sqlite"
    
    # Get schema
    schema_text = payload.get("schema", "")
    if not schema_text:
        if connection_id:
            engine = ACTIVE_CONNECTIONS.get(connection_id)
            if engine is None:
                return {"type": "error", "error": "Expired connection"}
            # Infer dialect internally via engine
            db_type = engine.dialect.name

            schema_struct = extract_schema(engine)
            schema_lines = []
            for table_name, table_info in schema_struct.get("tables", {}).items():
                columns = table_info.get("columns", [])
                columns_str = ", ".join(columns)
                schema_lines.append(f"{table_name}({columns_str})")
            schema_text = "\n".join(schema_lines)
        else:
            schema_text = get_demo_schema_text(db_type)
            db_type = payload.get("db_type", "sqlite")
    else:
        # Fallback to payload extraction if provided for regenerating
        db_type = payload.get("db_type", "sqlite")
    
    # VALIDATE QUESTION QUALITY FIRST
    question_quality = validate_question_quality(question)
    if not question_quality["is_valid"]:
        return {
            "type": "error",
            "error": question_quality["reason"],
            "suggestions": ["Please provide a more complete question or use one of our suggestions below."]
        }

    # Set quote character for schema embedding based on db_type
    quote_char = '`' if db_type == "mysql" else '"'

    # Ensure schema uses correct quotes for this specific request if it's fallback text
    if "postgres" in db_type and "`" in schema_text:
         schema_text = schema_text.replace("`", '"')
    elif "mysql" in db_type and '"' in schema_text:
         schema_text = schema_text.replace('"', "`")

    try:
        return answer(question, schema_text, db_type, not connection_id,
                      generate_sql_with_tracking, os.getenv("SCHEMASENSE_OFFLINE") == "1")
    except Exception:
        return {"type": "error", "error": "Generation or validation failed"}


@app.post("/execute")
def execute_query(payload: dict):
    """
    Execute SQL query - FIXED SCHEMA VALIDATION
    """
    sql = payload.get("sql", "").strip()
    question = payload.get("question", "")
    connection_id = payload.get("connection_id")
    
    if not sql:
        return {"success": False, "error": "SQL query is required"}
    
    try:
        engine = ACTIVE_CONNECTIONS.get(connection_id) if connection_id else demo_engine()
        if engine is None:
            return {"success": False, "error": "Invalid or expired connection ID"}
        validate_read_query(sql, engine.dialect.name)
        data = execute_read_query(engine, sql)
        # Generate explanation
        explanation = ("Local query result" if os.getenv("SCHEMASENSE_OFFLINE") == "1" else generate_sql_explanation(sql, question))
        
        # Analyze chart relevance
        chart_info = analyze_chart_relevance(sql, data)
        
        # Generate chart explanation if relevant
        if chart_info.get("is_relevant") and os.getenv("SCHEMASENSE_OFFLINE") != "1":
            chart_info["insight"] = generate_chart_explanation(
                sql=sql,
                chart_type=chart_info.get("chart_type", "auto"),
                columns=chart_info.get("columns", []),
                row_count=len(data)
            )
        
        return {
            "success": True,
            "data": data,
            "explanation": explanation,
            "chart": chart_info
        }
    
    except Exception as e:
        return {"success": False, "error": "Operation failed"}


@app.post("/summarize_data")
def summarize_data(payload: dict):
    """PHASE 2: Generate statistical summary"""
    try:
        data = payload.get("data", [])
        
        if not data:
            return {"success": False, "error": "No data provided"}
        
        df = pd.DataFrame(data)
        
        summary = {
            "row_count": len(df),
            "column_count": len(df.columns),
            "columns": {}
        }
        
        for col in df.columns:
            col_info = {
                "dtype": str(df[col].dtype),
                "missing": int(df[col].isna().sum())
            }
            
            # Numeric columns
            if df[col].dtype in ['int64', 'float64']:
                col_info.update({
                    "min": float(df[col].min()) if not pd.isna(df[col].min()) else None,
                    "max": float(df[col].max()) if not pd.isna(df[col].max()) else None,
                    "mean": float(df[col].mean()) if not pd.isna(df[col].mean()) else None,
                })
            
            # Categorical columns
            else:
                value_counts = df[col].value_counts().head(5).to_dict()
                col_info["top_values"] = {
                    str(k): int(v) for k, v in value_counts.items()
                }
            
            summary["columns"][col] = col_info
        
        return {"success": True, "summary": summary}
    
    except Exception as e:
        return {"success": False, "error": "Operation failed"}


@app.get("/demo_preview")
def demo_preview():
    engine = demo_engine()
    schema = get_demo_schema_struct()
    tables = {
        name: {
            "columns": [col["column"] for col in columns],
            "preview": execute_read_query(engine, f'SELECT * FROM "{name}"', 5),
        }
        for name, columns in schema.items()
    }
    return {"success": True, "tables": tables}


@app.get("/suggest_queries")
def suggest_queries():
    """PHASE 2: Smart query suggestions"""
    try:
        schema = get_demo_schema_struct()
        suggestions = []
        
        for table_name, columns in list(schema.items())[:3]:
            suggestions.append({
                "question": f"Show me all {table_name}",
                "description": f"View all records from {table_name} table",
                "created_at": f"suggestion_{table_name}_all"
            })
            
            suggestions.append({
                "question": f"How many {table_name} are there?",
                "description": f"Count total records in {table_name}",
                "created_at": f"suggestion_{table_name}_count"
            })
        
        return {"success": True, "queries": suggestions[:5]}
    
    except Exception as e:
        return {"success": False, "error": "Operation failed"}


@app.post("/export_csv")
def export_csv(payload: dict):
    """PHASE 2: Export query results to CSV"""
    try:
        data = payload.get("data", [])
        if not data:
            return {"success": False, "error": "No data to export"}
        
        df = pd.DataFrame(data)
        
        csv_buffer = StringIO()
        df.to_csv(csv_buffer, index=False)
        csv_content = csv_buffer.getvalue()
        
        csv_base64 = base64.b64encode(csv_content.encode()).decode()
        
        return {
            "success": True,
            "csv_content": csv_base64,
            "filename": payload.get("filename", "query_results.csv")
        }
    
    except Exception as e:
        return {"success": False, "error": "Operation failed"}



@app.post("/regenerate_sql")
def regenerate_sql(payload: dict):
    result = generate_query(payload)
    if result.get("sql"):
        result["suggestions"] = suggestions_for(result["sql"], payload["question"])
    return result


def validate_question_quality(question: str) -> dict:
    """
    Validate if question is meaningful enough to generate SQL
    """
    # Too short
    if len(question) < 3:
        return {
            "is_valid": False,
            "reason": "Question too short. Please be more specific."
        }
    
    # Only one word and too short
    words = question.split()
    if len(words) < 1:
        return {
            "is_valid": False,
            "reason": "Empty question provided."
        }
    
    # Nonsense detection (e.g. "hhv", "abc")
    if len(words) == 1 and len(words[0]) < 4 and not words[0].lower() in ["map", "list", "all"]:
         return {
            "is_valid": False,
            "reason": "Input seems to be nonsense. Please ask a data-related question."
         }
    if len(words) < 2:
        return {
            "is_valid": False,
            "reason": "Question needs more context. Example: 'Show me all artists'"
        }
    
    # No verbs or keywords
    sql_keywords = ['average', 'maximum', 'minimum', 'total', 'mean', 'show', 'get', 'find', 'list', 'count', 'sum', 'avg', 'what', 'how', 'which']
    has_keyword = any(kw in question.lower() for kw in sql_keywords)
    
    if not has_keyword:
        return {
            "is_valid": False,
            "reason": "Question unclear. Try: 'Show...', 'Find...', 'Count...', 'What...'"
        }
    
    return {"is_valid": True}


def suggestions_for(sql, question):
    suggestions = []
    sql = sql.lower()
    
    # Missing best practices
    if "limit" not in sql.lower():
        suggestions.append("📊 Add LIMIT clause to prevent large result sets")
    
    if "select *" in sql.lower():
        suggestions.append("🎯 Consider selecting specific columns instead of SELECT *")
    
    if "where" not in sql.lower() and "group by" not in sql.lower():
        suggestions.append("🔍 Consider adding WHERE clause to filter results")
    
    # Vague question
    if len(question.split()) < 4:
        suggestions.append("💬 Try being more specific in your question for better results")
    
    return suggestions


if __name__ == "__main__":
    import uvicorn
    print("🚀 Starting SchemaSense API")
    print("📍 URL: http://localhost:8000")
    print("📖 Docs: http://localhost:8000/docs")
    uvicorn.run(app, host="127.0.0.1", port=8000)




