import os
import secrets
from pathlib import Path

from flask import Flask, abort, jsonify, request, send_file

from database import connect, pool
from enterprise import configure
from identity import auth, limit, owner
from learning import VERSION, choose, features, learn
from outreach import permitted

app = Flask(__name__)
app.register_blueprint(auth)
sso_enabled = configure(app)
app.config["MAX_CONTENT_LENGTH"] = 8192
areas = [
    "Scams",
    "Employment",
    "Education",
    "Food",
    "Civic",
    "Energy",
    "Accessibility",
    "Research",
]


def setup():
    with connect() as db:
        db.execute("SELECT pg_advisory_xact_lock(763812)")
        db.execute("""CREATE TABLE IF NOT EXISTS cases(
          id bigint generated always as identity primary key, owner text, area text,
          details text, amount float8, action int, success boolean,
          created timestamptz default now(), due timestamptz default now(),
          stage int default 0, result text default '')""")
        db.execute("""CREATE TABLE IF NOT EXISTS model(
          area text, action int, weights float8[], samples int default 0,
          primary key(area,action))""")
        db.execute("""ALTER TABLE cases ADD COLUMN IF NOT EXISTS recipient text,
            ADD COLUMN IF NOT EXISTS stop_key text,
            ADD COLUMN IF NOT EXISTS mail_status text,
            ADD COLUMN IF NOT EXISTS attempts int default 0""")
        for area in areas:
            for action in (2, 3):
                db.execute(
                    "INSERT INTO model VALUES(%s,%s,ARRAY[0,0],0) ON CONFLICT DO NOTHING",
                    (area, action),
                )

        db.execute(Path(__file__).with_name("upgrade.sql").read_text())


@app.after_request
def protect(response):
    if request.method == "POST" and response.status_code < 300:
        from worker import wake

        wake.set()
    response.headers["Cache-Control"] = "no-store"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self' blob: 'wasm-unsafe-eval'; connect-src 'self' https://cdn.jsdelivr.net https://huggingface.co https://*.huggingface.co https://*.hf.co https://raw.githubusercontent.com; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'"
    )
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@app.errorhandler(429)
def throttled(error):
    return jsonify(error="Too many requests. Retry in a minute."), 429


@app.errorhandler(401)
def unauthorized(error):
    return jsonify(error="Sign in again or sign out to return to guest mode."), 401


@app.get("/")
def home():
    return send_file("index.html")


@app.get("/<any(agent.js,ui.js,chat.js):script>")
def scripts(script):
    return send_file(script)


@app.get("/api/events/<int:case_id>")
def events(case_id):
    user = owner()
    with connect() as db:
        rows = db.execute(
            """SELECT recorded,event,a.stage FROM activity a JOIN cases c ON c.id=a.case_id
           WHERE c.owner=%s AND c.id=%s ORDER BY event_id DESC LIMIT 30""",
            (user, case_id),
        ).fetchall()
    return jsonify(rows)


@app.get("/health")
def health():
    with connect() as db:
        db.execute("SELECT 1 FROM model")
    return "ok"


