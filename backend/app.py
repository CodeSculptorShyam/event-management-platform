
import os
from datetime import datetime, timezone

from dotenv import load_dotenv
from flask import Flask, request, jsonify
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import (
    JWTManager,
    create_access_token,
    jwt_required,
    get_jwt_identity,
)
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash, check_password_hash

load_dotenv()

app = Flask(__name__)

database_url = os.getenv("DATABASE_URL")
jwt_secret = os.getenv("JWT_SECRET_KEY")

if not database_url or not jwt_secret:
    raise RuntimeError(
        "DATABASE_URL and JWT_SECRET_KEY must be set in backend/.env"
    )

app.config["SQLALCHEMY_DATABASE_URI"] = database_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["JWT_SECRET_KEY"] = jwt_secret

db = SQLAlchemy(app)
jwt = JWTManager(app)

CORS(
    app,
    resources={
        r"/api/*": {
            "origins": os.getenv(
                "FRONTEND_URL",
                "http://localhost:5173"
            )
        }
    },
)


# -------------------- DATABASE MODELS --------------------

class Organization(db.Model):
    __tablename__ = "organizations"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    email = db.Column(
        db.String(255), unique=True, nullable=False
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


class EventRegistration(db.Model):
    __tablename__ = "event_registrations"

    id = db.Column(db.Integer, primary_key=True)

    event_id = db.Column(
        db.Integer,
        db.ForeignKey("events.id"),
        nullable=False,
    )

    attendee_name = db.Column(
        db.String(150), nullable=False
    )
    attendee_email = db.Column(
        db.String(255), nullable=False
    )
    attendee_phone = db.Column(
        db.String(20), nullable=True
    )
    ticket_category = db.Column(
        db.String(80), nullable=True, default="General Admission"
    )

    status = db.Column(
        db.String(20), nullable=False, default="confirmed"
    )

    registered_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        server_default=db.func.now(),
    )

    __table_args__ = (
        db.UniqueConstraint(
            "event_id",
            "attendee_email",
            name="uq_event_attendee_email",
        ),
    )


# -------------------- HELPER FUNCTIONS --------------------

def organization_to_dict(organization):
    return {
        "id": organization.id,
        "name": organization.name,
        "email": organization.email,
        "phone": organization.phone,
        "description": organization.description,
    }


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


def registration_to_dict(registration):
    return {
        "id": registration.id,
        "event_id": registration.event_id,
        "attendee_name": registration.attendee_name,
        "attendee_email": registration.attendee_email,
        "attendee_phone": registration.attendee_phone,
        "ticket_category": registration.ticket_category or "General Admission",
        "status": registration.status,
        "registered_at": (
            registration.registered_at.isoformat()
            if registration.registered_at else None
        ),
    }


def get_current_organization():
    organization_id = get_jwt_identity()

    return db.session.get(
        Organization, int(organization_id)
    )


def parse_datetime(value):
    if not isinstance(value, str):
        return None

    try:
        parsed = datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )

        if parsed.tzinfo is None:
            parsed = parsed.replace(
                tzinfo=timezone.utc
            )

        return parsed

    except ValueError:
        return None


def validate_event_data(data, existing_event=None):
    if not isinstance(data, dict):
        return None, "Request body must be a JSON object."

    result = {}

    if existing_event is None or "title" in data:
        title = data.get(
            "title",
            existing_event.title if existing_event else None,
        )

        if not isinstance(title, str) or not title.strip():
            return None, "A valid title is required."

        result["title"] = title.strip()

    for field in ("description", "location"):
        if field in data:
            value = data[field]

            if value is not None and not isinstance(value, str):
                return None, f"{field} must be a string."

            if field == "location" and value and len(value) > 255:
                return None, "Location must be 255 characters or fewer."

            result[field] = value

    for field in ("start_date", "end_date"):
        if field in data:
            parsed = parse_datetime(data[field])

            if parsed is None:
                return None, f"{field} must be a valid ISO date."

            result[field] = parsed

    if existing_event is None:
        if "start_date" not in result:
            return None, "start_date is required."
        if "end_date" not in result:
            return None, "end_date is required."

    start_date = result.get(
        "start_date",
        existing_event.start_date if existing_event else None,
    )
    end_date = result.get(
        "end_date",
        existing_event.end_date if existing_event else None,
    )

    if start_date and end_date and end_date <= start_date:
        return None, "end_date must be after start_date."

    if existing_event is None or "capacity" in data:
        capacity = data.get(
            "capacity",
            existing_event.capacity if existing_event else None,
        )

        if (
            isinstance(capacity, bool)
            or not isinstance(capacity, int)
            or capacity < 1
        ):
            return None, "Capacity must be a positive integer."

        result["capacity"] = capacity

    if "status" in data or existing_event is None:
        status = data.get(
            "status",
            existing_event.status if existing_event else "draft",
        )

        if status not in ("draft", "published", "cancelled"):
            return None, "Status must be draft, published, or cancelled."

        result["status"] = status

    return result, None


