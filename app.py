import os, re
from datetime import datetime, date
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, abort
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import func, text
from flask import send_file
from io import BytesIO
import csv

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "CHANGE-ME-before-deployment")
db_url = os.environ.get("DATABASE_URL", "sqlite:///gasmaster_saas.db")
if db_url.startswith("postgres://"): db_url = db_url.replace("postgres://", "postgresql+psycopg://", 1)
elif db_url.startswith("postgresql://"): db_url = db_url.replace("postgresql://", "postgresql+psycopg://", 1)
app.config["SQLALCHEMY_DATABASE_URI"] = db_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message = "Please sign in to continue."

class Business(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(140), nullable=False)
    slug = db.Column(db.String(160), unique=True, nullable=False)
    email = db.Column(db.String(160), nullable=False)
    phone = db.Column(db.String(40), default="")
    address = db.Column(db.String(220), default="")
    plan = db.Column(db.String(30), default="starter")
    status = db.Column(db.String(20), default="active")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    business_id = db.Column(db.Integer, db.ForeignKey("business.id"), nullable=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(160), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), default="owner")  # owner, manager, cashier, superadmin
    active = db.Column(db.Boolean, default=True)
    business = db.relationship("Business")
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Cylinder(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    business_id = db.Column(db.Integer, db.ForeignKey("business.id"), nullable=False, index=True)
    brand = db.Column(db.String(80), nullable=False, default="Generic")
    size_kg = db.Column(db.Float, nullable=False)
    full_qty = db.Column(db.Integer, nullable=False, default=0)
    empty_qty = db.Column(db.Integer, nullable=False, default=0)
    cost_price = db.Column(db.Float, nullable=False, default=0)
    selling_price = db.Column(db.Float, nullable=False, default=0)
    active = db.Column(db.Boolean, default=True)
    damaged_qty = db.Column(db.Integer, nullable=False, default=0)
    defective_qty = db.Column(db.Integer, nullable=False, default=0)

class Sale(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    business_id = db.Column(db.Integer, db.ForeignKey("business.id"), nullable=False, index=True)
    reference = db.Column(db.String(40), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    customer_name = db.Column(db.String(120), default="Walk-in customer")
    payment_method = db.Column(db.String(20), nullable=False)
    sale_type = db.Column(db.String(20), nullable=False, default="exchange")
    total = db.Column(db.Float, nullable=False, default=0)
    profit = db.Column(db.Float, nullable=False, default=0)
    items = db.relationship("SaleItem", backref="sale", cascade="all, delete-orphan")
    __table_args__ = (db.UniqueConstraint("business_id", "reference", name="uq_business_sale_ref"),)

class SaleItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sale_id = db.Column(db.Integer, db.ForeignKey("sale.id"), nullable=False)
    cylinder_id = db.Column(db.Integer, db.ForeignKey("cylinder.id"), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    unit_price = db.Column(db.Float, nullable=False)
    unit_cost = db.Column(db.Float, nullable=False)
    cylinder = db.relationship("Cylinder")

class StockMovement(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    business_id = db.Column(db.Integer, db.ForeignKey("business.id"), nullable=False, index=True)
    cylinder_id = db.Column(db.Integer, db.ForeignKey("cylinder.id"), nullable=False)
    movement_type = db.Column(db.String(40), nullable=False)
    full_change = db.Column(db.Integer, default=0)
    empty_change = db.Column(db.Integer, default=0)
    note = db.Column(db.String(250), default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    cylinder = db.relationship("Cylinder")

class Branch(db.Model):
    id=db.Column(db.Integer,primary_key=True); business_id=db.Column(db.Integer,db.ForeignKey("business.id"),nullable=False,index=True)
    name=db.Column(db.String(120),nullable=False); location=db.Column(db.String(220),default=""); active=db.Column(db.Boolean,default=True)

class Customer(db.Model):
    id=db.Column(db.Integer,primary_key=True); business_id=db.Column(db.Integer,db.ForeignKey("business.id"),nullable=False,index=True)
    name=db.Column(db.String(140),nullable=False); phone=db.Column(db.String(40),default=""); email=db.Column(db.String(160),default=""); address=db.Column(db.String(220),default="")

class Supplier(db.Model):
    id=db.Column(db.Integer,primary_key=True); business_id=db.Column(db.Integer,db.ForeignKey("business.id"),nullable=False,index=True)
    name=db.Column(db.String(140),nullable=False); phone=db.Column(db.String(40),default=""); email=db.Column(db.String(160),default=""); address=db.Column(db.String(220),default="")

class Purchase(db.Model):
    id=db.Column(db.Integer,primary_key=True); business_id=db.Column(db.Integer,db.ForeignKey("business.id"),nullable=False,index=True)
    supplier_id=db.Column(db.Integer,db.ForeignKey("supplier.id")); cylinder_id=db.Column(db.Integer,db.ForeignKey("cylinder.id"),nullable=False)
    quantity=db.Column(db.Integer,nullable=False); unit_cost=db.Column(db.Float,nullable=False); total=db.Column(db.Float,nullable=False)
    status=db.Column(db.String(20),default="received"); created_at=db.Column(db.DateTime,default=datetime.utcnow)
    supplier=db.relationship("Supplier"); cylinder=db.relationship("Cylinder")

class Expense(db.Model):
    id=db.Column(db.Integer,primary_key=True); business_id=db.Column(db.Integer,db.ForeignKey("business.id"),nullable=False,index=True)
    category=db.Column(db.String(100),nullable=False); description=db.Column(db.String(250),default=""); amount=db.Column(db.Float,nullable=False); created_at=db.Column(db.DateTime,default=datetime.utcnow)

class Deposit(db.Model):
    id=db.Column(db.Integer,primary_key=True); business_id=db.Column(db.Integer,db.ForeignKey("business.id"),nullable=False,index=True)
    customer_id=db.Column(db.Integer,db.ForeignKey("customer.id")); customer_name=db.Column(db.String(140),default="Walk-in customer")
    amount=db.Column(db.Float,nullable=False); direction=db.Column(db.String(20),default="received"); note=db.Column(db.String(250),default=""); created_at=db.Column(db.DateTime,default=datetime.utcnow)

class Payment(db.Model):
    id=db.Column(db.Integer,primary_key=True); business_id=db.Column(db.Integer,db.ForeignKey("business.id"),nullable=False,index=True)
    party_type=db.Column(db.String(20),nullable=False); party_name=db.Column(db.String(140),nullable=False); amount=db.Column(db.Float,nullable=False)
    method=db.Column(db.String(30),default="cash"); reference=db.Column(db.String(100),default=""); created_at=db.Column(db.DateTime,default=datetime.utcnow)

class Subscription(db.Model):
    id=db.Column(db.Integer,primary_key=True); business_id=db.Column(db.Integer,db.ForeignKey("business.id"),nullable=False,index=True)
    plan=db.Column(db.String(30),nullable=False); amount=db.Column(db.Float,default=0); status=db.Column(db.String(20),default="active")
    starts_at=db.Column(db.DateTime,default=datetime.utcnow); ends_at=db.Column(db.DateTime)

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

def business_required(fn):
    @wraps(fn)
    @login_required
    def wrapped(*args, **kwargs):
        if current_user.role == "superadmin":
            return redirect(url_for("admin_dashboard"))
        if not current_user.business_id or not current_user.business or current_user.business.status != "active":
            logout_user()
            flash("This business account is inactive. Contact GasMaster support.", "error")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapped

def owner_required(fn):
    @wraps(fn)
    @business_required
    def wrapped(*args, **kwargs):
        if current_user.role not in ("owner", "manager"):
            abort(403)
        return fn(*args, **kwargs)
    return wrapped

def money(value):
    return f"KSh {value:,.2f}"

@app.context_processor
def inject_helpers():
    return {"money": money}

@app.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("admin_dashboard") if current_user.role == "superadmin" else url_for("dashboard"))
    return redirect(url_for("login"))

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        business_name = request.form.get("business_name", "").strip()
        owner_name = request.form.get("owner_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        if not all([business_name, owner_name, email, password]):
            flash("Complete all required fields.", "error")
        elif len(password) < 8:
            flash("Password must contain at least 8 characters.", "error")
        elif password != confirm:
            flash("Passwords do not match.", "error")
        elif User.query.filter(func.lower(User.email) == email).first():
            flash("An account with that email already exists.", "error")
        else:
            base = re.sub(r"[^a-z0-9]+", "-", business_name.lower()).strip("-") or "gas-business"
            slug, n = base, 1
            while Business.query.filter_by(slug=slug).first():
                n += 1
                slug = f"{base}-{n}"
            business = Business(name=business_name, slug=slug, email=email, phone=phone, plan="starter")
            db.session.add(business)
            db.session.flush()
            user = User(business_id=business.id, name=owner_name, email=email, role="owner")
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            login_user(user)
            flash("Your business workspace is ready. Add your cylinder categories to get started.", "success")
            return redirect(url_for("dashboard"))
    return render_template("auth.html", mode="register")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter(func.lower(User.email) == email).first()
        if user and user.check_password(password) and user.active:
            login_user(user)
            return redirect(url_for("admin_dashboard") if user.role == "superadmin" else url_for("dashboard"))
        flash("Invalid email or password, or the account is disabled.", "error")
    return render_template("auth.html", mode="login")

@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been signed out.", "success")
    return redirect(url_for("login"))

@app.route("/dashboard")
@business_required
def dashboard():
    bid = current_user.business_id
    today = date.today()
    sales_today = Sale.query.filter(Sale.business_id == bid, func.date(Sale.created_at) == today.isoformat()).all()
    cylinders = Cylinder.query.filter_by(business_id=bid, active=True).order_by(Cylinder.size_kg).all()
    recent = Sale.query.filter_by(business_id=bid).order_by(Sale.created_at.desc()).limit(8).all()
    return render_template("dashboard.html", cylinders=cylinders, sales_today=sales_today,
        total_sales=sum(s.total for s in sales_today), total_profit=sum(s.profit for s in sales_today), recent=recent)

@app.route("/pos")
@business_required
def pos():
    cylinders = Cylinder.query.filter_by(business_id=current_user.business_id, active=True).order_by(Cylinder.size_kg).all()
    return render_template("pos.html", cylinders=cylinders)

@app.post("/sales")
@business_required
def create_sale():
    payload = request.get_json(silent=True) or request.form
    try:
        items = payload.get("items")
        if isinstance(items, str):
            import json
            items = json.loads(items)
        if not items:
            raise ValueError("Add at least one cylinder to the sale.")
        sale_type = payload.get("sale_type", "exchange")
        payment = payload.get("payment_method", "cash").lower()
        if payment not in ("cash", "mpesa") or sale_type not in ("exchange", "new"):
            raise ValueError("Choose a valid payment method and sale type.")
        bid = current_user.business_id
        prepared, total, profit = [], 0.0, 0.0
        for row in items:
            cylinder = Cylinder.query.filter_by(id=int(row["cylinder_id"]), business_id=bid, active=True).with_for_update().first()
            qty = int(row["quantity"])
            if not cylinder or qty < 1:
                raise ValueError("Invalid product or quantity.")
            if cylinder.full_qty < qty:
                raise ValueError(f"Not enough full {cylinder.size_kg:g} KG cylinders in stock.")
            line_total = cylinder.selling_price * qty
            line_profit = (cylinder.selling_price - cylinder.cost_price) * qty
            prepared.append((cylinder, qty))
            total += line_total
            profit += line_profit
        ref = f"GS-{datetime.now().strftime('%y%m%d%H%M%S%f')}"
        sale = Sale(business_id=bid, reference=ref, customer_name=payload.get("customer_name") or "Walk-in customer",
                    payment_method=payment, sale_type=sale_type, total=total, profit=profit)
        db.session.add(sale)
        db.session.flush()
        for cylinder, qty in prepared:
            cylinder.full_qty -= qty
            if sale_type == "exchange":
                cylinder.empty_qty += qty
            db.session.add(SaleItem(sale_id=sale.id, cylinder_id=cylinder.id, quantity=qty,
                unit_price=cylinder.selling_price, unit_cost=cylinder.cost_price))
            db.session.add(StockMovement(business_id=bid, cylinder_id=cylinder.id, movement_type="sale",
                full_change=-qty, empty_change=(qty if sale_type == "exchange" else 0), note=f"{ref} / {sale_type}"))
        db.session.commit()
        if request.is_json:
            return jsonify(ok=True, reference=ref, total=total)
        flash(f"Sale {ref} recorded successfully.", "success")
        return redirect(url_for("pos"))
    except (ValueError, KeyError, TypeError) as exc:
        db.session.rollback()
        if request.is_json:
            return jsonify(ok=False, error=str(exc)), 400
        flash(str(exc), "error")
        return redirect(url_for("pos"))

@app.route("/cylinders", methods=["GET", "POST"])
@owner_required
def cylinders():
    bid = current_user.business_id
    if request.method == "POST":
        try:
            item = Cylinder(business_id=bid, brand=request.form["brand"].strip(),
                size_kg=float(request.form["size_kg"]), full_qty=int(request.form.get("full_qty", 0)),
                empty_qty=int(request.form.get("empty_qty", 0)), cost_price=float(request.form["cost_price"]),
                selling_price=float(request.form["selling_price"]))
            if item.size_kg <= 0 or min(item.full_qty, item.empty_qty) < 0:
                raise ValueError()
            db.session.add(item)
            db.session.flush()
            db.session.add(StockMovement(business_id=bid, cylinder_id=item.id, movement_type="opening_stock",
                full_change=item.full_qty, empty_change=item.empty_qty, note="Opening stock"))
            db.session.commit()
            flash("Cylinder category added.", "success")
        except (ValueError, KeyError):
            db.session.rollback()
            flash("Please enter valid cylinder details.", "error")
        return redirect(url_for("cylinders"))
    items = Cylinder.query.filter_by(business_id=bid, active=True).order_by(Cylinder.size_kg).all()
    return render_template("cylinders.html", cylinders=items)

@app.post("/stock/<int:cylinder_id>")
@owner_required
def adjust_stock(cylinder_id):
    bid = current_user.business_id
    item = Cylinder.query.filter_by(id=cylinder_id, business_id=bid).first_or_404()
    try:
        full_change, empty_change = int(request.form.get("full_change", 0)), int(request.form.get("empty_change", 0))
        damaged_change, defective_change = int(request.form.get("damaged_change", 0)), int(request.form.get("defective_change", 0))
        if item.full_qty + full_change < 0 or item.empty_qty + empty_change < 0 or item.damaged_qty + damaged_change < 0 or item.defective_qty + defective_change < 0:
            raise ValueError()
        item.full_qty += full_change
        item.empty_qty += empty_change
        item.damaged_qty += damaged_change
        item.defective_qty += defective_change
        db.session.add(StockMovement(business_id=bid, cylinder_id=item.id, movement_type="adjustment",
            full_change=full_change, empty_change=empty_change, note=request.form.get("note", "Manual stock adjustment") + f"; damaged {damaged_change:+d}; defective {defective_change:+d}"))
        db.session.commit()
        flash("Stock updated.", "success")
    except ValueError:
        db.session.rollback()
        flash("Adjustment would make stock negative. Check the quantities.", "error")
    return redirect(url_for("cylinders"))

@app.route("/reports")
@business_required
def reports():
    bid, today = current_user.business_id, date.today()
    sales = Sale.query.filter_by(business_id=bid).order_by(Sale.created_at.desc()).all()
    todays = [s for s in sales if s.created_at.date() == today]
    monthly = [s for s in sales if s.created_at.year == today.year and s.created_at.month == today.month]
    annual=[s for s in sales if s.created_at.year == today.year]
    return render_template("reports.html", sales=sales, today_total=sum(s.total for s in todays),
        today_profit=sum(s.profit for s in todays), month_total=sum(s.total for s in monthly),
        month_profit=sum(s.profit for s in monthly), year_total=sum(s.total for s in annual), year_profit=sum(s.profit for s in annual))

@app.route("/movements")
@business_required
def movements():
    rows = StockMovement.query.filter_by(business_id=current_user.business_id).order_by(StockMovement.created_at.desc()).limit(150).all()
    return render_template("movements.html", movements=rows)

@app.route("/admin")
@login_required
def admin_dashboard():
    if current_user.role != "superadmin":
        abort(403)
    businesses = Business.query.order_by(Business.created_at.desc()).all()
    return render_template("admin.html", businesses=businesses, users=User.query.count())

@app.post("/admin/business/<int:business_id>/status")
@login_required
def admin_business_status(business_id):
    if current_user.role != "superadmin":
        abort(403)
    business = db.session.get(Business, business_id)
    if not business:
        abort(404)
    business.status = "suspended" if business.status == "active" else "active"
    db.session.commit()
    flash(f"{business.name} is now {business.status}.", "success")
    return redirect(url_for("admin_dashboard"))


def _bid(): return current_user.business_id

@app.route("/customers",methods=["GET","POST"])
@owner_required
def customers():
    if request.method=="POST":
        db.session.add(Customer(business_id=_bid(),name=request.form["name"].strip(),phone=request.form.get("phone",""),email=request.form.get("email",""),address=request.form.get("address",""))); db.session.commit(); flash("Customer saved.","success"); return redirect(url_for("customers"))
    return render_template("records.html",title="Customers",fields=[("name","Customer name","text"),("phone","Phone","text"),("email","Email","email"),("address","Address","text")],rows=Customer.query.filter_by(business_id=_bid()).all(),columns=["name","phone","email","address"])

@app.route("/suppliers",methods=["GET","POST"])
@owner_required
def suppliers():
    if request.method=="POST":
        db.session.add(Supplier(business_id=_bid(),name=request.form["name"].strip(),phone=request.form.get("phone",""),email=request.form.get("email",""),address=request.form.get("address",""))); db.session.commit(); flash("Supplier saved.","success"); return redirect(url_for("suppliers"))
    return render_template("records.html",title="Suppliers",fields=[("name","Supplier name","text"),("phone","Phone","text"),("email","Email","email"),("address","Address","text")],rows=Supplier.query.filter_by(business_id=_bid()).all(),columns=["name","phone","email","address"])

@app.route("/purchases",methods=["GET","POST"])
@owner_required
def purchases():
    bid=_bid(); cats=Cylinder.query.filter_by(business_id=bid,active=True).all(); sups=Supplier.query.filter_by(business_id=bid).all()
    if request.method=="POST":
        c=Cylinder.query.filter_by(id=int(request.form["cylinder_id"]),business_id=bid).first_or_404(); qty=int(request.form["quantity"]); cost=float(request.form["unit_cost"])
        if qty<1 or cost<0: abort(400)
        c.full_qty+=qty; p=Purchase(business_id=bid,supplier_id=int(request.form["supplier_id"]) if request.form.get("supplier_id") else None,cylinder_id=c.id,quantity=qty,unit_cost=cost,total=qty*cost)
        db.session.add(p); db.session.flush(); db.session.add(StockMovement(business_id=bid,cylinder_id=c.id,movement_type="purchase",full_change=qty,note="Purchase received")); db.session.commit(); flash("Purchase recorded and stock updated.","success"); return redirect(url_for("purchases"))
    return render_template("purchases.html",rows=Purchase.query.filter_by(business_id=bid).order_by(Purchase.created_at.desc()).all(),cylinders=cats,suppliers=sups)

@app.route("/finance",methods=["GET","POST"])
@owner_required
def finance():
    bid=_bid()
    if request.method=="POST":
        if request.form.get("kind")=="expense": db.session.add(Expense(business_id=bid,category=request.form["category"],description=request.form.get("description",""),amount=float(request.form["amount"])))
        else: db.session.add(Payment(business_id=bid,party_type=request.form["party_type"],party_name=request.form["party_name"],amount=float(request.form["amount"]),method=request.form.get("method","cash"),reference=request.form.get("reference","")))
        db.session.commit(); flash("Financial record saved.","success"); return redirect(url_for("finance"))
    return render_template("finance.html",expenses=Expense.query.filter_by(business_id=bid).order_by(Expense.created_at.desc()).all(),payments=Payment.query.filter_by(business_id=bid).order_by(Payment.created_at.desc()).all())

@app.route("/deposits",methods=["GET","POST"])
@owner_required
def deposits():
    bid=_bid()
    if request.method=="POST": db.session.add(Deposit(business_id=bid,customer_name=request.form["customer_name"],amount=float(request.form["amount"]),direction=request.form["direction"],note=request.form.get("note",""))); db.session.commit(); flash("Deposit recorded.","success"); return redirect(url_for("deposits"))
    return render_template("deposits.html",rows=Deposit.query.filter_by(business_id=bid).order_by(Deposit.created_at.desc()).all())

@app.route("/staff",methods=["GET","POST"])
@owner_required
def staff():
    bid=_bid()
    if request.method=="POST":
        email=request.form["email"].strip().lower(); role=request.form["role"]
        if role not in ("manager","cashier") or User.query.filter_by(email=email).first(): flash("Choose manager/cashier and use a unique email.","error")
        elif len(request.form["password"])<8: flash("Password must be at least 8 characters.","error")
        else:
            u=User(business_id=bid,name=request.form["name"],email=email,role=role); u.set_password(request.form["password"]); db.session.add(u); db.session.commit(); flash("Staff account created.","success")
        return redirect(url_for("staff"))
    return render_template("staff.html",users=User.query.filter_by(business_id=bid).all())

@app.post("/staff/<int:user_id>/reset")
@owner_required
def reset_staff(user_id):
    u=User.query.filter_by(id=user_id,business_id=_bid()).first_or_404(); pw=request.form.get("password","")
    if len(pw)<8: flash("Password must be at least 8 characters.","error")
    else: u.set_password(pw); db.session.commit(); flash("Password reset.","success")
    return redirect(url_for("staff"))

@app.route("/branches",methods=["GET","POST"])
@owner_required
def branches():
    bid=_bid()
    if request.method=="POST": db.session.add(Branch(business_id=bid,name=request.form["name"],location=request.form.get("location",""))); db.session.commit(); flash("Branch created.","success"); return redirect(url_for("branches"))
    return render_template("records.html",title="Branches",fields=[("name","Branch name","text"),("location","Location","text")],rows=Branch.query.filter_by(business_id=bid).all(),columns=["name","location"])

@app.route("/reports/export/<fmt>")
@business_required
def export_reports(fmt):
    if fmt not in ("csv","xlsx","pdf"): abort(404)
    rows=Sale.query.filter_by(business_id=_bid()).order_by(Sale.created_at.desc()).all()
    data=[ ["Reference","Date","Customer","Type","Payment","Sales","Profit"] ]+[[x.reference,x.created_at.isoformat(),x.customer_name,x.sale_type,x.payment_method,x.total,x.profit] for x in rows]
    if fmt=="csv":
        out=BytesIO(); import io
        txt=io.StringIO(); w=csv.writer(txt); w.writerows(data); out.write(txt.getvalue().encode()); out.seek(0); return send_file(out,mimetype="text/csv",as_attachment=True,download_name="gasmaster-sales.csv")
    if fmt=="xlsx":
        try:
            from openpyxl import Workbook
            out=BytesIO(); wb=Workbook(); ws=wb.active; ws.title="Sales"
            for row in data: ws.append(row)
            wb.save(out); out.seek(0); return send_file(out,mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",as_attachment=True,download_name="gasmaster-sales.xlsx")
        except ImportError: flash("Install openpyxl to enable Excel export.","error"); return redirect(url_for("reports"))
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas
        out=BytesIO(); c=canvas.Canvas(out,pagesize=A4); y=800; c.setFont("Helvetica-Bold",14); c.drawString(40,y,"GasMaster Sales Report"); y-=30; c.setFont("Helvetica",8)
        for row in data:
            line=" | ".join(str(v) for v in row)
            c.drawString(35,y,line[:130]); y-=15
            if y<45: c.showPage(); y=800
        c.save(); out.seek(0); return send_file(out,mimetype="application/pdf",as_attachment=True,download_name="gasmaster-sales.pdf")
    except ImportError: flash("Install reportlab to enable PDF export.","error"); return redirect(url_for("reports"))

@app.route("/admin/subscriptions",methods=["GET","POST"])
@login_required
def admin_subscriptions():
    if current_user.role!="superadmin": abort(403)
    if request.method=="POST":
        b=db.session.get(Business,int(request.form["business_id"])); b.plan=request.form["plan"]; db.session.add(Subscription(business_id=b.id,plan=b.plan,amount=float(request.form.get("amount",0)),status="active")); db.session.commit(); flash("Subscription updated.","success"); return redirect(url_for("admin_subscriptions"))
    return render_template("subscriptions.html",businesses=Business.query.all(),rows=Subscription.query.order_by(Subscription.starts_at.desc()).all())

@app.cli.command("init-db")
def init_db():
    db.create_all()
    print("GasMaster SaaS database tables are ready.")

@app.cli.command("create-superadmin")
def create_superadmin():
    db.create_all()
    email = input("Super admin email: ").strip().lower()
    name = input("Super admin name: ").strip()
    password = input("Super admin password (minimum 12 characters): ")
    if len(password) < 12 or User.query.filter(func.lower(User.email) == email).first():
        print("Password too short or email already registered.")
        return
    user = User(name=name, email=email, role="superadmin", business_id=None)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    print("Super admin created.")

with app.app_context():
    db.create_all()
    # Additive migration for older SQLite databases; PostgreSQL fresh deploys use create_all.
    if db.engine.dialect.name == "sqlite":
        cols=[r[1] for r in db.session.execute(text("PRAGMA table_info(cylinder)")).fetchall()]
        for col in ("damaged_qty","defective_qty"):
            if col not in cols: db.session.execute(text(f"ALTER TABLE cylinder ADD COLUMN {col} INTEGER NOT NULL DEFAULT 0"))
        db.session.commit()

if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG", "0") == "1")
