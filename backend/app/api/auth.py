from time import time

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import (
    create_access_token,
    create_refresh_token,
    decode_token,
    get_jwt,
    get_jwt_identity,
    jwt_required,
)
from flask_jwt_extended.exceptions import JWTDecodeError
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from app import db
from app.extensions import limiter
from app.models import User

auth_bp = Blueprint("auth", __name__)
VALID_PROFILES = {"SHORT_TERM", "LONG_TERM", "BOTH"}


def _json_body():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return None
    return body


def _block_token(payload):
    ttl = max(int(payload["exp"] - time()), 1)
    current_app.extensions["redis"].set(
        f"jwt:blocklist:{payload['jti']}", "revoked", ex=ttl
    )


@auth_bp.post("/register")
@limiter.limit("5 per minute; 20 per hour")
def register():
    body = _json_body()
    if body is None:
        return jsonify(error="A JSON request body is required."), 400

    full_name = body.get("full_name")
    email = body.get("email")
    password = body.get("password", "")
    profile = body.get("investor_profile", body.get("investor_horizon", "BOTH"))

    if not isinstance(full_name, str) or not full_name.strip() or len(full_name.strip()) > 120:
        return jsonify(error="Full name is required and must be 120 characters or fewer."), 400
    if not isinstance(email, str):
        return jsonify(error="A valid email address is required."), 400
    email = email.strip().lower()
    if len(email) > 255 or email.count("@") != 1 or "." not in email.rsplit("@", 1)[-1]:
        return jsonify(error="A valid email address is required."), 400
    if not isinstance(password, str) or len(password) < 8:
        return jsonify(error="Password must be at least 8 characters."), 400
    if not isinstance(profile, str) or profile.upper() not in VALID_PROFILES:
        return jsonify(error="Choose SHORT_TERM, LONG_TERM, or BOTH for investor_profile."), 400
    if body.get("terms_accepted") is not True:
        return jsonify(error="You must accept the terms to create an account."), 400

    user = User(
        full_name=full_name.strip(),
        email=email,
        investor_profile=profile.upper(),
    )
    user.set_password(password)
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(error="An account with this email already exists."), 409

    return jsonify(message="Account created. Please sign in."), 201


@auth_bp.post("/login")
@limiter.limit("10 per minute; 60 per hour")
def login():
    body = _json_body()
    if body is None:
        return jsonify(error="A JSON request body is required."), 400
    email = body.get("email", "")
    password = body.get("password", "")
    if not isinstance(email, str) or not isinstance(password, str):
        return jsonify(error="Email and password are required."), 400

    user = db.session.execute(
        db.select(User).where(func.lower(User.email) == email.strip().lower())
    ).scalar_one_or_none()
    if user is None or not user.is_active or not user.check_password(password):
        return jsonify(error="Invalid email or password."), 401

    return jsonify(
        access_token=create_access_token(identity=str(user.id)),
        refresh_token=create_refresh_token(identity=str(user.id)),
        user=user.to_dict(),
    ), 200


@auth_bp.post("/refresh")
@jwt_required(refresh=True)
def refresh():
    identity = get_jwt_identity()
    return jsonify(access_token=create_access_token(identity=identity)), 200


@auth_bp.get("/me")
@jwt_required()
def me():
    try:
        user_id = int(get_jwt_identity())
    except (TypeError, ValueError):
        return jsonify(error="User account is unavailable."), 401
    user = db.session.get(User, user_id)
    if user is None or not user.is_active:
        return jsonify(error="User account is unavailable."), 401
    return jsonify(user=user.to_dict()), 200


@auth_bp.post("/logout")
@jwt_required()
def logout():
    access_payload = get_jwt()
    body = _json_body() or {}
    refresh_token = body.get("refresh_token")
    refresh_payload = None
    if refresh_token:
        if not isinstance(refresh_token, str):
            return jsonify(error="refresh_token must be a string."), 400
        try:
            refresh_payload = decode_token(refresh_token)
        except JWTDecodeError:
            return jsonify(error="The supplied refresh token is invalid."), 400
        if (
            refresh_payload.get("type") != "refresh"
            or refresh_payload.get("sub") != get_jwt_identity()
        ):
            return jsonify(error="The supplied refresh token does not match this user."), 400

    _block_token(access_payload)
    if refresh_payload:
        _block_token(refresh_payload)

    return jsonify(message="Logged out successfully."), 200
