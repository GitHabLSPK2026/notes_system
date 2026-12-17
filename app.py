import os
from flask import Flask
from database import init_db
from routes.auth import auth_bp
from routes.notes import notes_bp

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "notes_system_secret_2026")

app.register_blueprint(auth_bp)
app.register_blueprint(notes_bp)

init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))