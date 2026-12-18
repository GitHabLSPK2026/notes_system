import os
import csv
import io
from datetime import datetime
from flask import (
    Blueprint, render_template, request, redirect, url_for,
    session, flash, send_file, send_from_directory
)
from werkzeug.utils import secure_filename
from database import get_db, UPLOAD_DIR

notes_bp = Blueprint("notes", __name__)

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"}


def normalize_dt(value):
    value = (value or "").strip()
    if not value:
        return None
    value = value.replace("T", " ")
    if len(value) == 16:
        value += ":00"
    return value


def _valid_date(value):
    if not value:
        return ""
    try:
        datetime.strptime(value, "%Y-%m-%d")
        return value
    except ValueError:
        return ""


def _save_files(files, note_id, cur):
    saved = 0
    for file in files:
        if not file or not file.filename:
            continue
        safe_name = secure_filename(file.filename)
        if not safe_name:
            safe_name = f"file_{int(datetime.now().timestamp())}"
        unique_name = safe_name
        counter = 1
        while os.path.exists(os.path.join(UPLOAD_DIR, unique_name)):
            name, ext = os.path.splitext(safe_name)
            unique_name = f"{name}_{counter}{ext}"
            counter += 1
        path = os.path.join(UPLOAD_DIR, unique_name)
        try:
            file.save(path)
        except OSError:
            flash(f"Не удалось сохранить файл {unique_name}.")
            continue
        cur.execute(
            "INSERT INTO ATTACHMENT(file_name, file_path, note_id) VALUES (?, ?, ?)",
            (unique_name, path, note_id)
        )
        saved += 1
    return saved


def _note_attachments(conn, note_id):
    rows = conn.execute(
        "SELECT id, file_name, file_path FROM ATTACHMENT WHERE note_id=?",
        (note_id,)
    ).fetchall()
    result = []
    for r in rows:
        ext = os.path.splitext(r["file_name"])[1].lower()
        result.append({
            "id": r["id"],
            "file_name": r["file_name"],
            "is_image": ext in IMAGE_EXTENSIONS
        })
    return result


@notes_bp.route("/")
def index():
    if not session.get("user_id"):
        return redirect(url_for("auth.login"))
    uid = session["user_id"]
    q = request.args.get("q", "").strip()
    tag_filter = request.args.get("tag", "").strip()
    sort = request.args.get("sort", "updated_desc")
    date_from = _valid_date(request.args.get("date_from", "").strip())
    date_to = _valid_date(request.args.get("date_to", "").strip())
    show_hidden = request.args.get("hidden", "0") == "1"

    with get_db() as conn:
        sql = """
        SELECT n.id, n.title, n.body, n.created_at, n.updated_at, n.is_hidden,
               GROUP_CONCAT(DISTINCT t.name) AS tags
        FROM NOTE n
        LEFT JOIN NOTE_TAG nt ON nt.note_id = n.id
        LEFT JOIN TAG t ON t.id = nt.tag_id
        WHERE n.user_id = ? AND n.status = 'active'
        """
        params = [uid]
        if show_hidden:
            sql += " AND n.is_hidden = 1"
        else:
            sql += " AND n.is_hidden = 0"

        if q:
            sql += " AND (n.title LIKE ? OR n.body LIKE ?)"
            params += [f"%{q}%", f"%{q}%"]
        if tag_filter:
            sql += " AND EXISTS (SELECT 1 FROM NOTE_TAG nt2 JOIN TAG t2 ON t2.id=nt2.tag_id WHERE nt2.note_id=n.id AND t2.name=?)"
            params.append(tag_filter)
        if date_from:
            sql += " AND date(n.created_at) >= date(?)"
            params.append(date_from)
        if date_to:
            sql += " AND date(n.created_at) <= date(?)"
            params.append(date_to)

        sql += " GROUP BY n.id "
        sql += " ORDER BY n.title ASC" if sort == "title" else " ORDER BY n.created_at DESC"

        notes_raw = conn.execute(sql, params).fetchall()
        tags = conn.execute("SELECT name FROM TAG WHERE user_id=? ORDER BY name", (uid,)).fetchall()

        notes = []
        for n in notes_raw:
            item = dict(n)
            item["tag_list"] = [t.strip() for t in (n["tags"] or "").split(",") if t.strip()]
            item["attachments"] = _note_attachments(conn, n["id"])
            notes.append(item)

        trash_count = conn.execute(
            "SELECT COUNT(*) FROM NOTE WHERE user_id=? AND status='trash'", (uid,)
        ).fetchone()[0]
        hidden_count = conn.execute(
            "SELECT COUNT(*) FROM NOTE WHERE user_id=? AND status='active' AND is_hidden=1", (uid,)
        ).fetchone()[0]

    return render_template(
        "index.html", notes=notes, tags=tags, q=q,
        tag_filter=tag_filter, sort=sort,
        date_from=date_from, date_to=date_to,
        show_hidden=show_hidden, hidden_count=hidden_count,
        trash_count=trash_count
    )


