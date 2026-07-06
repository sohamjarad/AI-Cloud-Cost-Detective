import os
import psycopg2
from psycopg2.pool import ThreadedConnectionPool
from psycopg2.extras import RealDictCursor
import json
import sqlite3
from typing import List, Dict, Any

DATABASE_URL = os.getenv("DATABASE_URL")
_pool = None
_use_sqlite = False
_sqlite_conn = None

def init_db():
    """Initializes the database connection pool and creates schema if not present."""
    global _pool, _use_sqlite, _sqlite_conn
    
    # Check if DATABASE_URL is missing, default template, or if PG initialization fails
    is_placeholder = not DATABASE_URL or "postgresql://user:password" in DATABASE_URL
    
    if is_placeholder:
        print("Using SQLite fallback because DATABASE_URL is placeholder or empty.")
        _use_sqlite = True
    else:
        try:
            # Initialize ThreadedConnectionPool for thread safety in FastAPI endpoints
            _pool = ThreadedConnectionPool(1, 20, DATABASE_URL)
            conn = _pool.getconn()
            _pool.putconn(conn)
            _use_sqlite = False
            print("Successfully initialized PostgreSQL database pool.")
        except Exception as e:
            print(f"Failed to initialize PostgreSQL database pool ({e}). Falling back to SQLite.")
            _use_sqlite = True

    if _use_sqlite:
        try:
            # Initialize file-based SQLite database
            db_path = "cloud_cost_detective.db"
            _sqlite_conn = sqlite3.connect(db_path, check_same_thread=False)
            _sqlite_conn.row_factory = sqlite3.Row
            
            with _sqlite_conn:
                _sqlite_conn.execute("""
                    CREATE TABLE IF NOT EXISTS users (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        email TEXT UNIQUE NOT NULL,
                        password_hash TEXT NOT NULL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    );
                """)
                _sqlite_conn.execute("""
                    CREATE TABLE IF NOT EXISTS analyses (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
                        resource_group TEXT NOT NULL,
                        resources_scanned INTEGER NOT NULL,
                        issues_found INTEGER NOT NULL,
                        estimated_savings TEXT NOT NULL,
                        analysis_result TEXT NOT NULL,
                        status TEXT NOT NULL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    );
                """)
                
                # Seed test user
                cur = _sqlite_conn.cursor()
                cur.execute("SELECT 1 FROM users WHERE email = ?", ("test@example.com",))
                if not cur.fetchone():
                    default_hash = "$2b$12$BKgTHru6.RxR7e27A3yZLekJtgThzVphb0yXr2y7oKlAAJKxRRye2"
                    _sqlite_conn.execute(
                        "INSERT INTO users (email, password_hash) VALUES (?, ?)",
                        ("test@example.com", default_hash)
                    )
            print("SQLite database initialized successfully.")
            return
        except Exception as ex:
            print(f"Failed to initialize SQLite database: {ex}")
            return

    # Initialize PostgreSQL tables
    try:
        conn = _pool.getconn()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS users (
                        id SERIAL PRIMARY KEY,
                        email VARCHAR(255) UNIQUE NOT NULL,
                        password_hash VARCHAR(255) NOT NULL,
                        created_at TIMESTAMP DEFAULT NOW()
                    );
                """)
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS analyses (
                        id SERIAL PRIMARY KEY,
                        user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
                        resource_group VARCHAR(255) NOT NULL,
                        resources_scanned INTEGER NOT NULL,
                        issues_found INTEGER NOT NULL,
                        estimated_savings VARCHAR(255) NOT NULL,
                        analysis_result JSONB NOT NULL,
                        status VARCHAR(50) NOT NULL,
                        created_at TIMESTAMP DEFAULT NOW()
                    );
                """)
                cur.execute("SELECT EXISTS(SELECT 1 FROM users WHERE email = %s)", ("test@example.com",))
                user_exists = cur.fetchone()[0]
                if not user_exists:
                    default_hash = "$2b$12$BKgTHru6.RxR7e27A3yZLekJtgThzVphb0yXr2y7oKlAAJKxRRye2"
                    cur.execute(
                        "INSERT INTO users (email, password_hash) VALUES (%s, %s)",
                        ("test@example.com", default_hash)
                    )
                conn.commit()
        finally:
            _pool.putconn(conn)
    except Exception as e:
        print(f"Failed to initialize PostgreSQL tables: {e}")

def close_db():
    """Closes all database connections."""
    global _pool, _sqlite_conn
    if _pool:
        try:
            _pool.closeall()
        except Exception as e:
            print(f"Error closing PostgreSQL database pool: {e}")
        _pool = None
    if _sqlite_conn:
        try:
            _sqlite_conn.close()
        except Exception as e:
            print(f"Error closing SQLite connection: {e}")
        _sqlite_conn = None

def get_connection():
    """Acquires a connection from the pool."""
    if _pool is None:
        raise RuntimeError("Database pool is not initialized. Call init_db first.")
    return _pool.getconn()

def release_connection(conn):
    """Releases a connection back to the pool."""
    if _pool:
        _pool.putconn(conn)

# Database operation helpers

def create_user(email: str, password_hash: str) -> int:
    if _use_sqlite:
        try:
            cursor = _sqlite_conn.cursor()
            cursor.execute(
                "INSERT INTO users (email, password_hash) VALUES (?, ?)",
                (email, password_hash)
            )
            _sqlite_conn.commit()
            return cursor.lastrowid
        except Exception as e:
            print(f"SQLite create_user error: {e}")
            raise e
            
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO users (email, password_hash) VALUES (%s, %s) RETURNING id",
                (email, password_hash)
            )
            user_id = cur.fetchone()[0]
            conn.commit()
            return user_id
    finally:
        release_connection(conn)

