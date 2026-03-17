from flask import Flask, render_template, request, redirect, session, g, flash
import sqlite3
import json

app = Flask(__name__)
app.secret_key = "laundry_secret"

DATABASE = "database.db"

# ══════════════════════════════════════════
# DATABASE SETUP
# ══════════════════════════════════════════

def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close_db(error):
    if hasattr(g, 'db'):
        g.db.close()

def init_db():
    db = get_db()
    db.execute("""CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        email TEXT UNIQUE,
        password TEXT,
        role TEXT
    )""")
    db.execute("""CREATE TABLE IF NOT EXISTS orders(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        items TEXT,
        service_type TEXT,
        status TEXT,
        price INTEGER,
        pickup_time TEXT
    )""")
    db.commit()

@app.before_request
def before_request():
    init_db()

# ══════════════════════════════════════════
# ITEM DEFINITIONS
# ══════════════════════════════════════════

REGULAR_ITEMS = {
    'nw_qty_kurta':    'Kurta',
    'nw_qty_pajama':   'Pajama',
    'nw_qty_shirt':    'Shirt',
    'nw_qty_tshirt':   'T-Shirt',
    'nw_qty_pant':     'Pant',
    'nw_qty_lower':    'Lower',
    'nw_qty_shorts':   'Shorts',
    'nw_qty_bedsheet': 'Bedsheet',
    'nw_qty_pillow':   'Pillow Cover',
    'nw_qty_towel':    'Towel',
    'nw_qty_dupatta':  'Dupatta',
}

SMALL_ITEMS = {
    'nw_qty_undergarments': 'Under Garments',
    'nw_qty_socks':         'Socks',
    'nw_qty_hankey':        'Handkerchief',
}

DRY_CLEAN_ITEMS = {
    'dc_qty_kurta':         'Kurta',
    'dc_qty_pajama':        'Pajama',
    'dc_qty_shirt':         'Shirt',
    'dc_qty_tshirt':        'T-Shirt',
    'dc_qty_pant':          'Pant',
    'dc_qty_lower':         'Lower',
    'dc_qty_shorts':        'Shorts',
    'dc_qty_bedsheet':      'Bedsheet',
    'dc_qty_pillow':        'Pillow Cover',
    'dc_qty_towel':         'Towel',
    'dc_qty_dupatta':       'Dupatta',
    'dc_qty_undergarments': 'Under Garments',
    'dc_qty_socks':         'Socks',
    'dc_qty_hankey':        'Handkerchief',
    'dc_qty_blanket':       'Blanket',
}

# ══════════════════════════════════════════
# HELPERS
# ══════════════════════════════════════════

def login_required(role=None):
    if "user_id" not in session:
        flash("Please login to continue.", "warning")
        return redirect("/login")
    if role and session.get("role") != role:
        flash("You are not authorized to view that page.", "danger")
        return redirect("/login")
    return None

def parse_items(items_json):
    try:
        return json.loads(items_json)
    except:
        return []

app.jinja_env.globals['parse_items'] = parse_items

# ══════════════════════════════════════════
# ROUTES
# ══════════════════════════════════════════

@app.route("/")
def home():
    if "user_id" in session:
        if session.get("role") == "student":
            return redirect("/student")
        else:
            return redirect("/staff")
    return redirect("/login")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name     = request.form["name"].strip()
        email    = request.form["email"].strip().lower()
        password = request.form["password"]
        role     = request.form["role"]

        if not name or not email or not password:
            flash("All fields are required.", "danger")
            return render_template("register.html")

        db = get_db()
        existing = db.execute(
            "SELECT * FROM users WHERE email=?", (email,)
        ).fetchone()

        if existing:
            flash("Email already registered! Please login.", "danger")
            return render_template("register.html")

        db.execute(
            "INSERT INTO users(name, email, password, role) VALUES(?,?,?,?)",
            (name, email, password, role)
        )
        db.commit()
        flash("Account created successfully! Please login.", "success")
        return redirect("/login")

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect("/")

    if request.method == "POST":
        email    = request.form["email"].strip().lower()
        password = request.form["password"]

        user = get_db().execute(
            "SELECT * FROM users WHERE email=? AND password=?",
            (email, password)
        ).fetchone()

        if user:
            session["user_id"] = user["id"]
            session["role"]    = user["role"]
            session["name"]    = user["name"]
            flash(f"Welcome back, {user['name']}! 👋", "success")

            if user["role"] == "student":
                return redirect("/student")
            else:
                return redirect("/staff")

        flash("Invalid email or password. Please try again.", "danger")
        return render_template("login.html")

    return render_template("login.html")