@notes_bp.route("/add", methods=["POST"])
def add_note():
    if not session.get("user_id"):
        return redirect(url_for("auth.login"))
    title = request.form.get("title", "").strip()
    body = request.form.get("body", "").strip()
    tags_raw = request.form.get("tags", "")
    created_at = normalize_dt(request.form.get("created_at"))

    if not title or not body:
        flash("Заполните заголовок и текст заметки.")
        return redirect(url_for("notes.index"))

    try:
        with get_db() as conn:
            cur = conn.cursor()
            if created_at:
                cur.execute(
                    "INSERT INTO NOTE(title, body, user_id, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                    (title, body, session["user_id"], created_at, created_at)
                )
            else:
                cur.execute(
                    "INSERT INTO NOTE(title, body, user_id) VALUES (?, ?, ?)",
                    (title, body, session["user_id"])
                )
            note_id = cur.lastrowid

            for t in [x.strip() for x in tags_raw.split(",") if x.strip()]:
                row = cur.execute(
                    "SELECT id FROM TAG WHERE name=? AND user_id=?",
                    (t, session["user_id"])
                ).fetchone()
                if row:
                    tag_id = row["id"]
                else:
                    cur.execute("INSERT INTO TAG(name, user_id) VALUES (?, ?)", (t, session["user_id"]))
                    tag_id = cur.lastrowid
                cur.execute("INSERT OR IGNORE INTO NOTE_TAG(note_id, tag_id) VALUES (?, ?)", (note_id, tag_id))

            files = request.files.getlist("files")
            _save_files(files, note_id, cur)
            conn.commit()
    except Exception:
        flash("Ошибка сохранения заметки. Попробуйте ещё раз.")
        return redirect(url_for("notes.index"))

    flash("Заметка сохранена.")
    return redirect(url_for("notes.index"))


@notes_bp.route("/edit/<int:note_id>", methods=["GET", "POST"])
def edit_note(note_id):
    if not session.get("user_id"):
        return redirect(url_for("auth.login"))
    with get_db() as conn:
        note = conn.execute(
            "SELECT * FROM NOTE WHERE id=? AND user_id=?",
            (note_id, session["user_id"])
        ).fetchone()
        if not note or note["status"] == "trash":
            flash("Заметка не найдена или в корзине.")
            return redirect(url_for("notes.index"))

        if request.method == "POST":
            title = request.form.get("title", "").strip()
            body = request.form.get("body", "").strip()
            tags_raw = request.form.get("tags", "")
            created_at = normalize_dt(request.form.get("created_at")) or note["created_at"]
            updated_at = normalize_dt(request.form.get("updated_at")) or datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            if not title or not body:
                flash("Заголовок и текст обязательны.")
                return redirect(url_for("notes.edit_note", note_id=note_id))

            try:
                cur = conn.cursor()
                cur.execute(
                    "UPDATE NOTE SET title=?, body=?, created_at=?, updated_at=? WHERE id=? AND user_id=?",
                    (title, body, created_at, updated_at, note_id, session["user_id"])
                )
                cur.execute("DELETE FROM NOTE_TAG WHERE note_id=?", (note_id,))
                for t in [x.strip() for x in tags_raw.split(",") if x.strip()]:
                    row = cur.execute(
                        "SELECT id FROM TAG WHERE name=? AND user_id=?",
                        (t, session["user_id"])
                    ).fetchone()
                    if row:
                        tag_id = row["id"]
                    else:
                        cur.execute("INSERT INTO TAG(name, user_id) VALUES (?, ?)", (t, session["user_id"]))
                        tag_id = cur.lastrowid
                    cur.execute("INSERT OR IGNORE INTO NOTE_TAG(note_id, tag_id) VALUES (?, ?)", (note_id, tag_id))

                files = request.files.getlist("files")
                _save_files(files, note_id, cur)
                conn.commit()
            except Exception:
                flash("Ошибка обновления заметки.")
                return redirect(url_for("notes.edit_note", note_id=note_id))

            flash("Заметка обновлена.")
            return redirect(url_for("notes.index"))

        tags = conn.execute("""
            SELECT GROUP_CONCAT(t.name) AS names
            FROM NOTE_TAG nt JOIN TAG t ON t.id=nt.tag_id
            WHERE nt.note_id=?
        """, (note_id,)).fetchone()
        tags_str = tags["names"] if tags and tags["names"] else ""
        attachments = _note_attachments(conn, note_id)

    return render_template("edit.html", note=note, tags_str=tags_str, attachments=attachments)


