import { useEffect, useState } from "react";
import { api, type ProductPage } from "../api";
import { money, useApp } from "../state";

export default function ProductsPage() {
  const { addToCart } = useApp();
  const [page, setPage] = useState(1);
  const [data, setData] = useState<ProductPage | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .products(page)
      .then(setData)
      .catch((e: Error) => setError(e.message));
  }, [page]);

  if (error) return <p className="error">Could not load products: {error}</p>;
  if (!data) return <p>Loading products...</p>;

  const pages = Math.max(1, Math.ceil(data.total / data.size));

  return (
    <section>
      <h1>Products</h1>
      {data.items.length === 0 && <p>No products yet. Run `make seed`.</p>}
      <div className="grid">
        {data.items.map((p) => (
          <article key={p.id} className="card">
            <h3>{p.name}</h3>
            <p className="muted">{p.description}</p>
            <p className="price">{money(p.price)}</p>
            <p className="muted">{p.stock > 0 ? `${p.stock} in stock` : "Out of stock"}</p>
            <button className="primary" disabled={p.stock === 0} onClick={() => addToCart(p)}>
              Add to cart
            </button>
          </article>
        ))}
      </div>
      <div className="pager">
        <button disabled={page <= 1} onClick={() => setPage(page - 1)}>
          Previous
        </button>
        <span>
          Page {page} of {pages}
        </span>
        <button disabled={page >= pages} onClick={() => setPage(page + 1)}>
          Next
        </button>
      </div>
    </section>
  );
}
