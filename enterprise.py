import hashlib
import os
import secrets

from authlib.integrations.flask_client import OAuth
from flask import abort, redirect

from database import connect
from identity import digest


def configure(app):
    required = [
        "OIDC_ISSUER",
        "OIDC_CLIENT_ID",
        "OIDC_CLIENT_SECRET",
        "SESSION_SECRET",
        "PUBLIC_ORIGIN",
    ]
    if not all(os.getenv(k) for k in required):
        return False
    issuer = os.environ["OIDC_ISSUER"].rstrip("/")
    origin = os.environ["PUBLIC_ORIGIN"].rstrip("/")
    if not issuer.startswith("https://") or not origin.startswith("https://"):
        raise ValueError("HTTPS required for identity provider and public origin")
    app.config.update(
        SECRET_KEY=os.environ["SESSION_SECRET"],
        SESSION_COOKIE_SECURE=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_HTTPONLY=True,
    )
    provider = OAuth(app).register(
        "organization",
        client_id=os.environ["OIDC_CLIENT_ID"],
        client_secret=os.environ["OIDC_CLIENT_SECRET"],
        server_metadata_url=issuer + "/.well-known/openid-configuration",
        client_kwargs={
            "scope": "openid profile email",
            "code_challenge_method": "S256",
        },
    )

    @app.get("/sso")
    def sso():
        return provider.authorize_redirect(origin + "/sso/callback")

    @app.get("/sso/callback")
    def callback():
        claims = provider.authorize_access_token()["userinfo"]
        domain = os.getenv("OIDC_DOMAIN", "").lower()
        if claims["iss"].rstrip("/") != issuer or not claims["sub"]:
            abort(403)
        if domain and (
            claims.get("email_verified") is not True
            or not claims.get("email", "").lower().endswith("@" + domain)
        ):
            abort(403)
        identity = (
            "account-sso-"
            + hashlib.sha256((issuer + "|" + claims["sub"]).encode()).hexdigest()
        )
        token = secrets.token_hex(32)
        with connect() as db:
            db.execute(
                "INSERT INTO accounts VALUES(%s,%s,'!') ON CONFLICT DO NOTHING",
                (identity, identity),
            )
            db.execute(
                "INSERT INTO sessions VALUES(%s,%s,now()+interval '12 hours')",
                (digest(token), identity),
            )
        response = redirect("/")
        response.set_cookie(
            "__Host-community",
            token,
            secure=True,
            httponly=True,
            samesite="Strict",
            max_age=43200,
        )
        return response

    return True
