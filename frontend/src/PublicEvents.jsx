import { useEffect, useState } from "react";
import axios from "axios";

const API = "http://127.0.0.1:5000/api";

export default function PublicEvents({ onBack }) {
  const [events, setEvents] = useState([]);
  const [selectedEvent, setSelectedEvent] = useState(null);
  const [form, setForm] = useState({
    attendee_name: "",
    attendee_email: "",
    attendee_phone: "",
    ticket_category: "General Admission",
  });
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [confirmation, setConfirmation] = useState(null);

  useEffect(() => {
    axios
      .get(`${API}/public/events`)
      .then((response) => {
        setEvents(response.data.events || []);
      })
      .catch(() => {
        setError("Unable to load events. Please check that the backend is running.");
      })
      .finally(() => setLoading(false));
  }, []);

  async function openEvent(id) {
    setError("");
    setMessage("");

    try {
      const response = await axios.get(`${API}/public/events/${id}`);
      setSelectedEvent(response.data.event || response.data);
    } catch {
      setError("Unable to load event details. Please try again.");
    }
  }

  function handleChange(event) {
    setForm({ ...form, [event.target.name]: event.target.value });
  }

  async function handleRegister(event) {
    event.preventDefault();
    setError("");
    setMessage("");

    try {
      const response = await axios.post(
        `${API}/events/${selectedEvent.id}/registrations`,
        form
      );

      setConfirmation(response.data.registration || response.data);
      setMessage("Registration successful!");
    } catch (err) {
      setError(
        err.response?.data?.error ||
          err.response?.data?.message ||
          "Registration failed. Please try again."
      );
    }
  }

  const styles = {
    page: {
      maxWidth: "900px",
      margin: "30px auto",
      padding: "24px",
      fontFamily: "Arial, sans-serif",
      color: "#222",
    },
    button: {
      padding: "10px 16px",
      border: "none",
      borderRadius: "6px",
      cursor: "pointer",
      background: "#2563eb",
      color: "white",
      margin: "5px",
    },
    card: {
      border: "1px solid #ddd",
      borderRadius: "10px",
      padding: "18px",
      margin: "15px 0",
      background: "white",
    },
    input: {
      width: "100%",
      padding: "11px",
      margin: "7px 0 14px",
      boxSizing: "border-box",
      border: "1px solid #ccc",
      borderRadius: "5px",
    },
  };

  return (
    <main style={styles.page}>
      <button style={styles.button} onClick={onBack}>
        Back to Login
      </button>

      <h1>Discover Events</h1>
      <p>Explore upcoming events and register for free.</p>

      {loading && <p>Loading events...</p>}
      {error && <p style={{ color: "red" }}>{error}</p>}

      {confirmation ? (
        <section style={styles.card}>
          <h2>Registration Confirmed!</h2>
          <p>Your registration was completed successfully.</p>
          <p>
            <strong>Attendee:</strong>{" "}
            {confirmation.attendee_name || form.attendee_name}
          </p>
          <p>
            <strong>Email:</strong>{" "}
            {confirmation.attendee_email || form.attendee_email}
          </p>
          <p>
            <strong>Ticket Category:</strong>{" "}
            {confirmation.ticket_category || form.ticket_category}
          </p>
          {confirmation.id && (
            <p>
              <strong>Registration ID:</strong> {confirmation.id}
            </p>
          )}
          <button
            style={styles.button}
            onClick={() => {
              setConfirmation(null);
              setSelectedEvent(null);
              setForm({
                attendee_name: "",
                attendee_email: "",
                attendee_phone: "",
                ticket_category: "General Admission",
              });
              setMessage("");
              setError("");
            }}
          >
            Browse More Events
          </button>
        </section>
      ) : selectedEvent ? (
        <section style={styles.card}>
          <button
            style={styles.button}
            onClick={() => {
              setSelectedEvent(null);
              setError("");
              setMessage("");
            }}
          >
            Back to Events
          </button>

          <h2>{selectedEvent.title}</h2>
          <p>{selectedEvent.description || "No description available."}</p>
          <p>
            <strong>Location:</strong>{" "}
            {selectedEvent.location || "To be announced"}
          </p>
          <p>
            <strong>Start:</strong>{" "}
            {selectedEvent.start_date || "To be announced"}
          </p>
          <p>
            <strong>Available free tickets:</strong>{" "}
            {selectedEvent.available_tickets ?? selectedEvent.capacity ?? 0}
          </p>

          <h3>Register for this Event</h3>

          <form onSubmit={handleRegister}>
            <label>Full Name</label>
            <input
              style={styles.input}
              name="attendee_name"
              value={form.attendee_name}
              onChange={handleChange}
              required
              placeholder="Enter your full name"
            />

            <label>Email Address</label>
            <input
              style={styles.input}
              name="attendee_email"
              type="email"
              value={form.attendee_email}
              onChange={handleChange}
              required
              placeholder="Enter your email"
            />

            <label>Phone Number</label>
            <input
              style={styles.input}
              name="attendee_phone"
              value={form.attendee_phone}
              onChange={handleChange}
              required
              placeholder="Enter your phone number"
            />

            <label>Ticket Category</label>
            <select
              style={styles.input}
              name="ticket_category"
              value={form.ticket_category}
              onChange={handleChange}
              required
            >
              {(selectedEvent.ticket_categories || [
                "General Admission",
                "VIP",
              ]).map((category) => (
                <option key={category} value={category}>
                  {category} — Free
                </option>
              ))}
            </select>

            <p>Ticket price: Free</p>

            <button style={styles.button} type="submit">
              Complete Registration
            </button>
          </form>

          {message && <p style={{ color: "green" }}>{message}</p>}
        </section>
      ) : (
        events.map((item) => (
          <article style={styles.card} key={item.id}>
            <h2>{item.title}</h2>
            <p>{item.description || "No description available."}</p>
            <p>
              <strong>Location:</strong>{" "}
              {item.location || "To be announced"}
            </p>
            <p>
              <strong>Available tickets:</strong>{" "}
              {item.available_tickets ?? item.capacity ?? 0}
            </p>
            <p>
              <strong>Price:</strong> Free
            </p>
            <button
              style={styles.button}
              onClick={() => openEvent(item.id)}
            >
              View Details & Register
            </button>
          </article>
        ))
      )}

      {!loading && !error && events.length === 0 && !selectedEvent && (
        <p>No published events are available yet. Please check back later.</p>
      )}
    </main>
  );
}
