import copy
import email.message
import json
import os
import re
import secrets
import smtplib
import ssl
import time
import uuid
from datetime import datetime
from functools import wraps
from pathlib import Path
from threading import Lock

from flask import (Flask, abort, flash, redirect, render_template, request,
                   session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

BASE = Path(__file__).parent
DATA_DIR = BASE / "data"
DATA_FILE = DATA_DIR / "portfolio.json"
ADMIN_SETTINGS_FILE = DATA_DIR / "admin.json"
STATIC = BASE / "static"
UPLOAD_DIR = STATIC / "uploads"
ALLOWED_EXT = {"png", "jpg", "jpeg", "webp", "gif"}
CERTIFICATE_EXT = ALLOWED_EXT | {"pdf"}
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
PROJECT_ROLES = ("Frontend", "Backend", "Full-Stack")
DATA_DIR.mkdir(exist_ok=True)


def _save_admin_settings(username, password_hash):
    temp_file = ADMIN_SETTINGS_FILE.with_suffix(".tmp")
    temp_file.write_text(json.dumps({"username": username, "password_hash": password_hash}),
                         encoding="utf-8")
    temp_file.replace(ADMIN_SETTINGS_FILE)


def _load_admin_settings():
    if ADMIN_SETTINGS_FILE.exists():
        settings = json.loads(ADMIN_SETTINGS_FILE.read_text(encoding="utf-8"))
        if (not isinstance(settings, dict) or not isinstance(settings.get("username"), str)
                or not isinstance(settings.get("password_hash"), str)):
            raise ValueError("Admin settings file has an invalid format.")
        return settings

    username = os.environ.get("ADMIN_USERNAME") or "admin"
    password = os.environ.get("ADMIN_PASSWORD")
    if not password:
        print("WARNING: ADMIN_PASSWORD is not set. Using the fallback password "
              "'adminPAS'. Set ADMIN_PASSWORD before putting this online.")
        password = "adminPAS"
    settings = {"username": username, "password_hash": generate_password_hash(password)}
    _save_admin_settings(settings["username"], settings["password_hash"])
    return settings


_admin_settings = _load_admin_settings()
ADMIN_USER = os.environ.get("ADMIN_USERNAME") or _admin_settings["username"]
_pw = os.environ.get("ADMIN_PASSWORD")
ADMIN_HASH = generate_password_hash(_pw) if _pw else _admin_settings["password_hash"]
GMAIL_ADDRESS = os.environ.get("GMAIL_ADDRESS", "")
GMAIL_APP_PASSWORD = os.environ.get("GMAIL_APP_PASSWORD", "")


def _secret_key():
    env = os.environ.get("SECRET_KEY")
    if env:
        return env
    f = DATA_DIR / ".secret_key"
    if not f.exists():
        f.write_text(secrets.token_hex(32))
    return f.read_text().strip()


app = Flask(__name__)
app.config.update(SECRET_KEY=_secret_key(), MAX_CONTENT_LENGTH=6 * 1024 * 1024,
                  SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_HTTPONLY=True)

# ---------------------------------------------------------------- content
DEFAULT = {
    "profile": {
        "first_name": "Drae", "last_name": "Andalleon",
        "full_name": "Justin Paul Andrae Andalleon",
        "tagline": "I’m an aspiring IT professional who enjoys solving problems and exploring new technologies. Technology enthusiast. Always learning, always growing.",
        "intro": "I’m an Information Technology student at FEU Cavite. I’m motivated and adaptable, I’m willing to learn new skills, and I work well under pressure. I’m interested in technology and programming, and I aspire to become a skilled IT professional. My goal is to keep improving my knowledge and abilities and use them to create useful, innovative solutions.",
        "photo": "img/profile.jpg",
    },
    "contact": {
        "phone": "+63 977 774 3910", "email": "dreimarinduque14@gmail.com",
        "github": "https://github.com/SleepyDraee",
        "linkedin": "https://www.linkedin.com/in/justin-paul-andrae-andalleon-a14229292",
    },
    "education": [
        {"id": "edu1", "school": "Far Eastern University", "meta": "BS Information Technology · 2024 – 2026"},
        {"id": "edu2", "school": "STI College Tagaytay", "meta": "BS Information Technology · 2023 – 2024"},
        {"id": "edu3", "school": "De La Salle University – Dasmariñas", "meta": "BS Electronics Engineering · 2023"},
    ],
    "skills": [  # placeholder levels: adjust them in admin mode
        {"id": "sk1", "name": "Java", "level": 70},
        {"id": "sk2", "name": "HTML", "level": 85},
        {"id": "sk3", "name": "CSS", "level": 80},
        {"id": "sk4", "name": "C#", "level": 60},
        {"id": "sk5", "name": "Python", "level": 65},
        {"id": "sk6", "name": "TypeScript", "level": 50},
        {"id": "sk7", "name": "Graphic Design", "level": 80},
    ],
    "experience": [
        {"id": "exp1", "org": "CREOTEC Philippines Inc.", "meta": "Work immersion",
         "desc": "Led a team in testing code and gave constructive feedback to the coding and design team, helping deliver high-quality work and stronger collaboration."},
        {"id": "exp2", "org": "Farmer’s Table", "meta": "Barista / Bartender, part-time · Sept 2024 – Jan 2025",
         "desc": "Worked three months making coffee lattes and other beverages. Reference: Rhona Coronel (contact details available on request)."},
    ],
    "certificates": [
        {"id": "cert1", "title": "National Certificate III in Visual Graphic Design",
         "detail": "TESDA National Certificate III in Visual Graphic Design.", "img": "img/NCII.png"},
        {"id": "cert2", "title": "Resume", "detail": "View my resume and professional background.", "img": "img/Resume.png"},
    ],
    "projects": [
        {"id": "proj1", "title": "Adopt Me", "role": "Frontend",
         "blurb": "An adoptable-pet discovery experience for finding a new companion.",
         "detail": "Adopt Me is a pet adoption website that helps visitors discover adoptable pets and view the information needed to choose a companion.",
         "tags": ["HTML", "CSS", "JavaScript", "Web Development"],
         "url": "https://sleepydraee.github.io/Adopt-me/", "repo": "", "img": "img/adopt-thumbnail.png"},
        {"id": "proj2", "title": "Online Resume", "role": "Frontend",
         "blurb": "A first version of my online resume, created as an activity to showcase my background and skills. I plan to keep improving and expanding it.",
         "detail": "Created as an activity, this online resume presents my background and skills in a web format. I plan to continue refining its design and adding more details over time.",
         "tags": ["HTML", "CSS", "JavaScript"],
         "url": "https://sleepydraee.github.io/Online-Resume/", "repo": "", "img": "img/online-resume.png"},
    ],
    "messages": [],
}


def F(name, label, type="text", required=False, choices=None):
    field = {"name": name, "label": label, "type": type, "required": required}
    if choices:
        field["choices"] = choices
    return field


# Describes every editable thing. One generic form/route set uses these.
COLLECTIONS = {
    "education": {"label": "education entry", "tab": "education", "anchor": "about",
                  "fields": [F("school", "School", required=True), F("meta", "Program · Years")]},
    "skills": {"label": "skill", "tab": "skills", "anchor": "about",
               "fields": [F("name", "Skill", required=True), F("level", "Knowledge level (%)", "range")]},
    "experience": {"label": "work entry", "tab": "experience", "anchor": "about",
                   "fields": [F("org", "Organization", required=True), F("meta", "Role · Dates"),
                              F("desc", "Description", "textarea")]},
    "certificates": {"label": "certificate", "tab": None, "anchor": "certificates",
                     "fields": [F("title", "Title", required=True), F("detail", "Description", "textarea"),
                                F("img", "Certificate image or PDF", "certificate_file")]},
    "projects": {"label": "project", "tab": None, "anchor": "projects",
                 "fields": [F("title", "Title", required=True),
                            F("role", "My role on this project", "select", True, PROJECT_ROLES),
                            F("blurb", "Short summary", "textarea", True),
                            F("detail", "Full description", "textarea"),
                            F("tags", "Tags (comma-separated)", "tags"),
                            F("url", "Live project link", "url"), F("repo", "Code link", "url"),
                            F("img", "Thumbnail image", "image")]},
}
SINGLES = {
    "profile": {"label": "profile", "anchor": "home",
                "fields": [F("first_name", "Display first name", required=True),
                           F("last_name", "Display last name", required=True),
                           F("full_name", "Full name (header, footer, page title)", required=True),
                           F("tagline", "Home introduction", "textarea"),
                           F("intro", "About me introduction", "textarea"),
                           F("photo", "Profile photo", "image")]},
    "contact": {"label": "contact details", "anchor": "contact",
                "fields": [F("phone", "Phone", "tel"), F("email", "Email", "email", True),
                           F("github", "GitHub link", "url"), F("linkedin", "LinkedIn link", "url")]},
}

# ---------------------------------------------------------------- storage
_lock = Lock()


def _write(data):
    tmp = DATA_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(DATA_FILE)  # atomic: a crash never leaves a half-written file


def load():
    with _lock:
        if not DATA_FILE.exists():
            _write(DEFAULT)
        data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    for key, val in DEFAULT.items():
        data.setdefault(key, copy.deepcopy(val))
    return data


def save(data):
    with _lock:
        _write(data)


# ---------------------------------------------------------------- helpers
def to_pct(raw, fallback):
    try:
        return max(0, min(100, int(raw)))
    except (TypeError, ValueError):
        return fallback


def save_upload(up):
    ext = up.filename.rsplit(".", 1)[-1].lower()
    UPLOAD_DIR.mkdir(exist_ok=True)
    name = f"{uuid.uuid4().hex}.{ext}"
    up.save(UPLOAD_DIR / name)
    return f"uploads/{name}"


def remove_upload(path):
    if path and path.startswith("uploads/"):  # never touch the bundled images
        (STATIC / path).unlink(missing_ok=True)


def parse(fields, old):
    """Validate the submitted form. Returns (values, errors)."""
    out, errors, uploads = {}, [], {}
    for f in fields:
        n, t, label = f["name"], f["type"], f["label"]
        if t in ("image", "certificate_file"):
            up = request.files.get(n)
            if up and up.filename:
                ext = up.filename.rsplit(".", 1)[-1].lower()
                allowed_ext = CERTIFICATE_EXT if t == "certificate_file" else ALLOWED_EXT
                valid_pdf = ext != "pdf" or up.stream.read(5) == b"%PDF-"
                up.stream.seek(0)
                if ext in allowed_ext and valid_pdf:
                    uploads[n] = up
                else:
                    accepted = "a PNG, JPG, WEBP, GIF or PDF file" if t == "certificate_file" else "a PNG, JPG, WEBP or GIF image"
                    errors.append(f"{label}: use {accepted}.")
            continue
        if t == "range":  # slider value, or the typed number if it was changed
            prev = to_pct(old.get(n), 50)
            slider = to_pct(request.form.get(n), prev)
            typed = to_pct(request.form.get(n + "_num"), prev)
            out[n] = typed if typed != prev else slider
            continue
        val = request.form.get(n, "").strip()
        if t == "select":
            if val and val not in f["choices"]:
                errors.append(f"{label}: choose one of the listed options.")
            if f["required"] and not val:
                errors.append(f"{label} is required.")
            out[n] = val
            continue
        if f["required"] and not val:
            errors.append(f"{label} is required.")
        if t == "url" and val and not re.match(r"https?://", val, re.I):
            errors.append(f"{label} must start with http:// or https://")
        if t == "email" and val and not EMAIL_RE.match(val):
            errors.append(f"{label} is not a valid email address.")
        out[n] = ([x.strip() for x in val.split(",") if x.strip()] if t == "tags" else val[:2000])
    if not errors:  # only store files once everything else is valid
        for n, up in uploads.items():
            out[n] = save_upload(up)
    return out, errors


def apply(spec, target, values):
    for f in spec["fields"]:
        if f["type"] in ("image", "certificate_file") and f["name"] in values:
            remove_upload(target.get(f["name"]))
    target.update(values)


def back_url(spec):
    return url_for("index", tab=spec.get("tab"), _anchor=spec["anchor"])


def find(items, item_id):
    return next((i for i in items if i["id"] == item_id), None) or abort(404)


def csrf_token():
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_hex(16)
    return session["_csrf"]


def admin_required(fn):
    @wraps(fn)
    def wrapper(*a, **kw):
        if not session.get("admin"):
            flash("Log in as admin first.", "error")
            return redirect(url_for("login"))
        return fn(*a, **kw)
    return wrapper


@app.before_request
def csrf_protect():
    if request.method == "POST":
        sent = request.form.get("_csrf", "").encode()
        good = session.get("_csrf", "").encode()
        if not good or not secrets.compare_digest(sent, good):
            abort(400)


@app.context_processor
def inject():
    theme = request.cookies.get("theme")
    return {"d": load(), "is_admin": bool(session.get("admin")),
            "theme": theme if theme in ("light", "dark") else "",
            "year": datetime.now().year, "csrf_token": csrf_token}


@app.template_filter("tel")
def tel_filter(v):
    return re.sub(r"[^\d+]", "", v or "")


@app.errorhandler(400)
@app.errorhandler(404)
@app.errorhandler(413)
def error(e):
    msg = {400: "That request could not be verified. Go back, refresh the page and try again.",
           404: "That page does not exist.", 413: "That file is too large (6 MB max)."}
    return render_template("error.html", code=e.code, msg=msg.get(e.code, "Something went wrong.")), e.code


# ---------------------------------------------------------------- public pages
@app.route("/")
def index():
    tab = request.args.get("tab", "education")
    return render_template("index.html", tab=tab if tab in ("education", "experience") else "education",
                           form={}, errors={})


@app.route("/projects/<item_id>")
def project(item_id):
    item = find(load()["projects"], item_id)
    return render_template("detail.html", kind="projects", item=item,
                           back=url_for("index", _anchor="projects"))


@app.route("/certificates/<item_id>")
def certificate(item_id):
    item = find(load()["certificates"], item_id)
    return render_template("detail.html", kind="certificates", item=item,
                           back=url_for("index", _anchor="certificates"))


@app.post("/contact")
def contact():
    f = request.form
    if f.get("website"):  # honeypot field: only bots fill it
        return redirect(url_for("index"))
    name, mail, text = f.get("name", "").strip(), f.get("mail", "").strip(), f.get("msg", "").strip()
    errors = {}
    if not name or len(name) > 100:
        errors["name"] = True
    if not EMAIL_RE.match(mail) or len(mail) > 200:
        errors["mail"] = True
    if not text or len(text) > 2000:
        errors["msg"] = True
    if errors:
        return render_template("index.html", tab="education", form=f, errors=errors), 400
    data = load()
    data["messages"].insert(0, {"id": uuid.uuid4().hex[:8], "name": name, "email": mail, "text": text,
                                "at": datetime.now().strftime("%Y-%m-%d %H:%M")})
    del data["messages"][200:]
    save(data)
    if not GMAIL_ADDRESS or not GMAIL_APP_PASSWORD:
        flash("Your message was saved, but email forwarding is not configured.", "error")
    else:
        message = email.message.EmailMessage()
        message["Subject"] = "New portfolio contact message"
        message["From"] = GMAIL_ADDRESS
        message["To"] = GMAIL_ADDRESS
        message["Reply-To"] = mail
        message.set_content(f"From: {name} <{mail}>\n\n{text}")
        try:
            with smtplib.SMTP("smtp.gmail.com", 587, timeout=15) as server:
                server.starttls(context=ssl.create_default_context())
                server.login(GMAIL_ADDRESS, GMAIL_APP_PASSWORD)
                server.send_message(message)
        except (OSError, smtplib.SMTPException):
            app.logger.exception("Could not forward contact message to Gmail")
            flash("Your message was saved, but email delivery failed.", "error")
        else:
            flash("Thanks! Your message was emailed to the portfolio owner.", "ok")
    return redirect(url_for("index", _anchor="contact"))


@app.post("/theme")
def toggle_theme():
    new = "light" if request.cookies.get("theme") == "dark" else "dark"
    resp = redirect(request.referrer or url_for("index"))
    resp.set_cookie("theme", new, max_age=31536000, samesite="Lax")
    return resp


# ---------------------------------------------------------------- admin auth
@app.route("/admin/login", methods=["GET", "POST"])
def login():
    if session.get("admin"):
        return redirect(url_for("index"))
    if request.method == "POST":
        u, p = request.form.get("username", ""), request.form.get("password", "")
        if secrets.compare_digest(u.encode(), ADMIN_USER.encode()) and check_password_hash(ADMIN_HASH, p):
            session.clear()
            session["admin"] = True
            flash("Logged in as admin. Changes save instantly.", "ok")
            return redirect(url_for("index"))
        time.sleep(0.6)  # slows down password guessing
        flash("Wrong username or password.", "error")
    return render_template("login.html")


@app.post("/admin/logout")
def logout():
    session.clear()
    flash("Logged out.", "ok")
    return redirect(url_for("index"))


@app.route("/admin/account", methods=["GET", "POST"])
@admin_required
def account():
    global ADMIN_USER, ADMIN_HASH
    username_locked = bool(os.environ.get("ADMIN_USERNAME"))
    password_locked = bool(os.environ.get("ADMIN_PASSWORD"))
    submitted_username = ADMIN_USER

    if request.method == "POST":
        submitted_username = request.form.get("username", ADMIN_USER).strip()
        current_password = request.form.get("current_password", "")
        new_password = request.form.get("new_password", "")
        confirm_password = request.form.get("confirm_password", "")
        errors = []

        if not check_password_hash(ADMIN_HASH, current_password):
            errors.append("Current password is incorrect.")
        if username_locked and request.form.get("username", ADMIN_USER).strip() != ADMIN_USER:
            errors.append("Username is controlled by the ADMIN_USERNAME environment variable.")
        if password_locked and (new_password or confirm_password):
            errors.append("Password is controlled by the ADMIN_PASSWORD environment variable.")
        if not username_locked and (not submitted_username or len(submitted_username) > 100):
            errors.append("Username must be between 1 and 100 characters.")
        if not password_locked and new_password:
            if len(new_password) < 12:
                errors.append("New password must be at least 12 characters.")
            if new_password != confirm_password:
                errors.append("New password and confirmation do not match.")
        elif confirm_password:
            errors.append("Enter a new password before confirming it.")

        if errors:
            for error_message in errors:
                flash(error_message, "error")
            return render_template("account.html", username=submitted_username,
                                   username_locked=username_locked,
                                   password_locked=password_locked), 400

        if username_locked and password_locked:
            flash("Admin credentials are controlled by environment variables.", "error")
            return redirect(url_for("account"))

        settings = _load_admin_settings()
        if not username_locked:
            settings["username"] = submitted_username
            ADMIN_USER = submitted_username
        if not password_locked and new_password:
            settings["password_hash"] = generate_password_hash(new_password)
            ADMIN_HASH = settings["password_hash"]
        _save_admin_settings(settings["username"], settings["password_hash"])
        session.clear()
        flash("Admin login updated. Log in again with your new credentials.", "ok")
        return redirect(url_for("login"))

    return render_template("account.html", username=ADMIN_USER,
                           username_locked=username_locked,
                           password_locked=password_locked)


# ---------------------------------------------------------------- admin: add / edit / remove
def _edit(kind, item_id):
    spec = COLLECTIONS.get(kind) or abort(404)
    data = load()
    item = find(data[kind], item_id) if item_id else None
    if request.method == "POST":
        values, errors = parse(spec["fields"], item or {})
        if not errors:
            if item is None:
                item = {"id": uuid.uuid4().hex[:8]}
                data[kind].append(item)
            apply(spec, item, values)
            save(data)
            flash(f"Saved {spec['label']}.", "ok")
            return redirect(back_url(spec))
        for e in errors:
            flash(e, "error")
        item = {**(item or {}), **values}
    return render_template(
        "form.html", spec=spec, item=item or {}, cancel=back_url(spec),
        title=f"{'Edit' if item_id else 'Add'} {spec['label']}",
        delete_url=url_for("delete_item", kind=kind, item_id=item_id) if item_id else None)


@app.route("/admin/<kind>/new", methods=["GET", "POST"])
@admin_required
def new_item(kind):
    return _edit(kind, None)


@app.route("/admin/<kind>/<item_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_item(kind, item_id):
    return _edit(kind, item_id)


@app.route("/admin/<kind>/<item_id>/delete", methods=["GET", "POST"])
@admin_required
def delete_item(kind, item_id):  # GET = "are you sure?" page, POST = delete
    spec = COLLECTIONS.get(kind) or abort(404)
    data = load()
    item = find(data[kind], item_id)
    if request.method == "POST":
        for f in spec["fields"]:
            if f["type"] in ("image", "certificate_file"):
                remove_upload(item.get(f["name"]))
        data[kind].remove(item)
        save(data)
        flash(f"Removed {spec['label']}.", "ok")
        return redirect(back_url(spec))
    name = item.get("title") or item.get("name") or item.get("school") or item.get("org")
    return render_template("confirm.html", name=name, spec=spec, cancel=back_url(spec))


@app.route("/admin/site/<name>", methods=["GET", "POST"])
@admin_required
def edit_site(name):
    spec = SINGLES.get(name) or abort(404)
    data = load()
    target = data[name]
    back = url_for("index", _anchor=spec["anchor"])
    if request.method == "POST":
        values, errors = parse(spec["fields"], target)
        if not errors:
            apply(spec, target, values)
            save(data)
            flash(f"Saved {spec['label']}.", "ok")
            return redirect(back)
        for e in errors:
            flash(e, "error")
        target = {**target, **values}
    return render_template("form.html", spec=spec, item=target, cancel=back,
                           title=f"Edit {spec['label']}", delete_url=None)


@app.post("/admin/skills/levels")
@admin_required
def skill_levels():
    data = load()
    for s in data["skills"]:
        slider = to_pct(request.form.get(f"slider_{s['id']}"), s["level"])
        typed = to_pct(request.form.get(f"num_{s['id']}"), s["level"])
        s["level"] = typed if typed != s["level"] else slider
    save(data)
    flash("Skill levels saved.", "ok")
    return redirect(url_for("index", tab="skills", _anchor="about"))


@app.route("/admin/messages")
@admin_required
def messages():
    return render_template("messages.html")


@app.post("/admin/messages/<mid>/delete")
@admin_required
def delete_message(mid):
    data = load()
    data["messages"] = [m for m in data["messages"] if m["id"] != mid]
    save(data)
    flash("Message deleted.", "ok")
    return redirect(url_for("messages"))


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
