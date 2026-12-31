import hashlib
import os
import re
import secrets

from flask import Blueprint, abort, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash

from database import connect

auth = Blueprint("auth", __name__)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def limit(bucket, maximum):
    with connect() as db:
        count = db.execute(
            """INSERT INTO quotas VALUES(%s,now()+interval '1 minute',1)
        ON CONFLICT(bucket) DO UPDATE SET
        used=CASE WHEN quotas.expires<=now() THEN 1 ELSE quotas.used+1 END,
        expires=CASE WHEN quotas.expires<=now() THEN now()+interval '1 minute' ELSE quotas.expires END
        RETURNING used""",
            (digest(bucket),),
        ).fetchone()["used"]
        if secrets.randbelow(100) == 0:
            db.execute("DELETE FROM quotas WHERE expires<now()")
            db.execute("DELETE FROM sessions WHERE expires<now()")
    if count > maximum:
        abort(429)


def owner():
    token = request.cookies.get("__Host-community")
    if token:
        with connect() as db:
            row = db.execute(
                "SELECT identity FROM sessions WHERE digest=%s AND expires>now()",
                (digest(token),),
            ).fetchone()
        if row:
            return row["identity"]
        abort(401)
    key = request.headers.get("Authorization", "")
    if not re.fullmatch("[a-f0-9]{64}", key):
        abort(401)
    return digest(key)


@auth.post("/api/auth/<mode>")
def account(mode):
    if not request.is_json:
        abort(415)
    if mode == "logout":
        with connect() as db:
            db.execute(
                "DELETE FROM sessions WHERE digest=%s",
                (digest(request.cookies.get("__Host-community", "")),),
            )
        response = jsonify(ok=True)
        response.delete_cookie("__Host-community", secure=True, path="/")
        return response
    if os.getenv("REQUIRE_SSO") == "1":
        return jsonify(error="Use your organization login."), 403
    if mode not in ("register", "login"):
        abort(404)
    limit("auth:" + str(request.remote_addr), 12)
    data = request.get_json()
    if not isinstance(data, dict):
        abort(400)
    username = data.get("username")
    password = data.get("password")
    if (
        not isinstance(username, str)
        or not re.fullmatch(r"[a-zA-Z0-9_]{3,40}", username)
        or not isinstance(password, str)
        or not 12 <= len(password) <= 128
    ):
        return jsonify(
            error="Use 3–40 letters, digits or underscores and a 12–128 character password."
        ), 400
    username = username.lower()
    limit("login:" + username, 8)
    token = secrets.token_hex(32)
    with connect() as db:
        if mode == "register":
            identity = "account-" + secrets.token_hex(32)
            if not db.execute(
                "INSERT INTO accounts VALUES(%s,%s,%s) ON CONFLICT DO NOTHING",
                (username, identity, generate_password_hash(password)),
            ).rowcount:
                return jsonify(error="Username unavailable."), 409
        else:
            row = db.execute(
                "SELECT * FROM accounts WHERE username=%s", (username,)
            ).fetchone()
            if not row or not check_password_hash(row["password_hash"], password):
                abort(401)
            identity = row["identity"]
        db.execute(
            "INSERT INTO sessions VALUES(%s,%s,now()+interval '12 hours')",
            (digest(token), identity),
        )
    response = jsonify(ok=True)
    response.set_cookie(
        "__Host-community",
        token,
        secure=True,
        httponly=True,
        samesite="Strict",
        max_age=43200,
    )
    return response
