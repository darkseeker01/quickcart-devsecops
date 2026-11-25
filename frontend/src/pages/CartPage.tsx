import { Link } from "react-router-dom";
import { cartTotal, money, useApp } from "../state";

export default function CartPage() {
  const { cart, setQuantity } = useApp();

  if (cart.length === 0) {
    return (
      <section>
        <h1>Cart</h1>
        <p>
          Your cart is empty. <Link to="/products">Browse products</Link>.
        </p>
      </section>
    );
  }

  return (
    <section>
      <h1>Cart</h1>
      <table>
        <thead>
          <tr>
            <th>Product</th>
            <th>Price</th>
            <th>Quantity</th>
            <th>Subtotal</th>
          </tr>
        </thead>
        <tbody>
          {cart.map(({ product, quantity }) => (
            <tr key={product.id}>
              <td>{product.name}</td>
              <td>{money(product.price)}</td>
              <td>
                <input
                  type="number"
                  min={0}
                  max={product.stock}
                  value={quantity}
                  onChange={(e) => setQuantity(product.id, Number(e.target.value))}
                />
              </td>
              <td>{money(product.price * quantity)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="total">Total: {money(cartTotal(cart))}</p>
      <Link className="button primary" to="/checkout">
        Proceed to checkout
      </Link>
    </section>
  );
}
