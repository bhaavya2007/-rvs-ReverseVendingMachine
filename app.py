from flask import Flask, render_template
import random
import string

app = Flask(__name__)

latest_code = "NO CODE"


@app.route('/')
def home():
    return render_template('dustbin.html')


@app.route('/trigger_code')
def trigger_code():
    global latest_code

    code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
    points = random.randint(5, 20)

    latest_code = f"{code} ({points} pts)"
    return latest_code


@app.route('/get_code')
def get_code():
    return latest_code


if __name__ == '__main__':
    app.run(debug=True)
