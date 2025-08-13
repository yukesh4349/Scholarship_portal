\
import os, mimetypes, smtplib, base64
from email.message import EmailMessage
from datetime import datetime
from bson import ObjectId
from flask import Flask, render_template, request, redirect, url_for, session, flash, send_from_directory
from werkzeug.security import generate_password_hash, check_password_hash
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv()

MONGO_URI = os.getenv("MONGODB_URI", "mongodb+srv://yukesh:yukesh123@yukesh.rewjjgv.mongodb.net/")
SECRET_KEY = "supersecretkey123"
ADMIN_STATIC_PASSWORD = os.getenv("ADMIN_STATIC_PASSWORD", "admin123")

SMTP_HOST = os.getenv("SMTP_HOST")
SMTP_PORT = int(os.getenv("SMTP_PORT", "0") or 0)
SMTP_USER = os.getenv("SMTP_USER")
SMTP_PASS = os.getenv("SMTP_PASS")
SMTP_FROM = os.getenv("SMTP_FROM", "scholarships@example.com")

UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), "uploads")
ALLOWED_EXT = {"pdf","png","jpg","jpeg"}

app = Flask(__name__)
app.config["SECRET_KEY"] = SECRET_KEY
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

client = MongoClient(MONGO_URI)
db = client["scholarship_portal"]
users = db["users"]
applications = db["applications"]
notifications = db["notifications"]

def seed_data():
    # Seed reviewer user if not exists
    if not users.find_one({"email":"reviewer@example.com"}):
        users.insert_one({
            "name":"Default Reviewer",
            "email":"reviewer@example.com",
            "phone":"0000000000",
            "password": generate_password_hash("reviewer123"),
            "role":"reviewer",
            "created_at": datetime.utcnow()
        })

def current_user():
    uid = session.get("user")
    if not uid: return None
    u = users.find_one({"_id": ObjectId(uid)})
    return u

def login_required():
    if not session.get("user"):
        flash("Please login first.","error")
        return False
    return True

def allowed_file(filename):
    return "." in filename and filename.rsplit(".",1)[1].lower() in ALLOWED_EXT

def send_email(to, subject, body):
    # If SMTP configured, send real email; also store in DB.
    msg = {"to":to,"subject":subject,"body":body,"created_at":datetime.utcnow()}
    notifications.insert_one(msg)
    if SMTP_HOST and SMTP_PORT and SMTP_USER and SMTP_PASS:
        try:
            email = EmailMessage()
            email["From"] = SMTP_FROM
            email["To"] = to
            email["Subject"] = subject
            email.set_content(body)
            with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as s:
                s.starttls()
                s.login(SMTP_USER, SMTP_PASS)
                s.send_message(email)
        except Exception as e:
            print("SMTP error:", e)
    else:
        print("Email (simulated):", msg)

@app.before_request
def ensure_seed():
    seed_data()

@app.route("/")
def index():
    if session.get("user"):
        return redirect(url_for("dashboard"))
    return render_template("index.html")

@app.post("/register")
def register():
    name = request.form.get("name","").strip()
    phone = request.form.get("phone","").strip()
    email = request.form.get("email","").strip().lower()
    password = request.form.get("password","")
    if users.find_one({"email":email}):
        flash("Email already registered. Please login.","error")
        return redirect(url_for("index"))
    uid = users.insert_one({
        "name":name, "phone":phone, "email":email,
        "password": generate_password_hash(password),
        "role":"student", "created_at": datetime.utcnow()
    }).inserted_id
    session["user"] = str(uid)
    flash("Registration successful. Welcome!","success")
    return redirect(url_for("dashboard"))

@app.post("/login")
def login():
    email = request.form.get("email","").strip().lower()
    password = request.form.get("password","")
    u = users.find_one({"email":email})
    if not u or not check_password_hash(u["password"], password):
        flash("Invalid credentials.","error")
        return redirect(url_for("index"))
    session["user"] = str(u["_id"])
    flash("Logged in.","success")
    return redirect(url_for("dashboard"))

@app.get("/logout")
def logout():
    session.clear()
    flash("You have been logged out.","success")
    return redirect(url_for("index"))

@app.get("/dashboard")
def dashboard():
    if not login_required(): return redirect(url_for("index"))
    u = current_user()
    my_apps = list(applications.find({"user_id": u["_id"]}).sort("created_at",-1))
    return render_template("dashboard.html", user=u, applications=my_apps)

@app.route("/upload", methods=["GET","POST"])
def upload_certificate():
    if not login_required(): return redirect(url_for("index"))
    if request.method == "POST":
        if "certificate" not in request.files:
            flash("No file provided.","error")
            return redirect(request.url)
        f = request.files["certificate"]
        if f.filename == "" or not allowed_file(f.filename):
            flash("Invalid file type.","error")
            return redirect(request.url)
        os.makedirs(UPLOAD_FOLDER, exist_ok=True)
        filename = f"{ObjectId()}.{f.filename.rsplit('.',1)[1].lower()}"
        path = os.path.join(UPLOAD_FOLDER, filename)
        f.save(path)
        u = current_user()
        users.update_one({"_id": u["_id"]}, {"$set":{"last_certificate": filename}})
        flash("Certificate uploaded.","success")
        return redirect(url_for("choose_category"))
    return render_template("upload.html")

@app.get("/choose")
def choose_category():
    if not login_required(): return redirect(url_for("index"))
    return render_template("choose_category.html")

