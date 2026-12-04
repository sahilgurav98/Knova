# backend/app/routes/analytics.py
from flask import Blueprint, jsonify
from flask_jwt_extended import get_jwt_identity, jwt_required
from ..analytics.mastery_engine import (
    get_analytics_overview,
    get_concept_mastery,
    get_recommendations,
    get_score_series,
)

analytics_bp = Blueprint("analytics", __name__)


@analytics_bp.get("/overview")
@jwt_required()
def overview():
    user_id = int(get_jwt_identity())
    return jsonify(get_analytics_overview(user_id))


@analytics_bp.get("/scores")
@jwt_required()
def scores():
    user_id = int(get_jwt_identity())
    return jsonify({"scores": get_score_series(user_id)})


@analytics_bp.get("/mastery")
@jwt_required()
def mastery():
    user_id = int(get_jwt_identity())
    items = get_concept_mastery(user_id)
    buckets = [
        {"range": "0-39% (Gap)", "count": sum(1 for x in items if x["mastery_score"] < 40)},
        {"range": "40-69% (Developing)", "count": sum(1 for x in items if 40 <= x["mastery_score"] < 70)},
        {"range": "70-100% (Strong)", "count": sum(1 for x in items if x["mastery_score"] >= 70)},
    ]
    return jsonify({"concepts": items, "distribution": buckets})


@analytics_bp.get("/recommendations")
@jwt_required()
def recommendations():
    user_id = int(get_jwt_identity())
    return jsonify({"recommendations": get_recommendations(user_id)})