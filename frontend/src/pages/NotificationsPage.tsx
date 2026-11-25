import { useEffect, useState } from "react";
import { api, type Notification } from "../api";

export default function NotificationsPage() {
  const [items, setItems] = useState<Notification[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    const load = () =>
      api
        .notifications()
        .then((n) => !cancelled && setItems(n))
        .catch((e: Error) => !cancelled && setError(e.message));
    load();
    const timer = setInterval(load, 5000);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, []);

  if (error && !items) return <p className="error">Could not load notifications: {error}</p>;
  if (!items) return <p>Loading notifications...</p>;

  return (
    <section>
      <h1>Notifications</h1>
      {items.length === 0 && <p>No notifications yet.</p>}
      {items.map((n) => (
        <article key={n.id} className="card">
          <strong>{n.subject}</strong>
          <p>{n.body}</p>
          <p className="muted">
            {n.event_type} - emailed to {n.recipient} - {new Date(n.created_at).toLocaleString()}
          </p>
        </article>
      ))}
    </section>
  );
}