@app.get("/choose/<category>")
def choose_subcategory(category):
    if not login_required(): return redirect(url_for("index"))
    submap = {
        "Academic":["Merit Elite","Need-Based","Research Grant"],
        "Sports":["Athletics","Cricket","Football","Badminton"],
        "Clubs":["Robotics Club","Cultural Club","NSS","Debate Society"]
    }
    subs = submap.get(category, [])
    return render_template("choose_subcategory.html", category=category, subcategories=subs)

@app.route("/confirm/<category>/<subcategory>", methods=["GET","POST"])
def confirm_application(category, subcategory):
    if not login_required(): return redirect(url_for("index"))
    u = current_user()
    cert = u.get("last_certificate")
    cert_path = os.path.join(UPLOAD_FOLDER, cert) if cert else None
    preview = None; is_image=False
    if cert_path and os.path.exists(cert_path):
        mime, _ = mimetypes.guess_type(cert_path)
        if mime and mime.startswith("image/"):
            with open(cert_path, "rb") as fp:
                b64 = base64.b64encode(fp.read()).decode("ascii")
                preview = f"data:{mime};base64,{b64}"
                is_image=True
    if request.method == "POST":
        app_doc = {
            "user_id": u["_id"],
            "user_name": u["name"],
            "user_email": u["email"],
            "certificate_filename": cert,
            "category": category,
            "subcategory": subcategory,
            "status":"Submitted",
            "score": None,
            "reviewer_id": None,
            "created_at": datetime.utcnow()
        }
        aid = applications.insert_one(app_doc).inserted_id
        send_email(u["email"], "Scholarship Submission Received",
                   f"Hi {u['name']}, your application ({category} - {subcategory}) was received. ID: {aid}.")
        flash("Application submitted. A confirmation email was sent.","success")
        return redirect(url_for("dashboard"))
    return render_template("confirm_application.html",
                           user=u, category=category, subcategory=subcategory,
                           certificate_preview=preview, certificate_is_image=is_image,
                           certificate_filename=cert)

@app.get("/uploads/<path:filename>")
def download_certificate(filename):
    # For reviewer preview
    return send_from_directory(UPLOAD_FOLDER, filename, as_attachment=False)

# -------- Admin & Reviewer Workflow --------

@app.route("/admin-login", methods=["GET","POST"])
def admin_login():
    if request.method == "POST":
        pw = request.form.get("password","")
        if pw == ADMIN_STATIC_PASSWORD:
            session["admin"] = True
            return redirect(url_for("admin_dashboard"))
        flash("Invalid admin password.","error")
    return render_template("admin_login.html")

@app.get("/admin")
def admin_dashboard():
    if not session.get("admin"):
        return redirect(url_for("admin_login"))
    us = list(users.find().sort("created_at",-1))
    apps = list(applications.find().sort("created_at",-1))
    revs = list(users.find({"role":"reviewer"}))
    return render_template("admin_dashboard.html", users=us, applications=apps, reviewers=revs)

@app.post("/admin/promote/<user_id>")
def promote_reviewer(user_id):
    if not session.get("admin"):
        return redirect(url_for("admin_login"))
    users.update_one({"_id": ObjectId(user_id)}, {"$set":{"role":"reviewer"}})
    flash("User promoted to reviewer.","success")
    return redirect(url_for("admin_dashboard"))

@app.post("/admin/assign/<app_id>")
def assign_reviewer(app_id):
    if not session.get("admin"):
        return redirect(url_for("admin_login"))
    reviewer_email = request.form.get("reviewer_email")
    r = users.find_one({"email": reviewer_email})
    if not r:
        flash("Reviewer not found.","error")
        return redirect(url_for("admin_dashboard"))
    applications.update_one({"_id": ObjectId(app_id)}, {"$set":{"reviewer_id": r["_id"], "status":"Under Review"}})
    send_email(r["email"], "New Review Assignment", f"You have been assigned application {app_id}.")
    flash("Reviewer assigned.","success")
    return redirect(url_for("admin_dashboard"))

@app.get("/reviewer")
def reviewer_dashboard():
    u = current_user()
    if not u or u.get("role") != "reviewer":
        flash("Reviewer access required.","error")
        return redirect(url_for("dashboard"))
    my_apps = list(applications.find({"reviewer_id": u["_id"]}).sort("created_at",-1))
    return render_template("reviewer_dashboard.html", assignments=my_apps)

@app.post("/review/score/<app_id>")
def score_application(app_id):
    u = current_user()
    if not u or u.get("role") != "reviewer":
        flash("Reviewer access required.","error")
        return redirect(url_for("dashboard"))
    score = int(request.form.get("score","0"))
    comment = request.form.get("comment","").strip()
    applications.update_one({"_id": ObjectId(app_id)}, {"$set":{"score":score, "review_comment":comment, "status":"Scored"}})
    a = applications.find_one({"_id": ObjectId(app_id)})
    send_email(a["user_email"], "Application Scored", f"Your application {app_id} received a score of {score}.")
    flash("Score submitted.","success")
    return redirect(url_for("reviewer_dashboard"))

@app.post("/admin/decide/<app_id>")
def decide_application(app_id):
    if not session.get("admin"):
        return redirect(url_for("admin_login"))
    decision = request.form.get("decision","Approved")
    applications.update_one({"_id": ObjectId(app_id)}, {"$set":{"status":decision}})
    a = applications.find_one({"_id": ObjectId(app_id)})
    send_email(a["user_email"], f"Scholarship {decision}", f"Your application {app_id} is {decision}.")
    flash("Decision sent to applicant.","success")
    return redirect(url_for("admin_dashboard"))

if __name__ == "__main__":
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    app.run(debug=True)
