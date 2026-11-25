const env = import.meta.env;

export const API = {
  users: env.VITE_USER_API_URL ?? "/api/users",
  products: env.VITE_PRODUCT_API_URL ?? "/api/products",
  orders: env.VITE_ORDER_API_URL ?? "/api/orders",
  payments: env.VITE_PAYMENT_API_URL ?? "/api/payments",
  notifications: env.VITE_NOTIFICATION_API_URL ?? "/api/notifications",
};

export interface Product {
  id: number;
  sku: string;
  name: string;
  description: string | null;
  price: number;
  stock: number;
}

export interface ProductPage {
  items: Product[];
  total: number;
  page: number;
  size: number;
}

export interface OrderItem {
  product_id: number;
  product_name: string;
  unit_price: number;
  quantity: number;
}

export interface Order {
  id: number;
  status: "PENDING" | "PAID" | "CANCELLED";
  total_amount: number;
  items: OrderItem[];
  created_at: string;
}

export interface Notification {
  id: number;
  event_type: string;
  subject: string;
  body: string;
  recipient: string;
  created_at: string;
}

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

const TOKEN_KEY = "quickcart.token";

export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (t: string) => localStorage.setItem(TOKEN_KEY, t),
  clear: () => localStorage.removeItem(TOKEN_KEY),
};

function newCorrelationId(): string {
  return typeof crypto !== "undefined" && "randomUUID" in crypto
    ? crypto.randomUUID()
    : `${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

export async function request<T>(url: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers);
  headers.set("X-Correlation-ID", newCorrelationId());
  if (options.body) headers.set("Content-Type", "application/json");
  const token = tokenStore.get();
  if (token) headers.set("Authorization", `Bearer ${token}`);

  const res = await fetch(url, { ...options, headers });
  if (res.status === 401) {
    tokenStore.clear();
    window.dispatchEvent(new Event("quickcart:logout"));
  }
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch {
      /* non-JSON error body */
    }
    throw new ApiError(res.status, detail);
  }
  return (res.status === 204 ? undefined : await res.json()) as T;
}

export const api = {
  register: (email: string, password: string, full_name?: string) =>
    request(`${API.users}/auth/register`, {
      method: "POST",
      body: JSON.stringify({ email, password, full_name }),
    }),
  login: (email: string, password: string) =>
    request<{ access_token: string }>(`${API.users}/auth/login`, {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  me: () => request<{ id: number; email: string; role: string }>(`${API.users}/users/me`),
  products: (page: number, size = 12) => request<ProductPage>(`${API.products}/products?page=${page}&size=${size}`),
  createOrder: (items: { product_id: number; quantity: number }[]) =>
    request<Order>(`${API.orders}/orders`, { method: "POST", body: JSON.stringify({ items }) }),
  orders: () => request<Order[]>(`${API.orders}/orders`),
  notifications: () => request<Notification[]>(`${API.notifications}/notifications`),
};
