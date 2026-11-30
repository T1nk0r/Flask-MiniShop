import os
import requests
from dotenv import load_dotenv

from flask import Flask, render_template, abort, session, redirect, url_for, request

load_dotenv()
def send_telegram_message(message):
    bot_token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")

    if not bot_token or not chat_id:
        print("Telegram configuration is missing.")
        return False

    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"

    try:
        response = requests.post(
            url,
            data={
                "chat_id": chat_id,
                "text": message
            },
            timeout=10
        )

        response.raise_for_status()
        print("Telegram notification sent successfully!")
        return True

    except requests.exceptions.RequestException as e:
        print(f"Telegram notification failed: {e}")
        return False
from flask import request, redirect, url_for
from database import create_tables, add_sample_products, get_db_connection

app = Flask(__name__)
app.secret_key = "minishop-secret-key-change-later"

# Initialize database
create_tables()
add_sample_products()

@app.route("/")
def home():
    search_query = request.args.get("search", "")
    selected_category = request.args.get("category", "")
    sort_by = request.args.get("sort", "newest")

    # Allowed sorting options
    sort_options = {
        "newest": "id DESC",
        "price_low": "price ASC",
        "price_high": "price DESC",
        "name_az": "name ASC"
    }

    # Default to newest if invalid sorting option
    order_by = sort_options.get(sort_by, "id DESC")

    conn = get_db_connection()

    query = "SELECT * FROM products WHERE 1=1"
    params = []

    if search_query:
        query += " AND name LIKE ?"
        params.append("%" + search_query + "%")

    if selected_category:
        query += " AND category = ?"
        params.append(selected_category)

    query += " ORDER BY " + order_by

    products = conn.execute(query, params).fetchall()

    categories = conn.execute(
        "SELECT DISTINCT category FROM products "
        "WHERE category IS NOT NULL AND category != ''"
    ).fetchall()

    conn.close()

    return render_template(
        "index.html",
        products=products,
        search_query=search_query,
        categories=categories,
        selected_category=selected_category,
        sort_by=sort_by
    )

@app.route("/product/<int:product_id>")
def product_detail(product_id):
    conn = get_db_connection()

    product = conn.execute(
        "SELECT * FROM products WHERE id = ?",
        (product_id,)
    ).fetchone()

    conn.close()

    if product is None:
        abort(404)

    return render_template(
        "product_detail.html",
        product=product
    )


@app.route("/add_to_cart/<int:product_id>", methods=["POST"])

def add_to_cart(product_id):
    conn = get_db_connection()

    product = conn.execute(
        "SELECT * FROM products WHERE id = ?",
        (product_id,)
    ).fetchone()

    conn.close()

    if product is None:
        abort(404)

    quantity = int(request.form.get("quantity", 1))

    if quantity < 1:
        quantity = 1

    if quantity > product["stock"]:
        quantity = product["stock"]

    cart = session.get("cart", {})
    product_id_string = str(product_id)

    if product_id_string in cart:
        cart[product_id_string] += quantity
    else:
        cart[product_id_string] = quantity

    session["cart"] = cart

    return redirect(url_for("cart"))

@app.route("/cart")
def cart():
    cart_items = session.get("cart", {})

    products = []
    total_price = 0

    conn = get_db_connection()

    for product_id, quantity in cart_items.items():
        product = conn.execute(
            "SELECT * FROM products WHERE id = ?",
            (product_id,)
        ).fetchone()

        if product:
            item_total = product["price"] * quantity
            total_price += item_total

            products.append({
                "product": product,
                "quantity": quantity,
                "item_total": item_total
            })

    conn.close()

    return render_template(
        "cart.html",
        products=products,
        total_price=total_price
    )
@app.route("/update_cart/<int:product_id>", methods=["POST"])
def update_cart(product_id):
    cart_items = session.get("cart", {})
    quantity = int(request.form.get("quantity", 1))

    conn = get_db_connection()
    product = conn.execute(
        "SELECT * FROM products WHERE id = ?",
        (product_id,)
    ).fetchone()
    conn.close()

    if product:
        if quantity <= 0:
            cart_items.pop(str(product_id), None)
        elif quantity <= product["stock"]:
            cart_items[str(product_id)] = quantity

    session["cart"] = cart_items

    return redirect(url_for("cart"))


@app.route("/remove_from_cart/<int:product_id>", methods=["POST"])
def remove_from_cart(product_id):
    cart_items = session.get("cart", {})
    cart_items.pop(str(product_id), None)

    session["cart"] = cart_items

    return redirect(url_for("cart"))

