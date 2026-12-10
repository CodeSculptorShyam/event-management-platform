from flask import Flask, request, jsonify
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import (
    JWTManager,
    create_access_token,
    jwt_required,
    get_jwt_identity,
)
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv
from sqlalchemy.exc import IntegrityError
import os
import re

load_dotenv()

app = Flask(__name__)

app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv("DATABASE_URL")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["JWT_SECRET_KEY"] = os.getenv("JWT_SECRET_KEY")

if not app.config["SQLALCHEMY_DATABASE_URI"]:
    raise RuntimeError("DATABASE_URL is missing from .env")

if not app.config["JWT_SECRET_KEY"]:
    raise RuntimeError("JWT_SECRET_KEY is missing from .env")

db = SQLAlchemy(app)
jwt = JWTManager(app)

CORS(
    app,
    resources={
        r"/api/*": {
            "origins": os.getenv(
                "FRONTEND_URL", "http://localhost:5173"
            )
        }
    },
)


# Database model: one row per organization.
class Organization(db.Model):
    __tablename__ = "organizations"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(
        db.String(255), unique=True, nullable=False, index=True
    )
    phone = db.Column(db.String(20), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text, nullable=True)


# Check that the API is running.
@app.get("/api/health")
def health_check():
    return jsonify({
        "status": "success",
        "message": "Event Platform API is running",
    }), 200


# Create a new organization account.
@app.post("/api/auth/register")
def register():
    data = request.get_json(silent=True) or {}

    name = data.get("name", "").strip()
    email = data.get("email", "").strip().lower()
    phone = data.get("phone", "").strip()
    password = data.get("password", "")
    description = data.get("description", "").strip()

    if not all([name, email, phone, password]):
        return jsonify({
            "error": "Name, email, phone and password are required"
        }), 400

    if len(name) > 120 or len(email) > 255 or len(phone) > 20:
        return jsonify({"error": "One or more fields are too long"}), 400

    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        return jsonify({"error": "Enter a valid email address"}), 400

    if len(password) < 8:
        return jsonify({
            "error": "Password must contain at least 8 characters"
        }), 400

    if Organization.query.filter_by(email=email).first():
        return jsonify({
            "error": "An account with this email already exists"
        }), 409

    organization = Organization(
        name=name,
        email=email,
        phone=phone,
        password_hash=generate_password_hash(password),
        description=description or None,
    )

    try:
        db.session.add(organization)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({
            "error": "An account with this email already exists"
        }), 409

    return jsonify({
        "message": "Organization registered successfully",
        "organization": {
            "id": organization.id,
            "name": organization.name,
            "email": organization.email,
        },
    }), 201


# Log in and issue an access token.
@app.post("/api/auth/login")
def login():
    data = request.get_json(silent=True) or {}

    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    if not email or not password:
        return jsonify({
            "error": "Email and password are required"
        }), 400

    organization = Organization.query.filter_by(email=email).first()

    if (
        organization is None
        or not check_password_hash(
            organization.password_hash, password
        )
    ):
        return jsonify({"error": "Invalid email or password"}), 401

    access_token = create_access_token(
        identity=str(organization.id)
    )

    return jsonify({
        "message": "Login successful",
        "access_token": access_token,
        "organization": {
            "id": organization.id,
            "name": organization.name,
            "email": organization.email,
        },
    }), 200


# Return the current user's details.
@app.get("/api/auth/me")
@jwt_required()
def current_organization():
    organization_id = int(get_jwt_identity())
    organization = db.session.get(Organization, organization_id)

    if organization is None:
        return jsonify({"error": "Organization not found"}), 404

    return jsonify({
        "id": organization.id,
        "name": organization.name,
        "email": organization.email,
        "phone": organization.phone,
        "description": organization.description,
    }), 200


# Create tables automatically for local development.
with app.app_context():
    db.create_all()


if __name__ == "__main__":
    app.run(
        debug=os.getenv("FLASK_DEBUG") == "1",
        port=5000,
    )