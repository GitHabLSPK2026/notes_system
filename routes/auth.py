import sqlite3
from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from database import get_db

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        login = request.form.get("login", "").strip()
        password = request.form.get("password", "")
        if len(login) < 3 or len(password) < 6:
            flash("Логин должен быть от 3 символов, пароль — от 6.")
            return redirect(url_for("auth.register"))
        try:
            with get_db() as conn:
                conn.execute(
                    "INSERT INTO USER(login, password_hash) VALUES (?, ?)",
                    (login, generate_password_hash(password))
                )
                conn.commit()
            flash("Регистрация успешна. Войдите в систему.")
            return redirect(url_for("auth.login"))
        except sqlite3.IntegrityError:
            flash("Такой логин уже существует.")
            return redirect(url_for("auth.register"))
    return render_template("register.html")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        login = request.form.get("login", "").strip()
        password = request.form.get("password", "")
        with get_db() as conn:
            user = conn.execute("SELECT * FROM USER WHERE login=?", (login,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            session["login"] = user["login"]
            return redirect(url_for("notes.index"))
        flash("Неверный логин или пароль.")
        return redirect(url_for("auth.login"))
    return render_template("login.html")


@auth_bp.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("auth.login"))