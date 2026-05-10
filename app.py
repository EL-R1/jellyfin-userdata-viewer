import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    jsonify,
    flash,
)
from functools import wraps
from config import load_config
from auth import authenticate
from queries import (
    get_series_with_watched,
    get_seasons_with_watched,
    get_episodes_in_season,
    get_movies_watched,
    get_favorites,
    LIBRARY_SLUG_TO_ID,
)
from db import get_connection

app = Flask(__name__)
config = load_config()
app.secret_key = config["secret_key"]


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)

    return decorated


@app.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not username or not password:
            flash("Veuillez remplir tous les champs", "error")
            return render_template("login.html")

        result = authenticate(username, password)

        if result["success"]:
            session["user_id"] = result["user_id"]
            session["username"] = result["username"]
            session.permanent = True
            return redirect(url_for("dashboard"))
        else:
            flash(result.get("error", "Échec de l'authentification"), "error")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html", username=session.get("username", "User"))


@app.route("/api/users/current/series/<library_name>")
@login_required
def api_series_by_library(library_name):
    top_parent_id = LIBRARY_SLUG_TO_ID.get(library_name.lower())
    if not top_parent_id:
        return jsonify({"error": "unknown library"}, 404)
    return jsonify(get_series_with_watched(session["user_id"], top_parent_id))


@app.route("/api/users/current/series/<series_id>/seasons")
@login_required
def api_seasons(series_id):
    return jsonify(get_seasons_with_watched(session["user_id"], series_id))


@app.route("/api/users/current/seasons/<season_id>/episodes")
@login_required
def api_episodes(season_id):
    return jsonify(get_episodes_in_season(session["user_id"], season_id))


@app.route("/api/users/current/seasons/<season_id>/unwatched")
@login_required
def api_unwatched(season_id):
    return jsonify(get_unwatched_in_season(session["user_id"], season_id))


@app.route("/api/users/current/movies")
@login_required
def api_movies():
    return jsonify(get_movies_watched(session["user_id"]))


@app.route("/api/users/current/favorites")
@login_required
def api_favorites():
    return jsonify(get_favorites(session["user_id"]))


@app.route("/api/users/current/stats")
@login_required
def api_stats():
    series = get_series_with_watched(session["user_id"])
    total_episodes = sum(s["watched_count"] for s in series)
    return jsonify({
        "series_count": len(series),
        "episode_count": total_episodes,
    })


if __name__ == "__main__":
    from secrets import token_hex

    sk = config["secret_key"]
    if not sk:
        print("=" * 60)
        print("ATTENTION : secret_key n'est pas configurée !")
        print("Générez-en une avec : python3 -c \"import secrets; print(secrets.token_hex(32))\"")
        print("Puis ajoutez-la dans config.json")
        print("=" * 60)

    conn = get_connection()
    if conn is None:
        print(f"AVERTISSEMENT : base de données introuvable")
        print(f"  Chemins vérifiés : {config['jellyfin_db_path']}")
        print("  Configurez jellyfin_db_path dans config.json")
    else:
        print(f"Base de données : {config['jellyfin_db_path']}")

    print(f"Jellyfin Viewer : http://{config['host']}:{config['port']}")
    app.run(host=config["host"], port=config["port"], debug=False)
