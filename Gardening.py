import os
import uuid
from flask import Flask, render_template, url_for, request, redirect, session, flash, send_from_directory
from datetime import timedelta
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from db import get_db, DB_PATH

# --------------- Config ---------------
UPLOAD_FOLDER = os.path.join("static", "uploads")
ALLOWED_EXT = {"png", "jpg", "jpeg", "gif"}

app = Flask(__name__)
app.secret_key = "fruit"
app.permanent_session_lifetime = timedelta(minutes=60)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXT


# --------------- Helpers / Decorators ---------------
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user" not in session or session.get("role") != "Admin":
            flash("Admin access only!", "error")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated_function


def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user" not in session:
            flash("Please log in first.", "error")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated_function


# --------------- Admin Routes ---------------
@app.route("/admin/users")
@admin_required
def manage_users():
    db = get_db()
    try:
        cursor = db.cursor()
        cursor.execute("SELECT id, username, role FROM users")
        users = cursor.fetchall()
    finally:
        db.close()
    return render_template("admin_users.html", users=users)


@app.route("/admin/tips")
@admin_required
def admin_tips():
    db = get_db()
    try:
        cursor = db.cursor()
        cursor.execute("SELECT * FROM gardening_tips ORDER BY id DESC")
        tips = cursor.fetchall()
    finally:
        db.close()
    return render_template("admin_tips.html", tips=tips)


@app.route("/admin/tips/add", methods=["GET", "POST"])
@admin_required
def add_tip():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        content = request.form.get("content", "").strip()
        imgfile = request.files.get("image")
        filename = None

        if imgfile and imgfile.filename != "" and allowed_file(imgfile.filename):
            ext = imgfile.filename.rsplit(".", 1)[1].lower()
            filename = f"{uuid.uuid4().hex}.{ext}"
            imgfile.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))

        db = get_db()
        try:
            cursor = db.cursor()
            cursor.execute("INSERT INTO gardening_tips (title, content, image) VALUES (?, ?, ?)",
                           (title, content, filename))
            db.commit()
        finally:
            db.close()

        flash("Tip added successfully!", "info")
        return redirect(url_for("admin_tips"))

    return render_template("tip_add.html")


@app.route("/admin/tips/<int:tip_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_tip(tip_id):
    db = get_db()
    try:
        cursor = db.cursor()
        cursor.execute("SELECT * FROM gardening_tips WHERE id=?", (tip_id,))
        tip = cursor.fetchone()

        if not tip:
            flash("Tip not found.", "error")
            return redirect(url_for("admin_tips"))

        if request.method == "POST":
            title = request.form.get("title", "").strip()
            content = request.form.get("content", "").strip()
            imgfile = request.files.get("image")
            filename = tip["image"]

            if imgfile and imgfile.filename != "" and allowed_file(imgfile.filename):
                ext = imgfile.filename.rsplit(".", 1)[1].lower()
                filename = f"{uuid.uuid4().hex}.{ext}"
                imgfile.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))

            cursor.execute("UPDATE gardening_tips SET title=?, content=?, image=? WHERE id=?",
                           (title, content, filename, tip_id))
            db.commit()
            flash("Tip updated.", "info")
            return redirect(url_for("admin_tips"))

    finally:
        db.close()

    return render_template("tip_edit.html", tip=tip)


@app.route("/admin/tips/<int:tip_id>/delete", methods=["POST"])
@admin_required
def delete_tip(tip_id):
    db = get_db()
    try:
        cursor = db.cursor()
        cursor.execute("SELECT image FROM gardening_tips WHERE id=?", (tip_id,))
        row = cursor.fetchone()
        if row and row["image"]:
            imgpath = os.path.join(app.config["UPLOAD_FOLDER"], row["image"])
            if os.path.exists(imgpath):
                try:
                    os.remove(imgpath)
                except Exception as e:
                    print("Failed to remove image:", e)

        cursor.execute("DELETE FROM gardening_tips WHERE id=?", (tip_id,))
        cursor.execute("DELETE FROM comments WHERE tip_id=?", (tip_id,))
        cursor.execute("DELETE FROM favorites WHERE tip_id=?", (tip_id,))
        db.commit()
        flash("Tip deleted.", "info")
    finally:
        db.close()

    return redirect(url_for("admin_tips"))


