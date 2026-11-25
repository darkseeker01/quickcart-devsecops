import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import { cartTotal, money, useApp } from "../state";

export default function CheckoutPage() {
  const { cart, clearCart } = useApp();
  const navigate = useNavigate();
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function placeOrder() {
    setBusy(true);
    setError(null);
    try {
      await api.createOrder(cart.map((l) => ({ product_id: l.product.id, quantity: l.quantity })));
      clearCart();
      navigate("/orders");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Order failed");
    } finally {
      setBusy(false);
    }
  }

  if (cart.length === 0) return <p>Nothing to check out.</p>;

  return (
    <section className="card narrow">
      <h1>Checkout</h1>
      <ul>
        {cart.map((l) => (
          <li key={l.product.id}>
            {l.quantity} x {l.product.name} - {money(l.product.price * l.quantity)}
          </li>
        ))}
      </ul>
      <p className="total">Total: {money(cartTotal(cart))}</p>
      <p className="muted">Payment is simulated; a configurable share of payments fail on purpose.</p>
      {error && <p className="error">{error}</p>}
      <button className="primary" disabled={busy} onClick={placeOrder}>
        {busy ? "Placing order..." : "Place order"}
      </button>
    </section>
  );
}