@notes_bp.route("/set_date/<int:note_id>", methods=["POST"])
def set_date(note_id):
    if not session.get("user_id"):
        return redirect(url_for("auth.login"))
    dt = normalize_dt(request.form.get("created_at"))
    if not dt:
        flash("Укажите корректную дату и время.")
        return redirect(url_for("notes.index"))
    with get_db() as conn:
        conn.execute(
            "UPDATE NOTE SET created_at=?, updated_at=? WHERE id=? AND user_id=?",
            (dt, dt, note_id, session["user_id"])
        )
        conn.commit()
    flash("Дата и время заметки обновлены.")
    return redirect(url_for("notes.index"))


@notes_bp.route("/hide/<int:note_id>", methods=["POST"])
def hide_note(note_id):
    if not session.get("user_id"):
        return redirect(url_for("auth.login"))
    with get_db() as conn:
        conn.execute(
            "UPDATE NOTE SET is_hidden=1 WHERE id=? AND user_id=?",
            (note_id, session["user_id"])
        )
        conn.commit()
    flash("Заметка скрыта.")
    return redirect(url_for("notes.index"))


@notes_bp.route("/unhide/<int:note_id>", methods=["POST"])
def unhide_note(note_id):
    if not session.get("user_id"):
        return redirect(url_for("auth.login"))
    with get_db() as conn:
        conn.execute(
            "UPDATE NOTE SET is_hidden=0 WHERE id=? AND user_id=?",
            (note_id, session["user_id"])
        )
        conn.commit()
    flash("Заметка снова показана.")
    return redirect(request.referrer or url_for("notes.index"))


@notes_bp.route("/bulk", methods=["POST"])
def bulk_action():
    if not session.get("user_id"):
        return redirect(url_for("auth.login"))
    action = request.form.get("action", "")
    note_ids = request.form.getlist("note_ids")
    if not note_ids:
        flash("Выберите хотя бы одну заметку.")
        return redirect(request.referrer or url_for("notes.index"))

    uid = session["user_id"]
    placeholders = ",".join("?" for _ in note_ids)
    params = [uid] + note_ids

    with get_db() as conn:
        if action == "hide":
            conn.execute(f"UPDATE NOTE SET is_hidden=1 WHERE user_id=? AND id IN ({placeholders})", params)
            flash(f"Скрыто заметок: {len(note_ids)}.")
        elif action == "unhide":
            conn.execute(f"UPDATE NOTE SET is_hidden=0 WHERE user_id=? AND id IN ({placeholders})", params)
            flash(f"Показано заметок: {len(note_ids)}.")
        elif action == "trash":
            conn.execute(f"UPDATE NOTE SET status='trash', updated_at=CURRENT_TIMESTAMP WHERE user_id=? AND id IN ({placeholders})", params)
            flash(f"Перемещено в корзину: {len(note_ids)}.")
        else:
            flash("Неизвестное действие.")
        conn.commit()

    return redirect(request.referrer or url_for("notes.index"))


@notes_bp.route("/attachment/delete/<int:att_id>", methods=["POST"])
def delete_attachment(att_id):
    if not session.get("user_id"):
        return redirect(url_for("auth.login"))
    note_id = None
    with get_db() as conn:
        row = conn.execute("""
            SELECT a.id, a.file_name, a.file_path, a.note_id
            FROM ATTACHMENT a
            JOIN NOTE n ON n.id = a.note_id
            WHERE a.id = ? AND n.user_id = ?
        """, (att_id, session["user_id"])).fetchone()
        if row:
            note_id = row["note_id"]
            try:
                if os.path.exists(row["file_path"]):
                    os.remove(row["file_path"])
            except OSError:
                pass
            conn.execute("DELETE FROM ATTACHMENT WHERE id=?", (att_id,))
            conn.commit()
            flash("Вложение удалено.")
        else:
            flash("Вложение не найдено.")
    if note_id:
        return redirect(url_for("notes.edit_note", note_id=note_id))
    return redirect(url_for("notes.index"))


@notes_bp.route("/delete/<int:note_id>", methods=["POST"])
def delete_note(note_id):
    if not session.get("user_id"):
        return redirect(url_for("auth.login"))
    with get_db() as conn:
        conn.execute(
            "UPDATE NOTE SET status='trash', updated_at=CURRENT_TIMESTAMP WHERE id=? AND user_id=?",
            (note_id, session["user_id"])
        )
        conn.commit()
    flash("Заметка перемещена в корзину.")
    return redirect(url_for("notes.index"))


