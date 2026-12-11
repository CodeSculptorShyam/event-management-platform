import PublicEvents from "./PublicEvents";
import { useEffect, useState } from "react";
import axios from "axios";
import "./App.css";

const API_URL = "http://127.0.0.1:5000/api";

const emptyAuthForm = {
  name: "",
  email: "",
  phone: "",
  password: "",
};

const emptyEventForm = {
  title: "",
  description: "",
  location: "",
  start_date: "",
  end_date: "",
  capacity: "100",
  status: "draft",
};

function App() {
  
  const [isRegister, setIsRegister] = useState(false);
  const [showPublicEvents, setShowPublicEvents] = useState(false);

  const [organization, setOrganization] = useState(() => {
    try {
      return JSON.parse(localStorage.getItem("organization")) || null;
    } catch {
      return null;
    }
  });

  const [formData, setFormData] = useState(emptyAuthForm);
  const [eventForm, setEventForm] = useState(emptyEventForm);

  const [events, setEvents] = useState([]);
  const [registrations, setRegistrations] = useState([]);
  const [selectedEventId, setSelectedEventId] = useState(null);

  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const [loading, setLoading] = useState(false);
  const [eventsLoading, setEventsLoading] = useState(false);
  const [registrationsLoading, setRegistrationsLoading] =
    useState(false);

  function getAuthHeaders() {
    return {
      Authorization: `Bearer ${localStorage.getItem("access_token")}`,
    };
  }

  // Load events belonging to the logged-in organization
  async function loadEvents() {
    setEventsLoading(true);
    setError("");

    try {
      const response = await axios.get(`${API_URL}/events`, {
        headers: getAuthHeaders(),
      });

      const data = response.data;

      setEvents(Array.isArray(data) ? data : data.events || []);
    } catch (err) {
      setError(
        err.response?.data?.error ||
          err.response?.data?.message ||
          "Could not load events. Please sign in again if your session expired."
      );
    } finally {
      setEventsLoading(false);
    }
  }

  // Load attendee registrations for a selected event
  async function loadRegistrations(eventId) {
    setSelectedEventId(eventId);
    setRegistrations([]);
    setRegistrationsLoading(true);
    setError("");
    setMessage("");

    try {
      const response = await axios.get(
        `${API_URL}/events/${eventId}/registrations`,
        {
          headers: getAuthHeaders(),
        }
      );

      const data = response.data;

      setRegistrations(
        Array.isArray(data) ? data : data.registrations || []
      );
    } catch (err) {
      setError(
        err.response?.data?.error ||
          err.response?.data?.message ||
          "Could not load attendee registrations."
      );
    } finally {
      setRegistrationsLoading(false);
    }
  }

  useEffect(() => {
    if (organization && localStorage.getItem("access_token")) {
      loadEvents();
    }
  }, [organization]);

  // Handle login and organization registration form changes
  function handleChange(event) {
    setFormData({
      ...formData,
      [event.target.name]: event.target.value,
    });
  }

  // Handle event form changes
  function handleEventChange(event) {
    setEventForm({
      ...eventForm,
      [event.target.name]: event.target.value,
    });
  }

  // Register an organization or log in
  async function handleSubmit(event) {
    event.preventDefault();

    setMessage("");
    setError("");
    setLoading(true);

    try {
      const endpoint = isRegister
        ? `${API_URL}/auth/register`
        : `${API_URL}/auth/login`;

      const payload = isRegister
        ? formData
        : {
            email: formData.email,
            password: formData.password,
          };

      const response = await axios.post(endpoint, payload);

      if (isRegister) {
        setMessage(
          "Organization registered successfully. You can now log in."
        );
        setIsRegister(false);
        setFormData(emptyAuthForm);
      } else {
        localStorage.setItem(
          "access_token",
          response.data.access_token
        );

        localStorage.setItem(
          "organization",
          JSON.stringify(response.data.organization)
        );

        setOrganization(response.data.organization);
        setFormData(emptyAuthForm);
      }
    } catch (err) {
      setError(
        err.response?.data?.error ||
          err.response?.data?.message ||
          "Unable to connect to the server. Check that Flask is running."
      );
    } finally {
      setLoading(false);
    }
  }

  // Create a new event
  async function handleCreateEvent(event) {
    event.preventDefault();

    setMessage("");
    setError("");

    if (
      new Date(eventForm.end_date) <=
      new Date(eventForm.start_date)
    ) {
      setError(
        "The event end date and time must be after the start date."
      );
      return;
    }

    setLoading(true);

    try {
      const payload = {
        ...eventForm,
        start_date: new Date(eventForm.start_date).toISOString(),
        end_date: new Date(eventForm.end_date).toISOString(),
        capacity: Number(eventForm.capacity),
      };

      await axios.post(`${API_URL}/events`, payload, {
        headers: getAuthHeaders(),
      });

      setMessage("Event created successfully!");
      setEventForm(emptyEventForm);

      await loadEvents();
    } catch (err) {
      setError(
        err.response?.data?.error ||
          err.response?.data?.message ||
          "Could not create the event."
      );
    } finally {
      setLoading(false);
    }
  }

  // Delete an event
  async function handleDeleteEvent(eventId) {
    const confirmed = window.confirm(
      "Are you sure you want to delete this event?"
    );

    if (!confirmed) {
      return;
    }

    setMessage("");
    setError("");

    try {
      await axios.delete(`${API_URL}/events/${eventId}`, {
        headers: getAuthHeaders(),
      });

      if (selectedEventId === eventId) {
        setSelectedEventId(null);
        setRegistrations([]);
      }

      setMessage("Event deleted successfully.");
      await loadEvents();
    } catch (err) {
      setError(
        err.response?.data?.error ||
          err.response?.data?.message ||
          "Could not delete the event."
      );
    }
  }

  // Publish an event or move it back to draft
  async function handleStatusChange(eventItem, newStatus) {
    setMessage("");
    setError("");

    try {
      await axios.put(
        `${API_URL}/events/${eventItem.id}`,
        { status: newStatus },
        { headers: getAuthHeaders() }
      );

      setMessage(`Event status updated to ${newStatus}.`);
      await loadEvents();
    } catch (err) {
      setError(
        err.response?.data?.error ||
          err.response?.data?.message ||
          "Could not update the event status."
      );
    }
  }

  // Close the attendee registrations panel
  function closeRegistrations() {
    setSelectedEventId(null);
    setRegistrations([]);
    setError("");
  }

  // Log out
  function handleLogout() {
    localStorage.removeItem("access_token");
    localStorage.removeItem("organization");

    setOrganization(null);
    setEvents([]);
    setRegistrations([]);
    setSelectedEventId(null);
    setFormData(emptyAuthForm);
    setEventForm(emptyEventForm);
    setMessage("");
    setError("");
  }

  // Dashboard shown after successful login
  // Public attendee event browsing and registration page
if (showPublicEvents) {
  return (
    <PublicEvents
      onBack={() => setShowPublicEvents(false)}
    />
  );
}

// Dashboard shown after successful login
if (organization) {
    return (
      <main className="page">
        <section className="dashboard-card">
          <header className="dashboard-header">
            <div className="brand">
              <div className="brand-icon">E</div>
              <span>EventFlow</span>
            </div>

            <button
              type="button"
              className="logout-button"
              onClick={handleLogout}
            >
              Log out
            </button>
          </header>

          <h1>Welcome, {organization.name}!</h1>

          <p className="subtitle">
            Create events and manage your organization's events here.
          </p>

          {message && (
            <div className="success-message">{message}</div>
          )}

          {error && (
            <div className="error-message">{error}</div>
          )}

          {/* Create Event */}
          <section className="dashboard-panel">
            <h2>Create a New Event</h2>

            <form
              className="event-form"
              onSubmit={handleCreateEvent}
            >
              <label htmlFor="event-title">Event title</label>
              <input
                id="event-title"
                name="title"
                value={eventForm.title}
                onChange={handleEventChange}
                placeholder="e.g. Developer Meetup"
                required
              />

              <label htmlFor="event-description">
                Description
              </label>
              <textarea
                id="event-description"
                name="description"
                value={eventForm.description}
                onChange={handleEventChange}
                placeholder="Describe your event"
                rows="3"
              />

              <label htmlFor="event-location">Location</label>
              <input
                id="event-location"
                name="location"
                value={eventForm.location}
                onChange={handleEventChange}
                placeholder="e.g. Bengaluru"
                required
              />

              <div className="event-form-grid">
                <div>
                  <label htmlFor="event-start">
                    Start date and time
                  </label>
                  <input
                    id="event-start"
                    type="datetime-local"
                    name="start_date"
                    value={eventForm.start_date}
                    onChange={handleEventChange}
                    required
                  />
                </div>

                <div>
                  <label htmlFor="event-end">
                    End date and time
                  </label>
                  <input
                    id="event-end"
                    type="datetime-local"
                    name="end_date"
                    value={eventForm.end_date}
                    onChange={handleEventChange}
                    required
                  />
                </div>
              </div>

              <div className="event-form-grid">
                <div>
                  <label htmlFor="event-capacity">
                    Attendee capacity
                  </label>
                  <input
                    id="event-capacity"
                    type="number"
                    name="capacity"
                    value={eventForm.capacity}
                    onChange={handleEventChange}
                    min="1"
                    required
                  />
                </div>

                <div>
                  <label htmlFor="event-status">Status</label>
                  <select
                    id="event-status"
                    name="status"
                    value={eventForm.status}
                    onChange={handleEventChange}
                  >
                    <option value="draft">Draft</option>
                    <option value="published">Published</option>
                  </select>
                </div>
              </div>

              <button type="submit" disabled={loading}>
                {loading ? "Please wait..." : "Create Event"}
              </button>
            </form>
          </section>

          {/* Event List */}
          <section className="dashboard-panel">
            <div className="events-heading">
              <h2>Your Events</h2>

              <button
                type="button"
                className="refresh-button"
                onClick={loadEvents}
                disabled={eventsLoading}
              >
                {eventsLoading ? "Loading..." : "Refresh"}
              </button>
            </div>

            {eventsLoading ? (
              <p>Loading events...</p>
            ) : events.length === 0 ? (
              <p>
                No events found yet. Create your first event above.
              </p>
            ) : (
              <div className="event-list">
                {events.map((item) => (
                  <article
                    className="event-item"
                    key={item.id}
                  >
                    <div className="event-item-heading">
                      <h3>{item.title}</h3>

                      <span
                        className={`status status-${item.status}`}
                      >
                        {item.status}
                      </span>
                    </div>

                    <p>
                      {item.description ||
                        "No description provided."}
                    </p>

                    <p>
                      <strong>Location:</strong> {item.location}
                    </p>

                    <p>
                      <strong>Start:</strong>{" "}
                      {item.start_date
                        ? new Date(
                            item.start_date
                          ).toLocaleString()
                        : "Not specified"}
                    </p>

                    <p>
                      <strong>End:</strong>{" "}
                      {item.end_date
                        ? new Date(
                            item.end_date
                          ).toLocaleString()
                        : "Not specified"}
                    </p>

                    <p>
                      <strong>Capacity:</strong> {item.capacity}
                    </p>

                    <div className="event-actions">
                      <button
                        type="button"
                        className="refresh-button"
                        onClick={() => loadRegistrations(item.id)}
                      >
                        View Attendees
                      </button>

                      {item.status === "draft" ? (
                        <button
                          type="button"
                          className="publish-button"
                          onClick={() =>
                            handleStatusChange(item, "published")
                          }
                        >
                          Publish
                        </button>
                      ) : (
                        <button
                          type="button"
                          className="refresh-button"
                          onClick={() =>
                            handleStatusChange(item, "draft")
                          }
                        >
                          Move to Draft
                        </button>
                      )}

                      <button
                        type="button"
                        className="delete-button"
                        onClick={() => handleDeleteEvent(item.id)}
                      >
                        Delete
                      </button>
                    </div>
                  </article>
                ))}
              </div>
            )}
          </section>

          {/* Attendee Registrations */}
          {selectedEventId !== null && (
            <section className="dashboard-panel">
              <div className="events-heading">
                <h2>Attendee Registrations</h2>

                <button
                  type="button"
                  className="refresh-button"
                  onClick={closeRegistrations}
                >
                  Close
                </button>
              </div>

              {registrationsLoading ? (
                <p>Loading registrations...</p>
              ) : registrations.length === 0 ? (
                <p>
                  No attendees have registered for this event yet.
                </p>
              ) : (
                <div className="event-list">
                  {registrations.map((registration, index) => (
                    <article
                      className="event-item"
                      key={
                        registration.id ||
                        registration.attendee_email ||
                        index
                      }
                    >
                      <h3>
                        {registration.attendee_name ||
                          registration.name ||
                          "Unnamed attendee"}
                      </h3>

                      <p>
                        <strong>Email:</strong>{" "}
                        {registration.attendee_email ||
                          registration.email ||
                          "Not provided"}
                      </p>

                      <p>
                        <strong>Phone:</strong>{" "}
                        {registration.attendee_phone ||
                          registration.phone ||
                          "Not provided"}
                      </p>

                      <p>
                        <strong>Status:</strong>{" "}
                        {registration.status || "confirmed"}
                      </p>

                      {registration.registered_at && (
                        <p>
                          <strong>Registered:</strong>{" "}
                          {new Date(
                            registration.registered_at
                          ).toLocaleString()}
                        </p>
                      )}
                    </article>
                  ))}
                </div>
              )}
            </section>
          )}

          {/* Organization Details */}
          <section className="dashboard-panel">
            <h2>Organization Details</h2>

            <p>
              <strong>Name:</strong> {organization.name}
            </p>

            <p>
              <strong>Email:</strong> {organization.email}
            </p>
          </section>
        </section>
      </main>
    );
  }

  // Login and organization registration screen
  return (
    <main className="page">
      <section className="auth-card">
        <div className="brand">
          <div className="brand-icon">E</div>
          <span>EventFlow</span>
        </div>

        <h1>
          {isRegister
            ? "Create your organization"
            : "Welcome back"}
        </h1>

        <p className="subtitle">
          {isRegister
            ? "Set up your organization to manage events."
            : "Sign in to manage your events and registrations."}
        </p>

        {message && (
          <div className="success-message">{message}</div>
        )}

        {error && (
          <div className="error-message">{error}</div>
        )}

        <form onSubmit={handleSubmit}>
          {isRegister && (
            <>
              <label htmlFor="name">Organization name</label>
              <input
                id="name"
                name="name"
                value={formData.name}
                onChange={handleChange}
                placeholder="Your organization name"
                required
              />

              <label htmlFor="phone">Phone number</label>
              <input
                id="phone"
                name="phone"
                value={formData.phone}
                onChange={handleChange}
                placeholder="Your phone number"
                required
              />
            </>
          )}

          <label htmlFor="email">Email address</label>
          <input
            id="email"
            name="email"
            type="email"
            value={formData.email}
            onChange={handleChange}
            placeholder="you@example.com"
            required
          />

          <label htmlFor="password">Password</label>
          <input
            id="password"
            name="password"
            type="password"
            value={formData.password}
            onChange={handleChange}
            placeholder="Enter your password"
            minLength={8}
            required
          />

          <button type="submit" disabled={loading}>
            {loading
              ? "Please wait..."
              : isRegister
                ? "Create account"
                : "Sign in"}
          </button>
        </form>
        <button
  type="button"
  className="refresh-button"
  onClick={() => {
    setShowPublicEvents(true);
    setMessage("");
    setError("");
  }}
>
  Browse Public Events
</button>

        <p className="switch-mode">
          {isRegister
            ? "Already have an account?"
            : "New to EventFlow?"}{" "}

          <button
            type="button"
            className="text-button"
            onClick={() => {
              setIsRegister(!isRegister);
              setMessage("");
              setError("");
            }}
          >
            {isRegister ? "Sign in" : "Create an account"}
          </button>
        </p>
      </section>
    </main>
  );
}

export default App;
