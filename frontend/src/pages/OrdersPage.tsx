import { useEffect, useState } from "react";
import { api, type Order } from "../api";
import { money } from "../state";

const POLL_MS = 2000;

export default function OrdersPage() {
  const [orders, setOrders] = useState<Order[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    const load = () =>
      api
        .orders()
        .then((o) => !cancelled && (setOrders(o), setError(null)))
        .catch((e: Error) => !cancelled && setError(e.message));
    load();
    // Live status: poll so PENDING orders flip to PAID / CANCELLED without a reload.
    const timer = setInterval(load, POLL_MS);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, []);

  if (error && !orders) return <p className="error">Could not load orders: {error}</p>;
  if (!orders) return <p>Loading orders...</p>;

  return (
    <section>
      <h1>Your orders</h1>
      {orders.length === 0 && <p>No orders yet.</p>}
      {orders.map((o) => (
        <article key={o.id} className="card order">
          <header>
            <strong>Order #{o.id}</strong>
            <span className={`badge ${o.status.toLowerCase()}`}>{o.status}</span>
          </header>
          <ul>
            {o.items.map((i) => (
              <li key={i.product_id}>
                {i.quantity} x {i.product_name} @ {money(i.unit_price)}
              </li>
            ))}
          </ul>
          <p className="muted">
            {new Date(o.created_at).toLocaleString()} - total {money(o.total_amount)}
          </p>
        </article>
      ))}
    </section>
  );
}