# -------------------- HEALTH CHECK --------------------

@app.route("/api/health", methods=["GET"])
def health_check():
    return jsonify({
        "status": "success",
        "message": "Event Platform API is running",
    }), 200


# -------------------- ORGANIZATION AUTHENTICATION --------------------

@app.route("/api/auth/register", methods=["POST"])
def register_organization():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "A JSON body is required."}), 400

    name = data.get("name")
    email = data.get("email")
    phone = data.get("phone")
    password = data.get("password")

    if not all(
        isinstance(value, str) and value.strip()
        for value in (name, email, phone, password)
    ):
        return jsonify({
            "error": "Name, email, phone, and password are required."
        }), 400

    email = email.strip().lower()

    if "@" not in email:
        return jsonify({"error": "Enter a valid email address."}), 400

    if len(password) < 8:
        return jsonify({
            "error": "Password must be at least 8 characters."
        }), 400

    organization = Organization(
        name=name.strip(),
        email=email,
        phone=phone.strip(),
        password_hash=generate_password_hash(password),
    )

    db.session.add(organization)

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({
            "error": "An organization with this email already exists."
        }), 409

    return jsonify({
        "message": "Organization registered successfully",
        "organization": organization_to_dict(organization),
    }), 201


@app.route("/api/auth/login", methods=["POST"])
def login_organization():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "A JSON body is required."}), 400

    email = data.get("email")
    password = data.get("password")

    if not isinstance(email, str) or not isinstance(password, str):
        return jsonify({
            "error": "Email and password are required."
        }), 400

    organization = Organization.query.filter_by(
        email=email.strip().lower()
    ).first()

    if (
        organization is None
        or not check_password_hash(
            organization.password_hash, password
        )
    ):
        return jsonify({
            "error": "Invalid email or password"
        }), 401

    token = create_access_token(
        identity=str(organization.id)
    )

    return jsonify({
        "message": "Login successful",
        "access_token": token,
        "organization": organization_to_dict(organization),
    }), 200


@app.route("/api/auth/me", methods=["GET"])
@jwt_required()
def get_my_organization():
    organization = get_current_organization()

    if organization is None:
        return jsonify({"error": "Organization not found."}), 404

    return jsonify({
        "organization": organization_to_dict(organization)
    }), 200


# -------------------- PUBLIC EVENT PAGES --------------------

@app.route("/api/public/events", methods=["GET"])
def get_public_events():
    """List published events for the public attendee-facing page."""
    events = Event.query.filter_by(
        status="published"
    ).order_by(Event.start_date.asc()).all()

    result = []
    for event in events:
        confirmed_count = EventRegistration.query.filter_by(
            event_id=event.id,
            status="confirmed",
        ).count()
        item = event_to_dict(event)
        item["available_tickets"] = max(event.capacity - confirmed_count, 0)
        item["ticket_categories"] = ["General Admission", "VIP"]
        result.append(item)

    return jsonify({"events": result}), 200


@app.route("/api/public/events/<int:event_id>", methods=["GET"])
def get_public_event(event_id):
    """Return details for one published event without requiring a login."""
    event = Event.query.filter_by(
        id=event_id,
        status="published",
    ).first()

    if event is None:
        return jsonify({"error": "Published event not found."}), 404

    confirmed_count = EventRegistration.query.filter_by(
        event_id=event.id,
        status="confirmed",
    ).count()

    result = event_to_dict(event)
    result["available_tickets"] = max(event.capacity - confirmed_count, 0)
    result["ticket_categories"] = ["General Admission", "VIP"]

    return jsonify({"event": result}), 200


# -------------------- EVENT CRUD --------------------

@app.route("/api/events", methods=["POST"])
@jwt_required()
def create_event():
    organization = get_current_organization()

    if organization is None:
        return jsonify({"error": "Organization not found."}), 404

    data, error = validate_event_data(
        request.get_json(silent=True)
    )

    if error:
        return jsonify({"error": error}), 400

    event = Event(
        organization_id=organization.id,
        **data,
    )

    db.session.add(event)
    db.session.commit()

    return jsonify({
        "message": "Event created successfully",
        "event": event_to_dict(event),
    }), 201


@app.route("/api/events", methods=["GET"])
@jwt_required()
def get_events():
    organization = get_current_organization()

    if organization is None:
        return jsonify({"error": "Organization not found."}), 404

    events = Event.query.filter_by(
        organization_id=organization.id
    ).order_by(Event.id.desc()).all()

    return jsonify({
        "events": [event_to_dict(event) for event in events]
    }), 200