@app.route("/student")
def student():
    check = login_required(role="student")
    if check:
        return check

    orders = get_db().execute(
        "SELECT * FROM orders WHERE user_id=? ORDER BY id DESC",
        (session["user_id"],)
    ).fetchall()

    return render_template("dashboard_student.html", orders=orders)


@app.route("/place_order", methods=["GET", "POST"])
def place_order():
    check = login_required(role="student")
    if check:
        return check

    if request.method == "POST":
        nw_items      = []
        dc_items      = []
        regular_total = 0
        small_total   = 0

        for field, label in REGULAR_ITEMS.items():
            qty = int(request.form.get(field, 0) or 0)
            if qty > 0:
                nw_items.append({"item": label, "qty": qty, "service": "Normal Wash"})
                regular_total += qty

        for field, label in SMALL_ITEMS.items():
            qty = int(request.form.get(field, 0) or 0)
            if qty > 0:
                nw_items.append({"item": label, "qty": qty, "service": "Normal Wash"})
                small_total += qty

        for field, label in DRY_CLEAN_ITEMS.items():
            qty = int(request.form.get(field, 0) or 0)
            if qty > 0:
                dc_items.append({"item": label, "qty": qty, "service": "Dry Clean"})

        all_items = nw_items + dc_items
        nw_total  = regular_total + small_total

        if len(all_items) == 0:
            flash("Please add at least one item to your order.", "danger")
            return render_template("place_order.html")

        if regular_total > 10:
            flash(f"Normal Wash regular items cannot exceed 10. You selected {regular_total}.", "danger")
            return render_template("place_order.html")

        if small_total > 5:
            flash(f"Normal Wash small items cannot exceed 5. You selected {small_total}.", "danger")
            return render_template("place_order.html")

        if nw_total > 15:
            flash(f"Normal Wash total cannot exceed 15. You selected {nw_total}.", "danger")
            return render_template("place_order.html")

        if nw_items and dc_items:
            service_label = "Mixed"
        elif dc_items:
            service_label = "Dry Clean"
        else:
            service_label = "Normal Wash"

        db = get_db()
        db.execute(
            "INSERT INTO orders(user_id, items, service_type, status, price, pickup_time) VALUES(?,?,?,?,?,?)",
            (session["user_id"], json.dumps(all_items), service_label, "pending", 0, "")
        )
        db.commit()
        flash(f"Order placed! ✅ {len(all_items)} item types submitted. Staff will confirm shortly.", "success")
        return redirect("/student")

    return render_template("place_order.html")


@app.route("/staff", methods=["GET", "POST"])
def staff():
    check = login_required(role="staff")
    if check:
        return check

    if request.method == "POST":
        order_id    = request.form["order_id"]
        price       = request.form["price"]
        pickup_time = request.form["pickup_time"]

        if not price:
            flash("Please set a price before confirming.", "danger")
            return redirect("/staff")

        get_db().execute(
            "UPDATE orders SET status=?, price=?, pickup_time=? WHERE id=?",
            ("confirmed", price, pickup_time, order_id)
        )
        get_db().commit()
        flash(f"Order #{order_id} confirmed successfully! ✅", "success")
        return redirect("/staff")

    orders = get_db().execute(
        "SELECT * FROM orders ORDER BY id DESC"
    ).fetchall()
    return render_template("dashboard_staff.html", orders=orders)


@app.route("/dry_clean")
def dry_clean():
    check = login_required(role="staff")
    if check:
        return check

    orders = get_db().execute(
        "SELECT * FROM orders WHERE service_type='Dry Clean' OR service_type='Mixed' ORDER BY id DESC"
    ).fetchall()
    return render_template("dry_clean.html", orders=orders)


@app.route("/logout")
def logout():
    name = session.get("name", "")
    session.clear()
    flash(f"Goodbye{', ' + name if name else ''}! You have been logged out. 👋", "success")
    return redirect("/login")


if __name__ == "__main__":
    app.run(debug=True)