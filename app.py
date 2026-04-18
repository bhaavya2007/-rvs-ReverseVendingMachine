from flask import Flask, render_template, request, redirect, session
import sqlite3
import random
import string

app = Flask(__name__)
app.secret_key = "secret123"

DB = "reward.db"


# ---------------- DATABASE ----------------

def get_conn():
    return sqlite3.connect(DB)


def init_db():
    conn = get_conn()
    c = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE,
            password TEXT,
            points INTEGER DEFAULT 0
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS codes (
            code TEXT PRIMARY KEY,
            points INTEGER,
            used INTEGER DEFAULT 0
        )
    """)

    conn.commit()
    conn.close()


init_db()

latest_code = "NO CODE"


# ---------------- AUTH ----------------

@app.route('/')
def home():
    return redirect('/login')


@app.route('/register', methods=['GET','POST'])
def register():
    if request.method == 'POST':
        u = request.form['username']
        p = request.form['password']

        conn = get_conn()
        c = conn.cursor()

        try:
            c.execute("INSERT INTO users (username,password) VALUES (?,?)", (u,p))
            conn.commit()
        except:
            return "User already exists"

        conn.close()
        return redirect('/login')

    return render_template('register.html')


@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        u = request.form['username']
        p = request.form['password']

        conn = get_conn()
        c = conn.cursor()

        c.execute("SELECT * FROM users WHERE username=? AND password=?", (u,p))
        user = c.fetchone()
        conn.close()

        if user:
            session['user'] = u
            return redirect('/dashboard')

        return "Invalid login"

    return render_template('login.html')


# ---------------- DASHBOARD ----------------

@app.route('/dashboard', methods=['GET','POST'])
def dashboard():
    if 'user' not in session:
        return redirect('/login')

    conn = get_conn()
    c = conn.cursor()

    message = ""

    if request.method == 'POST':
        code = request.form['code']

        c.execute("SELECT * FROM codes WHERE code=? AND used=0", (code,))
        result = c.fetchone()

        if result:
            points = result[1]

            c.execute("UPDATE users SET points = points + ? WHERE username=?",
                      (points, session['user']))

            c.execute("UPDATE codes SET used=1 WHERE code=?", (code,))
            conn.commit()

            message = f"+{points} points added!"
        else:
            message = "Invalid or used code"

    c.execute("SELECT points FROM users WHERE username=?", (session['user'],))
    points = c.fetchone()[0]

    conn.close()

    return render_template('dashboard.html', points=points, message=message)


# ---------------- DUSTBIN SYSTEM ----------------

@app.route('/dustbin')
def dustbin():
    return render_template('dustbin.html')


@app.route('/trigger_code')
def trigger_code():
    global latest_code

    code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
    points = random.randint(5, 20)

    conn = get_conn()
    c = conn.cursor()
    c.execute("INSERT INTO codes VALUES (?, ?, 0)", (code, points))
    conn.commit()
    conn.close()

    latest_code = code

    return f"{code} ({points} pts)"


@app.route('/get_code')
def get_code():
    return latest_code


# ---------------- LOGOUT ----------------

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login')


# ---------------- RUN ----------------

if __name__ == '__main__':
    app.run(debug=True)
