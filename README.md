# Event Management & Registration Platform

A full-stack web application that allows organizations to create and manage events while enabling attendees to browse published events and register for available tickets.

## Features

### Organization
- Register and log in securely.
- Manage organization details.
- Create, view, update, and delete events.
- Publish events for public registration.
- View attendee registrations for events.
- Access protected API endpoints using JWT authentication.

### Attendee
- Browse publicly available published events.
- View event details, location, and ticket availability.
- Register for an event by entering name, email, and phone number.
- Select a ticket category: General Admission or VIP.
- Receive validation when tickets are unavailable or an email is already registered for the event.

## Technology Stack

**Frontend**
- React
- Vite
- Axios
- CSS

**Backend**
- Python
- Flask
- Flask-SQLAlchemy
- Flask-JWT-Extended
- Flask-CORS

**Database**
- PostgreSQL

**Tools**
- Git and GitHub
- VS Code
- Postman

## Project Structure

```text
event-platform/
├── backend/
│   ├── app.py
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── App.jsx
│   │   ├── PublicEvents.jsx
│   │   ├── App.css
│   │   └── index.css
│   ├── package.json
│   └── vite.config.js
├── package.json
├── package-lock.json
└── README.md
```

## Prerequisites

- Python 3.10 or later
- Node.js and npm
- PostgreSQL
- Git

## Setup Instructions

### 1. Clone the repository

```bash
git clone https://github.com/CodeSculptorShyam/event-management-platform.git
cd event-management-platform
```

### 2. Configure the backend

Open a terminal in the project root and create a virtual environment:

```bash
python -m venv .venv
```

Activate it on Windows:

```powershell
.\.venv\Scripts\Activate.ps1
```

Install the backend dependencies:

```bash
pip install -r backend/requirements.txt
```

Configure the environment variables required by the Flask application in `backend/.env`, including the PostgreSQL database connection URL and a secure JWT secret. Use `backend/.env.example` as a reference if available. Never commit real credentials.

Ensure PostgreSQL is running and the configured database exists.

Start the backend:

```bash
python backend/app.py
```

The API is expected to run at `http://127.0.0.1:5000`.

### 3. Configure the frontend

Open a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open the local URL displayed by Vite, typically `http://localhost:5173`.

### 4. Verify the application

Check the backend health endpoint:

```text
GET http://127.0.0.1:5000/api/health
```

Then open the frontend, register or log in as an organization, create and publish an event, and use **Browse Public Events** to test attendee registration.

## API Overview

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Check backend health |
| POST | `/api/auth/register` | Register an organization |
| POST | `/api/auth/login` | Log in |
| GET | `/api/auth/me` | Get the authenticated organization |
| GET | `/api/events` | List organization events |
| POST | `/api/events` | Create an event |
| GET | `/api/events/<id>` | View event details |
| PUT | `/api/events/<id>` | Update an event |
| DELETE | `/api/events/<id>` | Delete an event |
| GET | `/api/public/events` | Browse published events |
| GET | `/api/public/events/<id>` | View a public event |
| POST | `/api/events/<id>/registrations` | Register an attendee |
| GET | `/api/events/<id>/registrations` | View event attendees |

Organization management endpoints require authentication where applicable. Public event browsing and attendee registration are available without organization login.

## Database Design

The application uses three main entities:

- **Organization:** Stores organization account and profile information.
- **Event:** Stores event details, dates, location, capacity, publication status, and organization ownership.
- **EventRegistration:** Stores attendee contact details, ticket category, registration status, and event association.

The database enforces unique attendee email registration per event.

## Security and Validation

- Passwords are stored as password hashes.
- JWT authentication protects organization-specific operations.
- Event ownership is checked for protected operations.
- Published-event status, capacity, required attendee fields, ticket categories, and duplicate registrations are validated.
- Environment secrets should be kept out of version control.

## Future Improvements

- Automated tests for API endpoints.
- Event search and filtering.
- Email confirmation and downloadable tickets.
- Deployment with a hosted database and frontend.

## Repository

GitHub: https://github.com/CodeSculptorShyam/event-management-platform

**Author:** Shyam Sundar Singh