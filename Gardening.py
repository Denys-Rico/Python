from flask import Flask, render_template, url_for, request, redirect, session, flash
from datetime import timedelta

app = Flask(__name__)
app.secret_key = "fruit"
app.permanent_session_lifetime = timedelta(minutes=10)


@app.route('/')
def home():

    if "user" in session:
        gardening_items = [
            {"name": "Rose", "type": "Flower", "images": url_for('static', filename='images/Rose.png')},
            {"name": "Tomato", "type": "Vegetable", "images": url_for('static', filename='images/Tomato-Bunch-Holland.jpg')},
            {"name": "Mango", "type": "Fruit", "images": url_for('static', filename='images/mango.png')},
            {"name": "Carrot", "type": "Vegetable", "images": url_for('static', filename='images/carrot.jpg')},

        ]
        return render_template('index.html', items=gardening_items, user=session["user"])
    else:
        flash("Please log in first.")
        return redirect(url_for('login'))


@app.route('/login', methods=["POST", "GET"])
def login():
    if request.method == "POST":
        user = request.form["username"]
        password = request.form["password"]


        if user == "test" and password == "1234":
            session.permanent = True
            session["user"] = user
            flash("Login successful!", "info")
            return redirect(url_for("home"))
        else:
            flash("Invalid credentials. Try again.", "error")
            return redirect(url_for("login"))

    return render_template("login.html")


@app.route('/logout')
def logout():
    session.pop("user", None)
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))


@app.route('/about')
def about():
    return render_template('about.html')


@app.route('/tips')
def tips():
    return render_template('tips.html')


@app.route('/contact')
def contact():
    return render_template('contact.html')


if __name__ == '__main__':
    app.run(debug=True)