@notes_bp.route("/trash")
def trash():
    if not session.get("user_id"):
        return redirect(url_for("auth.login"))
    with get_db() as conn:
        notes_raw = conn.execute(
            "SELECT * FROM NOTE WHERE user_id=? AND status='trash' ORDER BY updated_at DESC",
            (session["user_id"],)
        ).fetchall()
        notes = []
        for n in notes_raw:
            item = dict(n)
            item["attachments"] = _note_attachments(conn, n["id"])
            notes.append(item)
    return render_template("trash.html", notes=notes)


@notes_bp.route("/restore/<int:note_id>", methods=["POST"])
def restore_note(note_id):
    if not session.get("user_id"):
        return redirect(url_for("auth.login"))
    with get_db() as conn:
        conn.execute(
            "UPDATE NOTE SET status='active', updated_at=CURRENT_TIMESTAMP WHERE id=? AND user_id=?",
            (note_id, session["user_id"])
        )
        conn.commit()
    flash("Заметка восстановлена.")
    return redirect(url_for("notes.trash"))


@notes_bp.route("/delete_forever/<int:note_id>", methods=["POST"])
def delete_forever(note_id):
    if not session.get("user_id"):
        return redirect(url_for("auth.login"))
    with get_db() as conn:
        note = conn.execute(
            "SELECT id FROM NOTE WHERE id=? AND user_id=? AND status='trash'",
            (note_id, session["user_id"])
        ).fetchone()
        if not note:
            flash("Заметка не найдена в корзине.")
            return redirect(url_for("notes.trash"))

        atts = conn.execute(
            "SELECT file_path FROM ATTACHMENT WHERE note_id=?",
            (note_id,)
        ).fetchall()
        for a in atts:
            try:
                if os.path.exists(a["file_path"]):
                    os.remove(a["file_path"])
            except OSError:
                pass

        conn.execute("DELETE FROM ATTACHMENT WHERE note_id=?", (note_id,))
        conn.execute("DELETE FROM NOTE_TAG WHERE note_id=?", (note_id,))
        conn.execute("DELETE FROM NOTE WHERE id=? AND user_id=?", (note_id, session["user_id"]))
        conn.commit()
    flash("Заметка удалена навсегда.")
    return redirect(url_for("notes.trash"))


@notes_bp.route("/trash/empty", methods=["POST"])
def empty_trash():
    if not session.get("user_id"):
        return redirect(url_for("auth.login"))
    with get_db() as conn:
        notes = conn.execute(
            "SELECT id FROM NOTE WHERE user_id=? AND status='trash'",
            (session["user_id"],)
        ).fetchall()
        for n in notes:
            atts = conn.execute(
                "SELECT file_path FROM ATTACHMENT WHERE note_id=?",
                (n["id"],)
            ).fetchall()
            for a in atts:
                try:
                    if os.path.exists(a["file_path"]):
                        os.remove(a["file_path"])
                except OSError:
                    pass
            conn.execute("DELETE FROM ATTACHMENT WHERE note_id=?", (n["id"],))
            conn.execute("DELETE FROM NOTE_TAG WHERE note_id=?", (n["id"],))
            conn.execute("DELETE FROM NOTE WHERE id=? AND user_id=?", (n["id"], session["user_id"]))
        conn.commit()
    flash("Корзина очищена.")
    return redirect(url_for("notes.trash"))


@notes_bp.route("/export")
def export_notes():
    if not session.get("user_id"):
        return redirect(url_for("auth.login"))
    try:
        with get_db() as conn:
            rows = conn.execute("""
                SELECT n.title, n.body, n.created_at, GROUP_CONCAT(DISTINCT t.name) AS tags
                FROM NOTE n
                LEFT JOIN NOTE_TAG nt ON nt.note_id=n.id
                LEFT JOIN TAG t ON t.id=nt.tag_id
                WHERE n.user_id=? AND n.status='active'
                GROUP BY n.id
                ORDER BY n.created_at DESC
            """, (session["user_id"],)).fetchall()
        output = io.StringIO()
        writer = csv.writer(output, delimiter=";")
        writer.writerow(["Заголовок", "Текст", "Дата создания", "Теги"])
        for r in rows:
            writer.writerow([r["title"], r["body"], r["created_at"], r["tags"] or ""])
        mem = io.BytesIO(output.getvalue().encode("utf-8-sig"))
        mem.seek(0)
        return send_file(mem, mimetype="text/csv", as_attachment=True, download_name="notes_export.csv")
    except Exception:
        flash("Не удалось сформировать файл экспорта.")
        return redirect(url_for("notes.index"))


@notes_bp.route("/uploads/<path:filename>")
def uploaded_file(filename):
    return send_from_directory(UPLOAD_DIR, filename)