def get_user_by_email(email: str) -> Dict[str, Any] | None:
    if _use_sqlite:
        cursor = _sqlite_conn.cursor()
        cursor.execute(
            "SELECT id, email, password_hash, created_at FROM users WHERE email = ?",
            (email,)
        )
        row = cursor.fetchone()
        if row:
            d = dict(row)
            return d
        return None

    conn = get_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                "SELECT id, email, password_hash, created_at FROM users WHERE email = %s",
                (email,)
            )
            row = cur.fetchone()
            if row:
                d = dict(row)
                if "created_at" in d and d["created_at"]:
                    d["created_at"] = d["created_at"].isoformat()
                return d
            return None
    finally:
        release_connection(conn)

def create_analysis(user_id: int, resource_group: str) -> int:
    if _use_sqlite:
        cursor = _sqlite_conn.cursor()
        cursor.execute(
            "INSERT INTO analyses (user_id, resource_group, resources_scanned, issues_found, estimated_savings, analysis_result, status) VALUES (?, ?, 0, 0, '$0.00', '{}', 'Pending')",
            (user_id, resource_group)
        )
        _sqlite_conn.commit()
        return cursor.lastrowid

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO analyses 
                (user_id, resource_group, resources_scanned, issues_found, estimated_savings, analysis_result, status)
                VALUES (%s, %s, 0, 0, '$0.00', '{}', 'Pending')
                RETURNING id
                """,
                (user_id, resource_group)
            )
            analysis_id = cur.fetchone()[0]
            conn.commit()
            return analysis_id
    finally:
        release_connection(conn)

def update_analysis(
    analysis_id: int,
    resources_scanned: int,
    issues_found: int,
    estimated_savings: str,
    analysis_result: Dict[str, Any],
    status: str
):
    if _use_sqlite:
        cursor = _sqlite_conn.cursor()
        cursor.execute(
            """
            UPDATE analyses
            SET resources_scanned = ?,
                issues_found = ?,
                estimated_savings = ?,
                analysis_result = ?,
                status = ?
            WHERE id = ?
            """,
            (resources_scanned, issues_found, estimated_savings, json.dumps(analysis_result), status, analysis_id)
        )
        _sqlite_conn.commit()
        return

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE analyses
                SET resources_scanned = %s,
                    issues_found = %s,
                    estimated_savings = %s,
                    analysis_result = %s,
                    status = %s
                WHERE id = %s
                """,
                (resources_scanned, issues_found, estimated_savings, json.dumps(analysis_result), status, analysis_id)
            )
            conn.commit()
    finally:
        release_connection(conn)

def update_analysis_status(analysis_id: int, status: str):
    if _use_sqlite:
        cursor = _sqlite_conn.cursor()
        cursor.execute(
            "UPDATE analyses SET status = ? WHERE id = ?",
            (status, analysis_id)
        )
        _sqlite_conn.commit()
        return

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE analyses SET status = %s WHERE id = %s",
                (status, analysis_id)
            )
            conn.commit()
    finally:
        release_connection(conn)

def get_analysis(analysis_id: int) -> Dict[str, Any] | None:
    if _use_sqlite:
        cursor = _sqlite_conn.cursor()
        cursor.execute(
            "SELECT id, user_id, resource_group, resources_scanned, issues_found, estimated_savings, analysis_result, status, created_at FROM analyses WHERE id = ?",
            (analysis_id,)
        )
        row = cursor.fetchone()
        if row:
            d = dict(row)
            if isinstance(d["analysis_result"], str):
                d["analysis_result"] = json.loads(d["analysis_result"])
            return d
        return None

    conn = get_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                "SELECT id, user_id, resource_group, resources_scanned, issues_found, estimated_savings, analysis_result, status, created_at FROM analyses WHERE id = %s",
                (analysis_id,)
            )
            row = cur.fetchone()
            if row:
                d = dict(row)
                if isinstance(d["analysis_result"], str):
                    d["analysis_result"] = json.loads(d["analysis_result"])
                elif isinstance(d["analysis_result"], dict):
                    pass
                if "created_at" in d and d["created_at"]:
                    d["created_at"] = d["created_at"].isoformat()
                return d
            return None
    finally:
        release_connection(conn)

def get_analyses_by_user(user_id: int) -> List[Dict[str, Any]]:
    if _use_sqlite:
        cursor = _sqlite_conn.cursor()
        cursor.execute(
            "SELECT id, user_id, resource_group, resources_scanned, issues_found, estimated_savings, analysis_result, status, created_at FROM analyses WHERE user_id = ? ORDER BY created_at DESC",
            (user_id,)
        )
        rows = cursor.fetchall()
        results = []
        for row in rows:
            d = dict(row)
            if isinstance(d["analysis_result"], str):
                d["analysis_result"] = json.loads(d["analysis_result"])
            results.append(d)
        return results

    conn = get_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                "SELECT id, user_id, resource_group, resources_scanned, issues_found, estimated_savings, analysis_result, status, created_at FROM analyses WHERE user_id = %s ORDER BY created_at DESC",
                (user_id,)
            )
            rows = cur.fetchall()
            results = []
            for row in rows:
                d = dict(row)
                if isinstance(d["analysis_result"], str):
                    d["analysis_result"] = json.loads(d["analysis_result"])
                elif isinstance(d["analysis_result"], dict):
                    pass
                if "created_at" in d and d["created_at"]:
                    d["created_at"] = d["created_at"].isoformat()
                results.append(d)
            return results
    finally:
        release_connection(conn)
