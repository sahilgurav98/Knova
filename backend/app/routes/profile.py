# backend/app/routes/profile.py
from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from ..extensions import db
from ..models import UserProfile

profile_bp = Blueprint("profile", __name__)


@profile_bp.get("")
@jwt_required()
def get_profile():
    user_id = int(get_jwt_identity())
    profile = UserProfile.query.filter_by(user_id=user_id).first()
    if not profile:
        profile = UserProfile(user_id=user_id)
        db.session.add(profile)
        db.session.commit()
    return jsonify({"profile": profile.to_dict()})


@profile_bp.put("")
@jwt_required()
def update_profile():
    user_id = int(get_jwt_identity())
    data = request.get_json(silent=True) or {}
    profile = UserProfile.query.filter_by(user_id=user_id).first()
    if not profile:
        profile = UserProfile(user_id=user_id)
        db.session.add(profile)

    for field in ("education_level", "subjects", "learning_goals", "explanation_style", "extra_notes"):
        if field in data and data[field] is not None:
            setattr(profile, field, str(data[field]).strip())

    db.session.commit()
    return jsonify({"profile": profile.to_dict()})