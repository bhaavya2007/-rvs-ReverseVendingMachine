from flask import Flask, render_template, request, redirect, session
import sqlite3
import random
import string

app = Flask(__name__)
app.secret_key = "secret123"

DB = "reward.db"

latest_code = "NO CODE"

ADMIN_USER = "admin"
ADMIN_PASS = "admin123"


# ---------------- DB ----------------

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

            message = f"+{points} points added"
        else:
            message = "Invalid or used code"

    c.execute("SELECT points FROM users WHERE username=?", (session['user'],))
    points = c.fetchone()[0]

    conn.close()

    return render_template('dashboard.html', points=points, message=message)


# ---------------- REWARDS (FIXED HYBRID SYSTEM) ----------------

@app.route('/rewards', methods=['GET','POST'])
def rewards():
    if 'user' not in session:
        return redirect('/login')

    conn = get_conn()
    c = conn.cursor()

    c.execute("SELECT points FROM users WHERE username=?", (session['user'],))
    points = c.fetchone()[0]

    message = ""

    # ✅ DEFAULT REWARDS (ALWAYS AVAILABLE)
    default_rewards = [
        ("₹10 Canteen Coupon", 50),
        ("Free Coffee", 100),
        ("Eco Badge Certificate", 150),
        ("₹100 Voucher", 300)
    ]

    # + ADMIN ADDED REWARDS
    c.execute("SELECT name, cost FROM rewards")
    db_rewards = c.fetchall()

    all_rewards = default_rewards + db_rewards

    if request.method == 'POST':
        reward = request.form['reward']
        cost = int(request.form['cost'])

        if points >= cost:
            c.execute("UPDATE users SET points = points - ? WHERE username=?",
                      (cost, session['user']))
            conn.commit()
            message = f"Claimed {reward}"
        else:
            message = "Not enough points"

        c.execute("SELECT points FROM users WHERE username=?", (session['user'],))
        points = c.fetchone()[0]

    conn.close()

    return render_template("rewards.html", points=points, rewards=all_rewards, message=message)


# ---------------- DUSTBIN ----------------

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
    c.execute("INSERT OR IGNORE INTO codes VALUES (?, ?, 0)", (code, points))
    conn.commit()
    conn.close()

    latest_code = f"{code} ({points} pts)"
    return latest_code


@app.route('/get_code')
def get_code():
    return latest_code


# ---------------- ADMIN ----------------

@app.route('/admin/login', methods=['GET','POST'])
def admin_login():
    if request.method == 'POST':
        if request.form['username'] == ADMIN_USER and request.form['password'] == ADMIN_PASS:
            session['admin'] = True
            return redirect('/admin')
        return "Wrong admin credentials"

    return render_template('admin_login.html')


@app.route('/admin')
def admin():
    if not session.get('admin'):
        return redirect('/admin/login')

    conn = get_conn()
    c = conn.cursor()

    c.execute("SELECT * FROM codes ORDER BY rowid DESC")
    codes = c.fetchall()

    c.execute("SELECT * FROM users ORDER BY points DESC")
    users = c.fetchall()

    c.execute("SELECT * FROM rewards")
    rewards = c.fetchall()

    conn.close()

    return render_template("admin.html", codes=codes, users=users, rewards=rewards)


# ---------------- ADD CUSTOM CODE ----------------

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


# ---------------- ADD EXTRA REWARDS ----------------

@app.route('/admin/add_reward', methods=['POST'])
def add_reward():
    if not session.get('admin'):
        return redirect('/admin/login')

    conn = get_conn()
    c = conn.cursor()

    c.execute("INSERT INTO rewards (name, cost) VALUES (?,?)",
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
