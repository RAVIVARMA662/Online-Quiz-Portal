import os, sqlite3, json
from datetime import datetime
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, g
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "change-this-secret-key")
DB_PATH = os.path.join(os.path.dirname(__file__), "quiz_portal.db")

def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db

@app.teardown_appcontext
def close_db(error=None):
    conn = g.pop("db", None)
    if conn:
        conn.close()

@app.template_filter("fromjson")
def fromjson(value):
    return json.loads(value)

def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS users(
      id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL,
      password_hash TEXT NOT NULL, role TEXT NOT NULL,
      failed_attempts INTEGER DEFAULT 0, locked INTEGER DEFAULT 0);
    CREATE TABLE IF NOT EXISTS quizzes(
      id INTEGER PRIMARY KEY, title TEXT NOT NULL, description TEXT);
    CREATE TABLE IF NOT EXISTS questions(
      id INTEGER PRIMARY KEY, quiz_id INTEGER NOT NULL REFERENCES quizzes(id),
      question_text TEXT NOT NULL, options_json TEXT NOT NULL, correct_option INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS attempts(
      id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
      quiz_id INTEGER NOT NULL REFERENCES quizzes(id), score INTEGER NOT NULL,
      total_marks INTEGER NOT NULL, percentage REAL NOT NULL, grade TEXT NOT NULL,
      attempted_at TEXT NOT NULL, UNIQUE(user_id, quiz_id));
    """)
    if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        conn.executemany("INSERT INTO users(username,password_hash,role) VALUES(?,?,?)", [
            ("student", generate_password_hash("student123"), "student"),
            ("teacher", generate_password_hash("teacher123"), "teacher")])
    if conn.execute("SELECT COUNT(*) FROM quizzes").fetchone()[0] == 0:
        quizzes = [
          ("Python Basics", "Test your knowledge of Python fundamentals.", [
            ("Which keyword defines a function in Python?", ["func","def","function","define"], 1),
            ("Which type stores True or False?", ["str","int","bool","list"], 2),
            ("Which symbol starts a Python comment?", ["//","#","/*","--"], 1),
            ("What does len([1, 2, 3]) return?", ["2","3","4","Error"], 1),
            ("Which collection is ordered and changeable?", ["tuple","set","list","frozenset"], 2)]),
          ("Web Technology", "Test your knowledge of HTML and CSS.", [
            ("What does HTML stand for?", ["Hyper Text Markup Language","High Text Machine Language","Hyper Tool Multi Language","Home Tool Markup Language"], 0),
            ("Which tag creates a hyperlink?", ["<link>","<a>","<href>","<url>"], 1),
            ("Which language styles a web page?", ["Python","SQL","CSS","C"], 2),
            ("Which attribute provides alternate image text?", ["src","title","alt","href"], 2),
            ("Which protocol securely loads websites?", ["FTP","HTTPS","SMTP","SSH"], 1)])]
        for title, desc, qs in quizzes:
            cur = conn.execute("INSERT INTO quizzes(title,description) VALUES(?,?)", (title,desc))
            conn.executemany("INSERT INTO questions(quiz_id,question_text,options_json,correct_option) VALUES(?,?,?,?)",
              [(cur.lastrowid,q,json.dumps(opts),ans) for q,opts,ans in qs])
    conn.commit()
    conn.close()

def login_required(role=None):
    def decorator(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            if "user_id" not in session:
                flash("Please sign in first.", "warning")
                return redirect(url_for("login"))
            if role and session.get("role") != role:
                flash("You do not have permission to access that page.", "danger")
                return redirect(url_for("home"))
            return fn(*args, **kwargs)
        return wrapped
    return decorator

@app.route("/")
def home():
    if not session.get("user_id"):
        return redirect(url_for("login"))
    return redirect(url_for("teacher_dashboard" if session["role"] == "teacher" else "student_dashboard"))

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username","").strip()
        password = request.form.get("password","")
        user = db().execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
        if not user:
            flash("Incorrect username or password.", "danger")
        elif user["locked"]:
            flash("This account is locked after 3 failed attempts. Contact your teacher.", "danger")
        elif check_password_hash(user["password_hash"], password):
            db().execute("UPDATE users SET failed_attempts=0 WHERE id=?", (user["id"],))
            db().commit()
            session.clear()
            session.update(user_id=user["id"], username=user["username"], role=user["role"])
            return redirect(url_for("home"))
        else:
            tries = user["failed_attempts"] + 1
            locked = int(tries >= 3)
            db().execute("UPDATE users SET failed_attempts=?, locked=? WHERE id=?", (tries,locked,user["id"]))
            db().commit()
            flash("Account locked after 3 incorrect attempts." if locked else f"Wrong details. {3-tries} attempt(s) left.", "danger")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("login"))

@app.route("/student")
@login_required("student")
def student_dashboard():
    quizzes = db().execute("""
      SELECT q.id,q.title,q.description,COUNT(que.id) question_count,
      COUNT(que.id)*4 total_marks,a.id attempt_id,a.score,a.grade
      FROM quizzes q LEFT JOIN questions que ON que.quiz_id=q.id
      LEFT JOIN attempts a ON a.quiz_id=q.id AND a.user_id=?
      GROUP BY q.id ORDER BY q.id
    """, (session["user_id"],)).fetchall()
    attempts = db().execute("""
      SELECT q.title,a.score,a.total_marks,a.percentage,a.grade,a.attempted_at
      FROM attempts a JOIN quizzes q ON q.id=a.quiz_id
      WHERE a.user_id=? ORDER BY a.id DESC
    """, (session["user_id"],)).fetchall()
    return render_template("student_dashboard.html", quizzes=quizzes, attempts=attempts)

@app.route("/quiz/<int:quiz_id>", methods=["GET","POST"])
@login_required("student")
def take_quiz(quiz_id):
    conn = db()
    quiz = conn.execute("SELECT * FROM quizzes WHERE id=?", (quiz_id,)).fetchone()
    if not quiz:
        flash("Quiz not found.", "danger")
        return redirect(url_for("student_dashboard"))
    if conn.execute("SELECT id FROM attempts WHERE user_id=? AND quiz_id=?", (session["user_id"],quiz_id)).fetchone():
        flash("You have already attempted this quiz.", "warning")
        return redirect(url_for("student_dashboard"))
    questions = conn.execute("SELECT * FROM questions WHERE quiz_id=?", (quiz_id,)).fetchall()
    if request.method == "POST":
        if any(not request.form.get(f"question_{q['id']}") for q in questions):
            flash("Please answer every question before submitting.", "danger")
            return render_template("quiz.html", quiz=quiz, questions=questions)
        score = 0
        for q in questions:
            selected = int(request.form[f"question_{q['id']}"])
            score += 4 if selected == q["correct_option"] else -1
        score = max(0, score)
        total = len(questions) * 4
        percentage = score / total * 100 if total else 0
        grade = "A" if percentage >= 80 else "B" if percentage >= 60 else "C" if percentage >= 40 else "Fail"
        try:
            conn.execute("""INSERT INTO attempts(user_id,quiz_id,score,total_marks,percentage,grade,attempted_at)
              VALUES(?,?,?,?,?,?,?)""", (session["user_id"],quiz_id,score,total,percentage,grade,datetime.now().strftime("%d-%m-%Y %I:%M %p")))
            conn.commit()
        except sqlite3.IntegrityError:
            flash("This quiz has already been submitted.", "warning")
            return redirect(url_for("student_dashboard"))
        attempt = conn.execute("SELECT * FROM attempts WHERE user_id=? AND quiz_id=?", (session["user_id"],quiz_id)).fetchone()
        return render_template("result.html", attempt=attempt, quiz=quiz)
    return render_template("quiz.html", quiz=quiz, questions=questions)

@app.route("/teacher")
@login_required("teacher")
def teacher_dashboard():
    conn = db()
    rows = conn.execute("""SELECT u.username,q.title,a.score,a.total_marks,a.percentage,a.grade,a.attempted_at
      FROM attempts a JOIN users u ON u.id=a.user_id JOIN quizzes q ON q.id=a.quiz_id ORDER BY a.id DESC""").fetchall()
    stats = {
      "students": conn.execute("SELECT COUNT(*) FROM users WHERE role='student'").fetchone()[0],
      "quizzes": conn.execute("SELECT COUNT(*) FROM quizzes").fetchone()[0],
      "attempts": conn.execute("SELECT COUNT(*) FROM attempts").fetchone()[0]}
    return render_template("teacher_dashboard.html", rows=rows, stats=stats)

@app.errorhandler(404)
def page_not_found(error):
    return render_template("error.html"), 404

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
