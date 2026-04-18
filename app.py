from flask import Flask, render_template, request, redirect, session
import sqlite3
import random
import string

app = Flask(__name__)
app.secret_key = "secret123"

DB = "reward.db"

ADMIN_USER = "admin"
ADMIN_PASS = "admin123"


# ---------------- DATABASE ----------------

def get_conn():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn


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

    c.execute("""
        CREATE TABLE IF NOT EXISTS rewards (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            cost INTEGER
        )
    """)

    conn.commit()
    conn.close()


init_db()


# ---------------- HOME ----------------

@app.route('/')
def home():
    return redirect('/login')


# ---------------- REGISTER ----------------

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        u = request.form['username']
        p = request.form['password']

        conn = get_conn()
        c = conn.cursor()

        try:
            c.execute("INSERT INTO users (username, password) VALUES (?, ?)", (u, p))
            conn.commit()
        except:
            return "User already exists"

        conn.close()
        return redirect('/login')

    return render_template('register.html')


# ---------------- LOGIN ----------------

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        u = request.form['username']
        p = request.form['password']

        conn = get_conn()
        c = conn.cursor()

        c.execute("SELECT * FROM users WHERE username=? AND password=?", (u, p))
        user = c.fetchone()
        conn.close()

        if user:
            session['user'] = u
            return redirect('/dashboard')

        return "Invalid login"

    return render_template('login.html')


# ---------------- DASHBOARD ----------------

@app.route('/dashboard', methods=['GET', 'POST'])
def dashboard():
    if 'user' not in session:
        return redirect('/login')

    conn = get_conn()
    c = conn.cursor()

    c.execute("SELECT points FROM users WHERE username=?", (session['user'],))
    points = c.fetchone()[0]

    message = ""

    if request.method == 'POST':
        code = request.form['code']

        c.execute("SELECT * FROM codes WHERE code=? AND used=0", (code,))
        result = c.fetchone()

        if result:
            pts = result[1]

            c.execute("UPDATE users SET points = points + ? WHERE username=?", (pts, session['user']))
            c.execute("UPDATE codes SET used=1 WHERE code=?", (code,))
            conn.commit()

            message = f"+{pts} points added"
        else:
            message = "Invalid or used code"

    conn.close()

    return render_template("dashboard.html", points=points, message=message)


# ---------------- REWARDS ----------------

@app.route('/rewards', methods=['GET', 'POST'])
def rewards():
    if 'user' not in session:
        return redirect('/login')

    conn = get_conn()
    c = conn.cursor()

    c.execute("SELECT points FROM users WHERE username=?", (session['user'],))
    points = c.fetchone()[0]

    # default rewards
    default_rewards = [
        ("Free Coffee", 50),
        ("₹10 Coupon", 100),
        ("₹100 Voucher", 300)
    ]

    c.execute("SELECT name, cost FROM rewards")
    db_rewards = c.fetchall()

    all_rewards = default_rewards + [(r["name"], r["cost"]) for r in db_rewards]

    message = ""

    if request.method == 'POST':
        reward = request.form['reward']
        cost = int(request.form['cost'])

        if points >= cost:
            c.execute("UPDATE users SET points = points - ? WHERE username=?", (cost, session['user']))
            conn.commit()
            message = f"Claimed {reward}"
        else:
            message = "Not enough points"

        c.execute("SELECT points FROM users WHERE username=?", (session['user'],))
        points = c.fetchone()[0]

    conn.close()

    return render_template("rewards.html", rewards=all_rewards, points=points, message=message)


# ---------------- ESP32 ENDPOINT (IMPORTANT FIX) ----------------

@app.route('/trigger_code')
def trigger_code():
    code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
    points = random.randint(5, 20)

    conn = get_conn()
    c = conn.cursor()

    c.execute("INSERT OR IGNORE INTO codes VALUES (?, ?, 0)", (code, points))
    conn.commit()
    conn.close()

    # IMPORTANT: MUST BE PLAIN TEXT FOR ESP32
    return f"{code} ({points})"


# ---------------- ADMIN ----------------

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        if request.form['username'] == ADMIN_USER and request.form['password'] == ADMIN_PASS:
            session['admin'] = True
            return redirect('/admin')
        return "Wrong credentials"

    return render_template('admin_login.html')


@app.route('/admin')
def admin():
    if not session.get('admin'):
        return redirect('/admin/login')

    conn = get_conn()
    c = conn.cursor()

    c.execute("SELECT * FROM users ORDER BY points DESC")
    users = c.fetchall()

    c.execute("SELECT * FROM codes ORDER BY rowid DESC")
    codes = c.fetchall()

    c.execute("SELECT * FROM rewards")
    rewards = c.fetchall()

    conn.close()

    return render_template("admin.html", users=users, codes=codes, rewards=rewards)


# ---------------- ADD CODE ----------------

@app.route('/admin/add_code', methods=['POST'])
def add_code():
    if not session.get('admin'):
        return redirect('/admin/login')

    conn = get_conn()
    c = conn.cursor()

    c.execute("INSERT OR IGNORE INTO codes VALUES (?, ?, 0)",
              (request.form['code'], int(request.form['points'])))

    conn.commit()
    conn.close()

    return redirect('/admin')


# ---------------- ADD REWARD ----------------

@app.route('/admin/add_reward', methods=['POST'])
def add_reward():
    if not session.get('admin'):
        return redirect('/admin/login')

    conn = get_conn()
    c = conn.cursor()

    c.execute("INSERT INTO rewards (name, cost) VALUES (?, ?)",
              (request.form['name'], int(request.form['cost'])))

    conn.commit()
    conn.close()

    return redirect('/admin')


@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login')


if __name__ == '__main__':
    app.run(debug=True)
