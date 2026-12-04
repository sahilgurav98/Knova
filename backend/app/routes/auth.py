# backend/app/routes/auth.py
from flask import Blueprint, jsonify, request
from flask_jwt_extended import create_access_token, get_jwt_identity, jwt_required
from ..extensions import db
from ..models import User, UserProfile

auth_bp = Blueprint("auth", __name__)


@auth_bp.post("/register")
def register():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    if not name or not email or not password:
        return jsonify({"error": "VALIDATION_ERROR", "message": "Name, email, and password are required."}), 400
    if "@" not in email or "." not in email.split("@")[-1]:
        return jsonify({"error": "VALIDATION_ERROR", "message": "Please provide a valid email address."}), 400
    if len(password) < 8:
        return jsonify({"error": "VALIDATION_ERROR", "message": "Password must be at least 8 characters long."}), 400

    if User.query.filter_by(email=email).first():
        return jsonify({"error": "CONFLICT", "message": "An account with this email already exists."}), 409

    user = User(name=name, email=email)
    user.set_password(password)
    db.session.add(user)
    db.session.flush()

    profile = UserProfile(user_id=user.id)
    db.session.add(profile)
    db.session.commit()

    token = create_access_token(identity=str(user.id))
    return jsonify({
        "access_token": token,
        "user": {"id": user.id, "name": user.name, "email": user.email},
        "profile": profile.to_dict(),
    }), 201


@auth_bp.post("/login")
def login():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    user = User.query.filter_by(email=email).first()
    if not user or not user.check_password(password):
        return jsonify({"error": "INVALID_CREDENTIALS", "message": "Invalid email or password."}), 401

    token = create_access_token(identity=str(user.id))
    return jsonify({
        "access_token": token,
        "user": {"id": user.id, "name": user.name, "email": user.email},
        "profile": user.profile.to_dict() if user.profile else None,
    })


@auth_bp.get("/me")
@jwt_required()
def me():
    user_id = int(get_jwt_identity())
    user = db.session.get(User, user_id)
    if not user:
        return jsonify({"error": "NOT_FOUND", "message": "User not found."}), 404
    return jsonify({
        "user": {"id": user.id, "name": user.name, "email": user.email},
        "profile": user.profile.to_dict() if user.profile else None,
    })