# --------------- Public Routes ---------------
@app.route("/")
def home():
    if "user" not in session:
        flash("Please log in first.")
        return redirect(url_for('login'))

    db = get_db()
    cursor = db.cursor()

    # Get latest uploads
    cursor.execute("""
        SELECT u.id, u.image, u.description, u.timestamp, usr.username,
               (SELECT COUNT(*) FROM favorites f WHERE f.tip_id = u.id) as fav_count
        FROM uploads u
        JOIN users usr ON u.user_id = usr.id
        ORDER BY u.timestamp DESC
        LIMIT 8
    """)
    uploads_raw = cursor.fetchall()

    # Convert sqlite3.Row to dict so we can modify
    uploads = []
    for u in uploads_raw:
        u_dict = dict(u)

        # Fetch comments for each upload
        cursor.execute("""
            SELECT c.comment, c.timestamp, usr.username
            FROM comments c
            JOIN users usr ON c.user_id = usr.id
            WHERE c.upload_id=?
            ORDER BY c.timestamp ASC
        """, (u["id"],))
        u_dict["comments"] = [dict(c) for c in cursor.fetchall()]

        uploads.append(u_dict)

    # Highlight the upload with the most favorites
    if uploads:
        max_fav = max(uploads, key=lambda x: x["fav_count"])
        max_fav["highlight"] = True

    # Check which uploads the current user has favorited
    user_fav = {}
    cursor.execute("SELECT id FROM users WHERE username=?", (session['user'],))
    current_user = cursor.fetchone()
    if current_user:
        cursor.execute("SELECT tip_id FROM favorites WHERE user_id=?", (current_user['id'],))
        favorites = cursor.fetchall()
        user_fav = {f["tip_id"]: True for f in favorites}

    db.close()

    return render_template(
        "index.html",
        uploads=uploads,
        user=session["user"],
        user_fav=user_fav
    )

@app.route("/tips")
def tips():
    db = get_db()
    try:
        cursor = db.cursor()
        cursor.execute("SELECT * FROM gardening_tips ORDER BY id DESC")
        tips = cursor.fetchall()
    finally:
        db.close()
    return render_template("tips.html", tips=tips)


@app.route("/tips/<int:tip_id>", methods=["GET", "POST"])
def tip_details(tip_id):
    db = get_db()
    try:
        cursor = db.cursor()
        cursor.execute("SELECT * FROM gardening_tips WHERE id=?", (tip_id,))
        tip = cursor.fetchone()
        if not tip:
            flash("Tip not found.", "error")
            return redirect(url_for("tips"))

        # Fetch current user
        user = None
        if "user" in session:
            cursor.execute("SELECT id FROM users WHERE username=?", (session["user"],))
            user = cursor.fetchone()

        # Handle comment submission
        if request.method == "POST" and user:
            comment_text = request.form.get("comment", "").strip()
            if comment_text:
                cursor.execute("INSERT INTO comments (user_id, upload_id, comment) VALUES (?, ?, ?)",
                               (user["id"], tip_id, comment_text))
                db.commit()
            elif "user" not in session:
                flash("Please log in to comment.", "error")
                return redirect(url_for("login"))

        # Load comments
        cursor.execute("""
            SELECT c.comment, c.timestamp, u.username
            FROM comments c
            JOIN users u ON c.user_id = u.id
            WHERE c.upload_id=?
            ORDER BY c.timestamp DESC
        """, (tip_id,))
        comments = cursor.fetchall()

        # Favorite info
        favorited = False
        fav_count = 0
        cursor.execute("SELECT COUNT(*) as cnt FROM favorites WHERE tip_id=?", (tip_id,))
        fav_count = cursor.fetchone()["cnt"]
        if user:
            cursor.execute("SELECT * FROM favorites WHERE user_id=? AND tip_id=?", (user["id"], tip_id))
            favorited = cursor.fetchone() is not None

    finally:
        db.close()

    return render_template("tip_view.html", tip=tip, comments=comments, favorited=favorited, fav_count=fav_count)


@app.route("/favorite/<int:tip_id>", methods=["POST"])
@login_required
def favorite_toggle(tip_id):
    db = get_db()
    try:
        cursor = db.cursor()
        cursor.execute("SELECT id FROM users WHERE username=?", (session["user"],))
        user = cursor.fetchone()
        cursor.execute("SELECT id FROM favorites WHERE user_id=? AND tip_id=?", (user["id"], tip_id))
        existing = cursor.fetchone()
        if existing:
            cursor.execute("DELETE FROM favorites WHERE id=?", (existing["id"],))
        else:
            cursor.execute("INSERT INTO favorites (user_id, tip_id) VALUES (?, ?)", (user["id"], tip_id))
        db.commit()
    finally:
        db.close()
    return redirect(url_for("tip_details", tip_id=tip_id))


# --------------- Uploads (user progress photos) ---------------
@app.route("/upload", methods=["GET", "POST"])
@login_required
def upload_progress():
    if request.method == "POST":
        imgfile = request.files.get("image")
        description = request.form.get("description", "").strip()

        if not imgfile or imgfile.filename == "":
            flash("No file selected.", "error")
            return redirect(url_for("upload_progress"))

        if not allowed_file(imgfile.filename):
            flash("File type not allowed.", "error")
            return redirect(url_for("upload_progress"))

        ext = imgfile.filename.rsplit(".", 1)[1].lower()
        filename = f"{uuid.uuid4().hex}.{ext}"
        save_path = os.path.join(app.config["UPLOAD_FOLDER"], filename)
        imgfile.save(save_path)

        db = get_db()
        try:
            cursor = db.cursor()
            cursor.execute("SELECT id FROM users WHERE username=?", (session["user"],))
            user = cursor.fetchone()

            if user is None:
                # Session username no longer exists in freshly created DB
                session.clear()
                flash("Your account no longer exists. Please log in again.", "error")
                return redirect(url_for("login"))

            cursor.execute("INSERT INTO uploads (user_id, image, description) VALUES (?, ?, ?)",
                           (user["id"], filename, description))
            db.commit()
        finally:
            db.close()

        flash("Upload successful!", "info")
        return redirect(url_for("view_uploads"))

    return render_template("upload.html")


