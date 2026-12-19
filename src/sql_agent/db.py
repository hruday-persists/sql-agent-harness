from pathlib import Path
import sqlite3

def init_db(db_path: Path) -> None:
    #make sure the folder exists
    db_path.parent.mkdir(parents=True,exist_ok=True)

    #open or create the sqlite database file
    conn = sqlite3.connect(db_path)

    try:
        cur = conn.cursor()

        #3. Turn on foreign key enforcement
        cur.execute("PRAGMA foreign_keys=ON;")

        #4 create the first table

        cur.execute (""" 
            CREATE TABLE IF NOT EXISTS customers(
           id INTEGER PRIMARY KEY,
           name TEXT NOT NULL,
           city TEXT NOT NULL,
           signup_date TEXT NOT NULL  
            );
            """)
        
        cur.execute(""" 
            CREATE TABLE IF NOT EXISTS products(
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            unit_price REAL NOT NULL
            );""")
        
        cur.execute("""
            CREATE TABLE IF NOT EXISTS orders(
            id INTEGER PRIMARY KEY,
            customer_id INTEGER NOT NULL,
            order_date TEXT NOT NULL,
            status TEXT NOT NULL,
            discount_pct REAL,
            FOREIGN KEY(customer_id) REFERENCES customers(id)
            ); """)
        
        cur.execute("""
            CREATE TABLE IF NOT EXISTS order_items(
                id INTEGER PRIMARY KEY,
                order_id INTEGER NOT NULL,
                product_id INTEGER NOT NULL,
                quantity INTEGER NOT NULL,
                FOREIGN KEY(order_id) REFERENCES orders(id)
                FOREIGN KEY(product_id) REFERENCES products(id)
            ); """)
        customers = [
            (1, "Aarav Sharma", "Hyderabad", "2025-01-10"),
            (2, "Diya Patel", "Bengaluru", "2025-02-14"),
            (3, "Rohan Verma", "Hyderabad", "2025-03-05"),
            (4, "Meera Nair", "Kochi", "2025-04-20"),
            (5, "Kabir Rao", "Pune", "2025-05-12"),
            (6, "Sneha Reddy", "Chennai", "2025-06-01"),  # Trap: zero orders
        ]
        cur.executemany(
            "INSERT OR IGNORE INTO customers (id, name, city, signup_date) VALUES (?, ?, ?, ?);",
            customers,
        )

        products = [
            (1, "Mechanical Keyboard", "Electronics", 4500.0),
            (2, "USB-C Hub", "Accessories", 1800.0),
            (3, "Noise Cancelling Headphones", "Electronics", 8999.0),
            (4, "Laptop Stand", "Accessories", 1200.0),
            (5, "Designing Data-Intensive Apps", "Books", 2400.0),
            (6, "Python Tricks", "Books", 950.0),
        ]
        cur.executemany(
            "INSERT OR IGNORE INTO products (id, name, category, unit_price) VALUES (?, ?, ?, ?);",
            products,
        )

        orders = [
            (1, 1, "2025-02-01", "completed", 10.0),
            (2, 1, "2025-03-15", "completed", None),
            (3, 2, "2025-03-20", "completed", 15.0),
            (4, 2, "2025-04-10", "cancelled", 5.0),
            (5, 3, "2025-04-18", "completed", None),
            (6, 3, "2025-05-02", "pending", 20.0),
            (7, 4, "2025-05-14", "completed", 0.0),
            (8, 4, "2025-06-01", "cancelled", None),
            (9, 5, "2025-06-12", "completed", 10.0),
            (10, 5, "2025-06-25", "pending", None),
        ]
        cur.executemany(
            "INSERT OR IGNORE INTO orders (id, customer_id, order_date, status, discount_pct) VALUES (?, ?, ?, ?, ?);",
            orders,
        )

        order_items = [
            (1, 1, 1, 1),
            (2, 1, 2, 2),
            (3, 2, 5, 1),
            (4, 3, 3, 1),
            (5, 3, 4, 1),
            (6, 4, 1, 1),
            (7, 5, 2, 3),
            (8, 5, 6, 2),
            (9, 6, 3, 1),
            (10, 7, 4, 2),
            (11, 7, 5, 1),
            (12, 8, 6, 1),
            (13, 9, 1, 2),
            (14, 9, 3, 1),
            (15, 10, 2, 1),
        ]
        cur.executemany(
            "INSERT OR IGNORE INTO order_items (id, order_id, product_id, quantity) VALUES (?, ?, ?, ?);",
            order_items,
        )
        #save everything to disk
        conn.commit()
    finally:
        #Always close the file  handle 
        conn.close()


def get_schema_summary(db_path: Path) -> str:
    uri = f"{db_path.resolve().as_uri()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    try:
        cur = conn.cursor()
        tables = [
            row[0]
            for row in cur.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name;"
            ).fetchall()
        ]

        lines = []
        for table in tables:
            cols = cur.execute(f"PRAGMA table_info({table});").fetchall()
            col_defs = [
                f"{col[1]} {col[2]}" + (" PK" if col[5] else "")
                for col in cols
            ]
            lines.append(f"TABLE {table} ({', '.join(col_defs)})")

            fks = cur.execute(f"PRAGMA foreign_key_list({table});").fetchall()
            for fk in fks:
                lines.append(f"  FK: {table}.{fk[3]} -> {fk[2]}.{fk[4]}")

        return "\n".join(lines)
    finally:
        conn.close()

def execute_readonly(db_path: Path, sql: str) -> tuple[list[str], list[tuple]]:
    uri = f"{db_path.resolve().as_uri()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    try:
        cur = conn.cursor()
        cur.execute(sql)
        columns = [col[0] for col in cur.description] if cur.description else []
        rows = cur.fetchall()
        return columns,rows
    finally:
        conn.close