@app.route("/api/events/<int:event_id>", methods=["GET"])
@jwt_required()
def get_event(event_id):
    organization = get_current_organization()

    if organization is None:
        return jsonify({"error": "Organization not found."}), 404

    event = Event.query.filter_by(
        id=event_id,
        organization_id=organization.id,
    ).first()

    if event is None:
        return jsonify({"error": "Event not found."}), 404

    return jsonify({"event": event_to_dict(event)}), 200


@app.route("/api/events/<int:event_id>", methods=["PUT"])
@jwt_required()
def update_event(event_id):
    organization = get_current_organization()

    if organization is None:
        return jsonify({"error": "Organization not found."}), 404

    event = Event.query.filter_by(
        id=event_id,
        organization_id=organization.id,
    ).first()

    if event is None:
        return jsonify({"error": "Event not found."}), 404

    data, error = validate_event_data(
        request.get_json(silent=True),
        existing_event=event,
    )

    if error:
        return jsonify({"error": error}), 400

    for field, value in data.items():
        setattr(event, field, value)

    db.session.commit()

    return jsonify({
        "message": "Event updated successfully",
        "event": event_to_dict(event),
    }), 200


@app.route("/api/events/<int:event_id>", methods=["DELETE"])
@jwt_required()
def delete_event(event_id):
    organization = get_current_organization()

    if organization is None:
        return jsonify({"error": "Organization not found."}), 404

    event = Event.query.filter_by(
        id=event_id,
        organization_id=organization.id,
    ).first()

    if event is None:
        return jsonify({"error": "Event not found."}), 404

    db.session.delete(event)
    db.session.commit()

    return jsonify({
        "message": "Event deleted successfully"
    }), 200


# -------------------- EVENT REGISTRATION --------------------

@app.route(
    "/api/events/<int:event_id>/registrations",
    methods=["POST"],
)
def register_for_event(event_id):
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "A JSON body is required."}), 400

    name = data.get("attendee_name")
    email = data.get("attendee_email")
    phone = data.get("attendee_phone")
    ticket_category = data.get("ticket_category", "General Admission")

    if (
        not isinstance(name, str)
        or not name.strip()
        or not isinstance(email, str)
        or not email.strip()
    ):
        return jsonify({
            "error": "Attendee name and email are required."
        }), 400

    if phone is not None and not isinstance(phone, str):
        return jsonify({"error": "Phone must be a string."}), 400

    allowed_categories = ("General Admission", "VIP")
    if ticket_category not in allowed_categories:
        return jsonify({
            "error": "Ticket category must be General Admission or VIP."
        }), 400

    email = email.strip().lower()

    if "@" not in email:
        return jsonify({"error": "Enter a valid email address."}), 400

    event = db.session.get(Event, event_id)

    if event is None:
        return jsonify({"error": "Event not found."}), 404

    if event.status != "published":
        return jsonify({
            "error": "Registration is available only for published events."
        }), 400

    registration_count = EventRegistration.query.filter_by(
        event_id=event.id,
        status="confirmed",
    ).count()

    if registration_count >= event.capacity:
        return jsonify({
            "error": "This event has reached its capacity."
        }), 409

    registration = EventRegistration(
        event_id=event.id,
        attendee_name=name.strip(),
        attendee_email=email,
        attendee_phone=phone.strip() if phone else None,
        ticket_category=ticket_category,
    )

    db.session.add(registration)

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({
            "error": "This email is already registered for this event."
        }), 409

    return jsonify({
        "message": "Registration successful",
        "registration": registration_to_dict(registration),
    }), 201


@app.route(
    "/api/events/<int:event_id>/registrations",
    methods=["GET"],
)
@jwt_required()
def get_event_registrations(event_id):
    organization = get_current_organization()

    if organization is None:
        return jsonify({"error": "Organization not found."}), 404

    event = Event.query.filter_by(
        id=event_id,
        organization_id=organization.id,
    ).first()

    if event is None:
        return jsonify({"error": "Event not found."}), 404

    registrations = EventRegistration.query.filter_by(
        event_id=event.id
    ).order_by(EventRegistration.id.desc()).all()

    return jsonify({
        "event_id": event.id,
        "registrations": [
            registration_to_dict(item)
            for item in registrations
        ],
    }), 200


# -------------------- START APPLICATION --------------------

with app.app_context():
    db.create_all()

    # db.create_all() does not add columns to existing tables.
    # Add this new nullable column safely without deleting existing registrations.
    registration_columns = {
        column["name"]
        for column in inspect(db.engine).get_columns("event_registrations")
    }
    if "ticket_category" not in registration_columns:
        with db.engine.begin() as connection:
            connection.execute(
                text(
                    "ALTER TABLE event_registrations "
                    "ADD COLUMN ticket_category VARCHAR(80)"
                )
            )


if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "0") == "1")