@app.route("/checkout", methods=["GET", "POST"])
def checkout():
    cart_items = session.get("cart", {})

    if not cart_items:
        return redirect(url_for("home"))

    products = []
    total_price = 0

    conn = get_db_connection()

    for product_id, quantity in cart_items.items():
        product = conn.execute(
            "SELECT * FROM products WHERE id = ?",
            (product_id,)
        ).fetchone()

        if product:
            item_total = product["price"] * quantity
            total_price += item_total

            products.append({
                "product": product,
                "quantity": quantity,
                "item_total": item_total
            })

    # Handle order submission
    if request.method == "POST":

        customer_name = request.form.get("customer_name", "").strip()
        phone = request.form.get("phone", "").strip()
        address = request.form.get("address", "").strip()
        payment_method = request.form.get(
            "payment_method",
            "Cash on Delivery"
        )

        if payment_method == "Cash on Delivery":
            payment_status = "Unpaid"
        else:
            payment_status = "Pending"

        if not customer_name or not phone or not address:
            conn.close()
            return redirect(url_for("checkout"))

        # Save the main order
        cursor = conn.execute("""
            INSERT INTO orders
            (customer_name, phone, address, payment_method,
             payment_status, total_price)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            customer_name,
            phone,
            address,
            payment_method,
            payment_status,
            total_price
        ))

        order_id = cursor.lastrowid

        # Save each ordered product
        for item in products:
            conn.execute("""
                INSERT INTO order_items
                (order_id, product_id, quantity, price)
                VALUES (?, ?, ?, ?)
            """, (
                order_id,
                item["product"]["id"],
                item["quantity"],
                item["product"]["price"]
            ))

        # Commit order before sending notification
        conn.commit()
        conn.close()

        # Send Telegram notification
        telegram_message = f"""
🛒 NEW MINISHOP ORDER!

Order ID: #{order_id}
Customer: {customer_name}
Phone: {phone}
Address: {address}

Total: ${total_price:.2f}
Payment Method: {payment_method}
Payment Status: {payment_status}
"""

        send_telegram_message(telegram_message)

        # Clear shopping cart after successful order
        session.pop("cart", None)

        return redirect(url_for("order_success", order_id=order_id))

    conn.close()

    return render_template(
        "checkout.html",
        products=products,
        total_price=total_price
    )

@app.route("/order_success/<int:order_id>")
def order_success(order_id):
    return render_template(
        "order_success.html",
        order_id=order_id
    )

@app.route("/admin/orders")
def admin_orders():
    conn = get_db_connection()

    orders = conn.execute(
        "SELECT * FROM orders ORDER BY id DESC"
    ).fetchall()

    conn.close()

    return render_template("admin_orders.html", orders=orders)

@app.route("/admin/orders/<int:order_id>", methods=["GET", "POST"])
def admin_order_detail(order_id):
    conn = get_db_connection()

    order = conn.execute(
        "SELECT * FROM orders WHERE id = ?",
        (order_id,)
    ).fetchone()

    if order is None:
        conn.close()
        abort(404)

    # Update payment status
    if request.method == "POST":
        payment_status = request.form.get("payment_status")

        if payment_status in ["Unpaid", "Pending", "Paid"]:
            conn.execute(
                "UPDATE orders SET payment_status = ? WHERE id = ?",
                (payment_status, order_id)
            )
            conn.commit()

        conn.close()
        return redirect(url_for("admin_order_detail", order_id=order_id))

    items = conn.execute("""
        SELECT
            products.name,
            order_items.quantity,
            order_items.price
        FROM order_items
        JOIN products ON order_items.product_id = products.id
        WHERE order_items.order_id = ?
    """, (order_id,)).fetchall()

    conn.close()

    return render_template(
        "admin_order_detail.html",
        order=order,
        items=items
    )
@app.route("/admin/products")
def admin_products():
    conn = get_db_connection()

    products = conn.execute(
        "SELECT * FROM products ORDER BY id DESC"
    ).fetchall()

    conn.close()

    return render_template("admin_products.html", products=products)
@app.route("/admin/products/add", methods=["GET", "POST"])
def add_product():
    if request.method == "POST":
        name = request.form["name"]
        description = request.form["description"]
        category = request.form["category"]
        price = float(request.form["price"])
        stock = int(request.form["stock"])
        image = request.form.get("image", "")

        conn = get_db_connection()

        conn.execute(
            """
            INSERT INTO products (name, description, category, price, image, stock)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (name, description, category, price, image, stock)
        )

        conn.commit()
        conn.close()

        return redirect(url_for("admin_products"))

    return render_template("add_product.html")
@app.route("/admin/products/edit/<int:product_id>", methods=["GET", "POST"])
def edit_product(product_id):
    conn = get_db_connection()

    product = conn.execute(
        "SELECT * FROM products WHERE id = ?",
        (product_id,)
    ).fetchone()

    if product is None:
        conn.close()
        abort(404)

    if request.method == "POST":
        name = request.form["name"]
        description = request.form["description"]
        price = float(request.form["price"])
        stock = int(request.form["stock"])
        image = request.form.get("image", "")

        conn.execute(
            """
            UPDATE products
            SET name = ?, description = ?, price = ?, stock = ?, image = ?
            WHERE id = ?
            """,
            (name, description, price, stock, image, product_id)
        )

        conn.commit()
        conn.close()

        return redirect(url_for("admin_products"))

    conn.close()

    return render_template(
        "edit_product.html",
        product=product
    )
@app.route("/admin/products/delete/<int:product_id>", methods=["POST"])
def delete_product(product_id):
    conn = get_db_connection()

    conn.execute(
        "DELETE FROM products WHERE id = ?",
        (product_id,)
    )

    conn.commit()
    conn.close()

    return redirect(url_for("admin_products"))
@app.route("/admin")
def admin_dashboard():
    conn = get_db_connection()

    total_products = conn.execute(
        "SELECT COUNT(*) FROM products"
    ).fetchone()[0]

    total_orders = conn.execute(
        "SELECT COUNT(*) FROM orders"
    ).fetchone()[0]

    total_sales = conn.execute(
        "SELECT COALESCE(SUM(total_price), 0) FROM orders"
    ).fetchone()[0]

    conn.close()

    return render_template(
        "admin_dashboard.html",
        total_products=total_products,
        total_orders=total_orders,
        total_sales=total_sales
    )
@app.route("/admin/orders/update-status/<int:order_id>", methods=["POST"])
def update_order_status(order_id):
    status = request.form.get("status")

    allowed_statuses = [
        "Pending",
        "Processing",
        "Shipped",
        "Completed",
        "Cancelled"
    ]

    if status not in allowed_statuses:
        return "Invalid status", 400

    conn = get_db_connection()

    conn.execute(
        "UPDATE orders SET status = ? WHERE id = ?",
        (status, order_id)
    )

    conn.commit()
    conn.close()

    return redirect(url_for("admin_orders"))

if __name__ == "__main__":
    app.run(debug=True)