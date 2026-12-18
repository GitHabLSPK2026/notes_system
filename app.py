import os
from flask import Flask, redirect, url_for, flash, render_template
from markupsafe import Markup
from database import init_db
from routes.auth import auth_bp
from routes.notes import notes_bp

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "notes_system_secret_2026")

app.register_blueprint(auth_bp)
app.register_blueprint(notes_bp)


@app.template_filter("stickers")
def stickers_filter(text):
    if not text:
        return ""
    html = str(text)
    html = html.replace("[cat]", '<img src="/static/cat-sticker.png" alt="котик" class="inline-sticker">')
    return Markup(html)


@app.errorhandler(404)
def not_found(error):
    flash("Страница не найдена. Возвращаю к заметкам.")
    return redirect(url_for("notes.index"))


@app.errorhandler(500)
def server_error(error):
    return render_template("error.html", message="Ошибка сервера. Попробуйте позже."), 500


init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))