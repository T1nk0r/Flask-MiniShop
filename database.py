import sqlite3

def get_db_connection():
    conn = sqlite3.connect("minishop.db")
    conn.row_factory = sqlite3.Row
    return conn


def create_tables():
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT,
            price REAL NOT NULL,
            image TEXT,
            stock INTEGER DEFAULT 0
        )
    """)

    # Add category column if it doesn't exist
    cursor.execute("PRAGMA table_info(products)")
    columns = [column[1] for column in cursor.fetchall()]

    if "category" not in columns:
        cursor.execute("ALTER TABLE products ADD COLUMN category TEXT")

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_name TEXT NOT NULL,
            phone TEXT NOT NULL,
            address TEXT NOT NULL,
            payment_method TEXT DEFAULT 'Cash on Delivery',
            payment_status TEXT DEFAULT 'Pending',
            total_price REAL NOT NULL,
            status TEXT DEFAULT 'Pending',
            order_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Add payment_method column if it doesn't exist
    cursor.execute("PRAGMA table_info(orders)")
    columns = [column[1] for column in cursor.fetchall()]

    if "payment_method" not in columns:
        cursor.execute("""
            ALTER TABLE orders
            ADD COLUMN payment_method TEXT DEFAULT 'Cash on Delivery'
        """)

    # Add status column if it doesn't exist
    cursor.execute("PRAGMA table_info(orders)")
    columns = [column[1] for column in cursor.fetchall()]

    if "status" not in columns:
        cursor.execute("""
            ALTER TABLE orders
            ADD COLUMN status TEXT DEFAULT 'Pending'
        """)

    # Add payment_status column if it doesn't exist
    cursor.execute("PRAGMA table_info(orders)")
    columns = [column[1] for column in cursor.fetchall()]

    if "payment_status" not in columns:
        cursor.execute("""
            ALTER TABLE orders
            ADD COLUMN payment_status TEXT DEFAULT 'Pending'
        """)

    # Create order_items table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            price REAL NOT NULL,
            FOREIGN KEY (order_id) REFERENCES orders (id),
            FOREIGN KEY (product_id) REFERENCES products (id)
        )
    """)

    conn.commit()
    conn.close()

def add_sample_products():
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) FROM products")
    product_count = cursor.fetchone()[0]

    if product_count == 0:
        products = [
            ("Gaming Mouse", "High precision gaming mouse", 25.00, "mouse.jpg", 20),
            ("Gaming Keyboard", "Mechanical gaming keyboard", 45.00, "keyboard.jpg", 15),
            ("Gaming Headset", "Comfortable gaming headset", 35.00, "headset.jpg", 10),
            ("Gaming Monitor", "144Hz gaming monitor", 180.00, "monitor.jpg", 5),
        ]

        cursor.executemany("""
            INSERT INTO products (name, description, price, image, stock)
            VALUES (?, ?, ?, ?, ?)
        """, products)

    conn.commit()
    conn.close()