@app.route("/api/cases", methods=["GET", "POST"])
def cases():
    user = owner()
    if os.getenv("REQUIRE_SSO") == "1" and not user.startswith("account-sso-"):
        return jsonify(error="Organization login required.", sso=sso_enabled), 403
    if request.method == "POST":
        limit("submit:" + user, 30 if user.startswith("account-") else 8)
        limit("network:" + str(request.remote_addr), 180)
    with connect() as db:
        if request.method == "POST":
            data = request.get_json()
            if not isinstance(data, dict) or data.get("area") not in areas:
                abort(400)
            use_ai = data.get("ai") is True
            if use_ai and (
                not os.getenv("OPENAI_API_KEY") or not user.startswith("account-")
            ):
                abort(403)
            details = data.get("details")
            if (
                not isinstance(details, str)
                or not details.strip()
                or len(details) > 1500
            ):
                abort(400)
            try:
                amount = float(data["number"])
            except (KeyError, TypeError, ValueError, OverflowError):
                abort(400)
            if not 0 <= amount <= 1e12 or (
                data["area"] == "Education" and amount > 100
            ):
                abort(400)
            recipient = data.get("recipient", "")
            if not isinstance(recipient, str):
                abort(400)
            recipient = recipient.strip().lower()
            request_key = request.headers.get("Idempotency-Key")
            if request_key:
                if len(request_key) > 100:
                    abort(400)
                db.execute(
                    "SELECT pg_advisory_xact_lock(hashtext(%s))", (user + request_key,)
                )
                existing = db.execute(
                    "SELECT id FROM cases WHERE owner=%s AND request_key=%s",
                    (user, request_key),
                ).fetchone()
                if existing:
                    return snapshot(db, user)
            if recipient:
                if (
                    not user.startswith("account-")
                    or not permitted(recipient)
                    or data.get("consent") is not True
                ):
                    return jsonify(
                        error="Email unavailable for this address. Check the approved recipients and sender configuration."
                    ), 400
                db.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (recipient,))
                count = db.execute(
                    "SELECT count(*) AS n FROM cases WHERE recipient=%s AND created>now()-interval '24 hours'",
                    (recipient,),
                ).fetchone()
                if count["n"] >= 2:
                    return jsonify(
                        error="Daily outreach limit reached for this address."
                    ), 429
            rows = db.execute(
                "SELECT * FROM model WHERE area=%s ORDER BY action", (data["area"],)
            ).fetchall()
            choice, score, probability = choose(rows, features(amount, details))
            db.execute(
                """INSERT INTO cases(owner,area,details,amount,action,recipient,stop_key,
                         prediction,propensity,policy,request_key,use_ai) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                (
                    user,
                    data["area"],
                    details,
                    amount,
                    choice["action"],
                    recipient or None,
                    secrets.token_hex(32),
                    score,
                    probability,
                    VERSION,
                    request_key or None,
                    use_ai,
                ),
            )
        return snapshot(db, user)


def snapshot(db, user):
    before = request.args.get("before", 2**63 - 1, type=int)
    if not 0 < before < 2**63:
        abort(400)
    records = db.execute(
        """SELECT id,area,details,amount,action,success,created,stage,result,
        recipient,mail_status,policy,prediction,propensity,failures FROM cases
        WHERE owner=%s AND id<%s ORDER BY id DESC LIMIT 26""",
        (user, before),
    ).fetchall()
    stats = db.execute("""SELECT area,action,samples,evaluated,
          squared_error/nullif(evaluated,0) AS brier FROM model ORDER BY area,action""").fetchall()
    return jsonify(
        sso=sso_enabled,
        signedIn=user.startswith("account-"),
        ai=bool(os.getenv("OPENAI_API_KEY")),
        records=records[:25],
        stats=stats,
        more=len(records) > 25,
    )


@app.post("/api/outcome/<int:case_id>")
def outcome(case_id):
    data = request.get_json()
    if not isinstance(data, dict) or type(data.get("success")) is not bool:
        abort(400)
    user = owner()
    if os.getenv("REQUIRE_SSO") == "1" and not user.startswith("account-sso-"):
        return jsonify(error="Organization login required.", sso=sso_enabled), 403
    limit("feedback:" + user, 60)
    with connect() as db:
        case = db.execute(
            """UPDATE cases SET success=%s,learned_at=now() WHERE id=%s AND owner=%s
            AND stage>0 AND success IS NULL RETURNING area,action,amount,details,prediction,policy""",
            (data["success"], case_id, user),
        ).fetchone()
        if not case:
            abort(409)
        if user.startswith("account-"):
            learn(db, case, data["success"])
        if not data["success"] and case["policy"] != "second-attempt":
            db.execute(
                """INSERT INTO cases(owner,area,details,amount,action,policy)
                SELECT owner,area,details,amount,5-action,'second-attempt' FROM cases WHERE id=%s""",
                (case_id,),
            )
    return jsonify(saved=True)


@app.route("/stop/<key>", methods=["GET", "POST"])
def stop(key):
    if request.method == "GET":
        return '<form method="post"><button>Stop email reminders for this case</button></form>'
    with connect() as db:
        if not db.execute(
            "UPDATE cases SET mail_status='Stopped' WHERE stop_key=%s AND recipient IS NOT NULL",
            (key,),
        ).rowcount:
            abort(404)
    return "Email reminders stopped."


if __name__ == "__main__":
    setup()
    if os.getenv("PRIMARY_DATABASE_URL") and os.getenv("MIGRATE_FROM_RENDER") == "1":
        from migrate import transfer

        transfer(os.environ["DATABASE_URL"], os.environ["PRIMARY_DATABASE_URL"])
    pool().close()
    pool.cache_clear()
    os.execvp(
        "gunicorn",
        [
            "gunicorn",
            "--bind",
            "0.0.0.0:" + os.environ.get("PORT", "8000"),
            "--config",
            "gunicorn.conf.py",
            "server:app",
        ],
    )
