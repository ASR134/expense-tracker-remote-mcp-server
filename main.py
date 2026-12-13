from fastmcp import FastMCP
import os
import sqlite3 # serverless RDBMS
from typing import Optional

DB_PATH = os.path.join(os.path.dirname(__file__),"expenses.db")
CATEGORIES_PATH = os.path.join(os.path.dirname(__file__),"categories.json")

mcp = FastMCP(name="Expense-server")

def init_db():

    with sqlite3.connect(DB_PATH) as c:
        c.execute("""
            CREATE TABLE IF NOT EXISTS expenses(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                amount REAL NOT NULL,
                category TEXT NOT NULL,
                subcategory TEXT DEFAULT '',
                note TEXT NOT NULL
            )
        """)

init_db()

@mcp.tool()
def add_expense(date: str, amount: float, category: str, note: str, subcategory: str = ''):
    """Add a new expense to the database"""
    with sqlite3.connect(DB_PATH) as c:
        cur = c.execute(
            "INSERT INTO expenses (date, amount, category, subcategory, note) VALUES (?, ?, ?, ?, ?)",
            (date, amount, category, subcategory, note),
        )
    return {"status": "ok", "id": cur.lastrowid}


@mcp.tool()
def list_expenses(start_date: str, end_date: str):
    """List all the expenses in the inclusive date range"""
    with sqlite3.connect(DB_PATH) as c:
        cur = c.execute(
            """
            SELECT id, date, amount, category, subcategory, note
            FROM expenses WHERE date BETWEEN ? AND ?
            ORDER BY date DESC
            """,
            (start_date, end_date)
        )
        c.commit()
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]


@mcp.tool()
def summarise(start_date: str, end_date: str, category: tuple[str,...] = ()):
    """Summarise total_amount spent according to a list of categories within the inclusive date range"""
    with sqlite3.connect(DB_PATH) as c:
        query = """
                SELECT category, SUM(amount)
                FROM expenses WHERE date BETWEEN
                ? AND ?
                """
        
        params = [start_date, end_date]

        if category:
            placeholders = ",".join("?" for _ in category)
            query += f" AND category IN ({placeholders})"
            params.extend(category)

        query += " GROUP BY category ORDER BY category"

        cur = c.execute(query, params)
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]


@mcp.tool()
def list_categories():
    """List all the distinct categories of expenses in database"""
    with sqlite3.connect(DB_PATH) as c:
        cur = c.execute(
            """
            SELECT DISTINCT category FROM expenses
            ORDER BY category
            """
        )
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]


@mcp.tool()
def search_expenses(date: Optional[str] = None, amount: Optional[str] = None, category: Optional[str] = None, note_contains: Optional[str] = None):
    """Search all the related expenses in the database"""
    query = "SELECT id, date, amount, category, subcategory, note FROM expenses WHERE 1=1"
    params = []

    if date:
        query += " AND date = ?"
        params.append(date)
    if amount is not None:
        query += " AND amount = ?"
        params.append(amount)
    if category:
        query += " AND category = ?"
        params.append(category)
    if note_contains:
        query += " AND note LIKE ?" # sqlite's LIKE is case insensitive for ASCII characters.
        params.append(f"%{note_contains}%")

    with sqlite3.connect(DB_PATH) as c:
        cur = c.execute(query, params)
        rows = cur.fetchall() # list of tuples where each tuple is a row.
        return [
            {"id": r[0], "date": r[1], "amount": r[2], "category": r[3], "subcategory": r[4], "note": r[5]}
            for r in rows
        ]


@mcp.tool()
def delete_expense(date: Optional[str] = None, amount: Optional[str] = None, category: Optional[str] = None, note_contains: Optional[str] = None, confirm_all: bool = False):
    """Delete one or more expenses from the database"""
    matches = search_expenses(date, amount, category, note_contains)

    if len(matches) == 0:
        return {"status": "not_found", "message": "No matching expense found."}

    if len(matches) == 1:
        expense_id = matches[0]["id"]
        with sqlite3.connect(DB_PATH) as c:
            c.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
            c.commit()
            return {"status": "deleted", "deleted": matches[0]}

    # multiple matches
    if not confirm_all:
        return {
            "status": "ambiguous",
            "message": f"{len(matches)} expenses match. Call again with confirm_all=True to delete all of them, or narrow the filters.",
            "candidates": matches
        }

    # confirm_all=True: delete every match
    ids = [m["id"] for m in matches]
    placeholders = ",".join("?" * len(ids))
    with sqlite3.connect(DB_PATH) as c:
        c.execute(f"DELETE FROM expenses WHERE id IN ({placeholders})", ids)
        c.commit()
        return {"status": "deleted_bulk", "count": len(matches), "deleted": matches}



@mcp.resource("expense://categories", mime_type="application/json")
def categories():

    with open(CATEGORIES_PATH,"r") as f:
        return f.read()


if __name__ == "__main__":
    mcp.run(transport="http", host="0.0.0.0", port=8000)