@app.route("/uploads")
@login_required
def view_uploads():
    db = get_db()
    cursor = db.cursor()
    cursor.execute("""
        SELECT u.id, u.image, u.description, u.timestamp, usr.username
        FROM uploads u
        JOIN users usr ON u.user_id = usr.id
        ORDER BY u.timestamp DESC
    """)
    uploads_raw = cursor.fetchall()

    # Convert each upload to a dict so we can add comments
    uploads = []
    for u in uploads_raw:
        u_dict = dict(u)  # <-- convert sqlite3.Row to dictionary
        cursor.execute("""
            SELECT c.comment, c.timestamp, usr.username
            FROM comments c
            JOIN users usr ON c.user_id = usr.id
            WHERE c.upload_id=?
            ORDER BY c.timestamp ASC
        """, (u["id"],))
        u_dict["comments"] = cursor.fetchall()
        uploads.append(u_dict)

    db.close()
    return render_template("uploads.html", uploads=uploads)


# --------------- Auth ---------------
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password'].strip()

        db = get_db()
        try:
            cursor = db.cursor()
            cursor.execute("SELECT * FROM users WHERE username = ?", (username,))
            existing = cursor.fetchone()
            if existing:
                flash("Username already exists!", "error")
                return redirect(url_for('register'))

            hashed_password = generate_password_hash(password)
            cursor.execute("INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
                           (username, hashed_password, "Gardener"))
            db.commit()
        finally:
            db.close()

        flash("Registration successful! Please log in.", "info")
        return redirect(url_for('login'))

    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"].strip()

        db = get_db()
        try:
            cursor = db.cursor()
            cursor.execute("SELECT * FROM users WHERE username = ?", (username,))
            user = cursor.fetchone()
        finally:
            db.close()

        if user and check_password_hash(user["password"], password):
            session.permanent = True
            session["user"] = user["username"]
            session["role"] = user["role"]
            flash(f"Login successful! Welcome {user['username']}.", "info")
            return redirect(url_for("home"))
        else:
            flash("Invalid username or password!", "error")
            return redirect(url_for("login"))

    return render_template("login.html")


@app.route('/logout')
def logout():
    session.pop("user", None)
    session.pop("role", None)
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))

@app.route("/uploads/<int:upload_id>/delete", methods=["POST"])
@login_required
def delete_upload(upload_id):
    db = get_db()
    cursor = db.cursor()

    # Get the upload info
    cursor.execute("SELECT * FROM uploads WHERE id=?", (upload_id,))
    upload = cursor.fetchone()
    if not upload:
        db.close()
        flash("Upload not found.", "error")
        return redirect(url_for("home"))

    # Only Admin or the user who uploaded it can delete
    cursor.execute("SELECT username FROM users WHERE id=?", (upload["user_id"],))
    uploader = cursor.fetchone()["username"]
    if session.get("role") != "Admin" and session.get("user") != uploader:
        db.close()
        flash("You are not authorized to delete this upload.", "error")
        return redirect(url_for("home"))

    # Delete image file from server
    if upload["image"]:
        imgpath = os.path.join(app.config["UPLOAD_FOLDER"], upload["image"])
        if os.path.exists(imgpath):
            try:
                os.remove(imgpath)
            except Exception as e:
                print("Error deleting file:", e)

    # Delete from database (also remove favorites/comments linked to this upload)
    cursor.execute("DELETE FROM uploads WHERE id=?", (upload_id,))
    cursor.execute("DELETE FROM favorites WHERE id=?", (upload_id,))
    cursor.execute("DELETE FROM comments WHERE id=?", (upload_id,))
    db.commit()
    db.close()

    flash("Upload deleted successfully.", "info")
    return redirect(url_for("home"))



# --------------- Static route for uploads ---------------
@app.route('/uploads/<path:filename>')
def uploaded_file(filename):
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename)

@app.route("/uploads/<int:upload_id>/comment", methods=["POST"])
@login_required
def add_upload_comment(upload_id):
    comment_text = request.form.get("comment", "").strip()
    if not comment_text:
        flash("Comment cannot be empty.", "error")
        return redirect(url_for("home"))

    db = get_db()
    cursor = db.cursor()
    cursor.execute("SELECT id FROM users WHERE username=?", (session["user"],))
    user = cursor.fetchone()

    cursor.execute(
        "INSERT INTO comments (user_id, upload_id, comment) VALUES (?, ?, ?)",
        (user["id"], upload_id, comment_text)
    )
    db.commit()
    db.close()
    flash("Comment added!", "info")
    return redirect(url_for("home"))


# --------------- Misc pages ---------------
@app.route('/about')
def about():
    return render_template('about.html')


@app.route('/contact')
def contact():
    return render_template('contact.html')


# --------------- Run App ---------------
if __name__ == '__main__':
    print("Using DB:", DB_PATH)
    app.run(debug=True)
