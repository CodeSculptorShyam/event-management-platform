
from datetime import datetime
import os
import re

from dotenv import load_dotenv
from flask import Flask, request, jsonify
from flask_cors import CORS
from flask_jwt_extended import (
    JWTManager,
    create_access_token,
    jwt_required,
    get_jwt_identity,
)
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash, check_password_hash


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


# --------------------------------------------------
# DATABASE MODELS
# --------------------------------------------------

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


class Event(db.Model):
    __tablename__ = "events"

    id = db.Column(db.Integer, primary_key=True)

    organization_id = db.Column(
        db.Integer,
        db.ForeignKey("organizations.id"),
        nullable=False,
        index=True,
    )

    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    location = db.Column(db.String(255), nullable=True)

    start_date = db.Column(
        db.DateTime(timezone=True), nullable=False
    )
    end_date = db.Column(
        db.DateTime(timezone=True), nullable=False
    )

    capacity = db.Column(db.Integer, nullable=False)

    status = db.Column(
        db.String(20), nullable=False, default="draft"
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        server_default=db.func.now(),
    )


# --------------------------------------------------
# HELPERS
# --------------------------------------------------

def get_current_organization():
    """Return the organization identified by the JWT."""
    identity = get_jwt_identity()

    try:
        organization_id = int(identity)
    except (TypeError, ValueError):
        return None

    return db.session.get(Organization, organization_id)


