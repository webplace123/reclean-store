import os, sqlite3, secrets
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, abort, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

APP_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(APP_DIR, "reclean.db")
UPLOAD_DIR = os.path.join(APP_DIR, "static", "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-before-deployment")
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024
ALLOWED = {"png", "jpg", "jpeg", "webp"}

def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    with db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS admins(id INTEGER PRIMARY KEY, username TEXT UNIQUE, password_hash TEXT);
        CREATE TABLE IF NOT EXISTS products(
          id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, category TEXT DEFAULT '',
          description TEXT DEFAULT '', price INTEGER NOT NULL DEFAULT 0, mrp INTEGER DEFAULT 0,
          stock INTEGER NOT NULL DEFAULT 0, image TEXT DEFAULT '', active INTEGER DEFAULT 1,
          created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS orders(
          id INTEGER PRIMARY KEY AUTOINCREMENT, order_code TEXT UNIQUE, customer_name TEXT NOT NULL,
          phone TEXT NOT NULL, email TEXT DEFAULT '', address TEXT NOT NULL, payment_method TEXT NOT NULL,
          payment_status TEXT DEFAULT 'Pending', status TEXT DEFAULT 'New',
          subtotal INTEGER NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS order_items(
          id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER NOT NULL, product_id INTEGER,
          product_name TEXT NOT NULL, quantity INTEGER NOT NULL, unit_price INTEGER NOT NULL,
          FOREIGN KEY(order_id) REFERENCES orders(id)
        );
        """)
        if not con.execute("SELECT id FROM admins LIMIT 1").fetchone():
            username = os.environ.get("ADMIN_USERNAME", "admin")
            password = os.environ.get("ADMIN_PASSWORD", "ChangeMe123!")
            con.execute("INSERT INTO admins(username,password_hash) VALUES(?,?)",
                        (username, generate_password_hash(password)))
        if not con.execute("SELECT id FROM products LIMIT 1").fetchone():
            sample = [
              ("Glass Cleaner 500 ml","Kitchen & Surface","Streak-free everyday glass cleaning.",159,199,30,""),
              ("Floor Cleaner 1 L","Floor Care","Fresh everyday floor cleaning.",199,249,25,""),
              ("Toilet Cleaner 500 ml","Bathroom Care","Bathroom cleaning essential.",179,229,20,""),
              ("Dishwash Liquid 500 ml","Kitchen Care","Dishwashing liquid for daily use.",119,149,35,""),
              ("Washing Machine Cleaner","Laundry Care","Cleaner for washing machine maintenance.",199,249,15,"")
            ]
            con.executemany("INSERT INTO products(name,category,description,price,mrp,stock,image) VALUES(?,?,?,?,?,?,?)", sample)

def admin_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not session.get("admin_id"):
            return redirect(url_for("login", next=request.path))
        return fn(*args, **kwargs)
    return wrapped

def csrf_token():
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_urlsafe(24)
    return session["_csrf"]
app.jinja_env.globals["csrf_token"] = csrf_token

@app.before_request
def csrf_protect():
    if request.method == "POST":
        sent = request.form.get("_csrf") or request.headers.get("X-CSRF-Token")
        if not sent or sent != session.get("_csrf"):
            abort(400, "Invalid or missing form token. Refresh and try again.")

@app.route("/")
def home():
    with db() as con:
        products = con.execute("SELECT * FROM products WHERE active=1 ORDER BY id DESC").fetchall()
    return render_template("store.html", products=products)

@app.route("/product/<int:pid>")
def product(pid):
    with db() as con:
        p = con.execute("SELECT * FROM products WHERE id=? AND active=1",(pid,)).fetchone()
    if not p: abort(404)
    return render_template("product.html", p=p)

@app.route("/checkout", methods=["POST"])
def checkout():
    items = request.form.getlist("product_id")
    qtys = request.form.getlist("quantity")
    name, phone, address = request.form.get("name","").strip(), request.form.get("phone","").strip(), request.form.get("address","").strip()
    email, method = request.form.get("email","").strip(), request.form.get("payment_method","COD")
    if not name or not phone.isdigit() or len(phone) != 10 or not address:
        flash("Please enter a name, valid 10-digit mobile number and delivery address.")
        return redirect(url_for("home"))
    if method not in ("COD", "ONLINE_LATER"): abort(400)
    basket = {}
    for pid, q in zip(items, qtys):
        try: pid, q = int(pid), int(q)
        except: continue
        if q > 0: basket[pid] = basket.get(pid, 0) + q
    if not basket:
        flash("Your cart is empty.")
        return redirect(url_for("home"))
    with db() as con:
        rows, total = [], 0
        for pid, q in basket.items():
            p = con.execute("SELECT * FROM products WHERE id=? AND active=1",(pid,)).fetchone()
            if not p or p["stock"] < q:
                flash("One or more products are unavailable or have insufficient stock.")
                return redirect(url_for("home"))
            rows.append((p,q)); total += p["price"]*q
        code = "RC" + secrets.token_hex(4).upper()
        cur = con.execute("""INSERT INTO orders(order_code,customer_name,phone,email,address,payment_method,payment_status,status,subtotal)
                             VALUES(?,?,?,?,?,?,?,'New',?)""",
                          (code,name,phone,email,address,method,"Pay on delivery" if method=="COD" else "Not integrated",total))
        oid = cur.lastrowid
        for p,q in rows:
            con.execute("INSERT INTO order_items(order_id,product_id,product_name,quantity,unit_price) VALUES(?,?,?,?,?)",
                        (oid,p["id"],p["name"],q,p["price"]))
            con.execute("UPDATE products SET stock=stock-? WHERE id=?",(q,p["id"]))
    return render_template("success.html", code=code, method=method)

@app.route("/admin/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        with db() as con:
            a = con.execute("SELECT * FROM admins WHERE username=?",(request.form.get("username",""),)).fetchone()
        if a and check_password_hash(a["password_hash"], request.form.get("password","")):
            session.clear(); session["admin_id"] = a["id"]; session["admin_name"] = a["username"]
            return redirect(url_for("dashboard"))
        flash("Incorrect username or password.")
    return render_template("login.html")

@app.route("/admin/logout", methods=["POST"])
@admin_required
def logout():
    session.clear()
    return redirect(url_for("home"))

@app.route("/admin")
@admin_required
def dashboard():
    with db() as con:
        stats = {
          "products": con.execute("SELECT COUNT(*) FROM products").fetchone()[0],
          "orders": con.execute("SELECT COUNT(*) FROM orders").fetchone()[0],
          "pending": con.execute("SELECT COUNT(*) FROM orders WHERE status IN ('New','Processing')").fetchone()[0],
          "sales": con.execute("SELECT COALESCE(SUM(subtotal),0) FROM orders").fetchone()[0]
        }
        recent = con.execute("SELECT * FROM orders ORDER BY id DESC LIMIT 8").fetchall()
        low = con.execute("SELECT * FROM products WHERE stock<6 ORDER BY stock ASC").fetchall()
    return render_template("dashboard.html", stats=stats, recent=recent, low=low)

@app.route("/admin/products")
@admin_required
def admin_products():
    with db() as con: products = con.execute("SELECT * FROM products ORDER BY id DESC").fetchall()
    return render_template("products.html", products=products)

@app.route("/admin/products/save", methods=["POST"])
@admin_required
def save_product():
    pid = request.form.get("id")
    name = request.form.get("name","").strip()
    if not name: flash("Product name is required."); return redirect(url_for("admin_products"))
    try:
        price, mrp, stock = int(request.form.get("price",0)), int(request.form.get("mrp",0)), int(request.form.get("stock",0))
        if min(price,mrp,stock) < 0: raise ValueError()
    except: flash("Price, MRP and stock must be valid non-negative numbers."); return redirect(url_for("admin_products"))
    image = ""
    file = request.files.get("image")
    if file and file.filename:
        ext = file.filename.rsplit(".",1)[-1].lower()
        if ext not in ALLOWED: flash("Use JPG, PNG or WEBP images."); return redirect(url_for("admin_products"))
        filename = secrets.token_hex(8)+"."+ext
        file.save(os.path.join(UPLOAD_DIR, filename)); image = "uploads/"+filename
    data = (name,request.form.get("category",""),request.form.get("description",""),price,mrp,stock,image)
    with db() as con:
        if pid:
            old = con.execute("SELECT image FROM products WHERE id=?",(pid,)).fetchone()
            if not image and old: image = old["image"]
            con.execute("UPDATE products SET name=?,category=?,description=?,price=?,mrp=?,stock=?,image=?,active=? WHERE id=?",
                        (*data[:6],image,1 if request.form.get("active")=="on" else 0,pid))
        else:
            con.execute("INSERT INTO products(name,category,description,price,mrp,stock,image) VALUES(?,?,?,?,?,?,?)",
                        (*data[:6],image))
    flash("Product saved.")
    return redirect(url_for("admin_products"))

@app.route("/admin/products/<int:pid>/delete", methods=["POST"])
@admin_required
def delete_product(pid):
    with db() as con: con.execute("DELETE FROM products WHERE id=?",(pid,))
    flash("Product deleted.")
    return redirect(url_for("admin_products"))

@app.route("/admin/orders")
@admin_required
def admin_orders():
    with db() as con: orders = con.execute("SELECT * FROM orders ORDER BY id DESC").fetchall()
    return render_template("orders.html", orders=orders)

@app.route("/admin/orders/<int:oid>")
@admin_required
def order_detail(oid):
    with db() as con:
        order = con.execute("SELECT * FROM orders WHERE id=?",(oid,)).fetchone()
        if not order: abort(404)
        items = con.execute("SELECT * FROM order_items WHERE order_id=?",(oid,)).fetchall()
    return render_template("order_detail.html", order=order, items=items)

@app.route("/admin/orders/<int:oid>/update", methods=["POST"])
@admin_required
def update_order(oid):
    status = request.form.get("status")
    payment = request.form.get("payment_status")
    if status not in ("New","Processing","Shipped","Delivered","Cancelled"): abort(400)
    if payment not in ("Pending","Paid","Pay on delivery","Refunded","Not integrated"): abort(400)
    with db() as con:
        con.execute("UPDATE orders SET status=?,payment_status=? WHERE id=?",(status,payment,oid))
    flash("Order updated.")
    return redirect(url_for("order_detail",oid=oid))

@app.route("/health")
def health(): return jsonify(ok=True)

init_db()
if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT",5000)), debug=False)