def parse_datetime(value):
    """Parse an ISO 8601 date/time string."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError("A valid date and time is required")

    try:
        parsed = datetime.fromisoformat(
            value.strip().replace("Z", "+00:00")
        )
    except ValueError:
        raise ValueError(
            "Use ISO 8601 date/time, e.g. 2027-01-15T10:00:00+05:30"
        )

    # PostgreSQL stores timezone-aware values when timezone=True.
    # Treat values without a timezone as UTC.
    if parsed.tzinfo is None:
        from datetime import timezone
        parsed = parsed.replace(tzinfo=timezone.utc)

    return parsed


def event_to_dict(event):
    return {
        "id": event.id,
        "organization_id": event.organization_id,
        "title": event.title,
        "description": event.description,
        "location": event.location,
        "start_date": event.start_date.isoformat(),
        "end_date": event.end_date.isoformat(),
        "capacity": event.capacity,
        "status": event.status,
        "created_at": (
            event.created_at.isoformat()
            if event.created_at else None
        ),
    }


def validate_event_data(data, existing_event=None):
    """Validate event fields for creation and updates."""
    values = {}

    if "title" in data or existing_event is None:
        title = data.get("title", "")
        if not isinstance(title, str) or not title.strip():
            return None, "Event title is required"
        if len(title.strip()) > 200:
            return None, "Event title must be at most 200 characters"
        values["title"] = title.strip()

    for field, max_length in (
        ("description", None),
        ("location", 255),
    ):
        if field in data or existing_event is None:
            value = data.get(field)
            if value is not None and not isinstance(value, str):
                return None, f"{field} must be text"
            if field == "location" and value and len(value) > max_length:
                return None, "Location must be at most 255 characters"
            values[field] = value.strip() if value else None

    for field in ("start_date", "end_date"):
        if field in data or existing_event is None:
            try:
                values[field] = parse_datetime(data.get(field))
            except ValueError as exc:
                return None, str(exc)

    if "capacity" in data or existing_event is None:
        capacity = data.get("capacity")
        if (
            isinstance(capacity, bool)
            or not isinstance(capacity, int)
            or capacity < 1
        ):
            return None, "Capacity must be a positive integer"
        values["capacity"] = capacity

    if "status" in data:
        status = data["status"]
        if status not in ("draft", "published", "cancelled"):
            return None, "Status must be draft, published, or cancelled"
        values["status"] = status
    elif existing_event is None:
        values["status"] = "draft"

    start_date = values.get(
        "start_date",
        existing_event.start_date if existing_event else None,
    )
    end_date = values.get(
        "end_date",
        existing_event.end_date if existing_event else None,
    )

    if start_date and end_date and end_date <= start_date:
        return None, "End date must be after start date"

    return values, None


# --------------------------------------------------
# HEALTH CHECK
# --------------------------------------------------

@app.get("/api/health")
def health_check():
    return jsonify({
        "status": "success",
        "message": "Event Platform API is running",
    }), 200


# --------------------------------------------------
# ORGANIZATION AUTHENTICATION
# --------------------------------------------------

@app.post("/api/auth/register")
def register():
    data = request.get_json(silent=True) or {}

    name = data.get("name", "")
    email = data.get("email", "")
    phone = data.get("phone", "")
    password = data.get("password", "")
    description = data.get("description", "")

    if not all(
        isinstance(value, str)
        for value in (name, email, phone, password, description)
    ):
        return jsonify({"error": "Invalid field types"}), 400

    name = name.strip()
    email = email.strip().lower()
    phone = phone.strip()
    description = description.strip()

    if not all([name, email, phone, password]):
        return jsonify({
            "error": "Name, email, phone and password are required"
        }), 400

    if len(name) > 120 or len(email) > 255 or len(phone) > 20:
        return jsonify({
            "error": "One or more fields are too long"
        }), 400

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


@app.post("/api/auth/login")
def login():
    data = request.get_json(silent=True) or {}

    email = data.get("email", "")
    password = data.get("password", "")

    if not isinstance(email, str) or not isinstance(password, str):
        return jsonify({"error": "Invalid field types"}), 400

    email = email.strip().lower()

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


@app.get("/api/auth/me")
@jwt_required()
def current_organization():
    organization = get_current_organization()

    if organization is None:
        return jsonify({"error": "Organization not found"}), 404

    return jsonify({
        "id": organization.id,
        "name": organization.name,
        "email": organization.email,
        "phone": organization.phone,
        "description": organization.description,
    }), 200


# --------------------------------------------------
# EVENT MANAGEMENT
# All event routes require JWT authentication.
# Every query is scoped to the logged-in organization.
# --------------------------------------------------

@app.post("/api/events")
@jwt_required()
def create_event():
    organization = get_current_organization()

    if organization is None:
        return jsonify({"error": "Organization not found"}), 404

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "A JSON request body is required"}), 400

    values, error = validate_event_data(data)
    if error:
        return jsonify({"error": error}), 400

    event = Event(
        organization_id=organization.id,
        **values,
    )

    db.session.add(event)
    db.session.commit()

    return jsonify({
        "message": "Event created successfully",
        "event": event_to_dict(event),
    }), 201


@app.get("/api/events")
@jwt_required()
def list_events():
    organization = get_current_organization()

    if organization is None:
        return jsonify({"error": "Organization not found"}), 404

    events = (
        Event.query
        .filter_by(organization_id=organization.id)
        .order_by(Event.created_at.desc())
        .all()
    )

    return jsonify({
        "events": [event_to_dict(event) for event in events]
    }), 200


@app.get("/api/events/<int:event_id>")
@jwt_required()
def get_event(event_id):
    organization = get_current_organization()

    if organization is None:
        return jsonify({"error": "Organization not found"}), 404

    event = Event.query.filter_by(
        id=event_id,
        organization_id=organization.id,
    ).first()

    if event is None:
        return jsonify({"error": "Event not found"}), 404

    return jsonify({"event": event_to_dict(event)}), 200


@app.put("/api/events/<int:event_id>")
@jwt_required()
def update_event(event_id):
    organization = get_current_organization()

    if organization is None:
        return jsonify({"error": "Organization not found"}), 404

    event = Event.query.filter_by(
        id=event_id,
        organization_id=organization.id,
    ).first()

    if event is None:
        return jsonify({"error": "Event not found"}), 404

    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not data:
        return jsonify({"error": "A JSON request body is required"}), 400

    allowed_fields = {
        "title", "description", "location",
        "start_date", "end_date", "capacity", "status",
    }
    if set(data) - allowed_fields:
        return jsonify({"error": "Request contains unknown fields"}), 400

    values, error = validate_event_data(data, existing_event=event)
    if error:
        return jsonify({"error": error}), 400

    for field, value in values.items():
        setattr(event, field, value)

    db.session.commit()

    return jsonify({
        "message": "Event updated successfully",
        "event": event_to_dict(event),
    }), 200


@app.delete("/api/events/<int:event_id>")
@jwt_required()
def delete_event(event_id):
    organization = get_current_organization()

    if organization is None:
        return jsonify({"error": "Organization not found"}), 404

    event = Event.query.filter_by(
        id=event_id,
        organization_id=organization.id,
    ).first()

    if event is None:
        return jsonify({"error": "Event not found"}), 404

    db.session.delete(event)
    db.session.commit()

    return jsonify({"message": "Event deleted successfully"}), 200


# --------------------------------------------------
# CREATE MISSING TABLES FOR LOCAL DEVELOPMENT
# --------------------------------------------------

with app.app_context():
    db.create_all()


if __name__ == "__main__":
    app.run(
        debug=os.getenv("FLASK_DEBUG") == "1",
        port=5000,
    )
