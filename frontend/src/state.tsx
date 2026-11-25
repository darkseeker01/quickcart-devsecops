import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api, tokenStore, type Product } from "./api";

export interface CartLine {
  product: Product;
  quantity: number;
}

interface AppState {
  token: string | null;
  login: (email: string, password: string) => Promise<void>;
  logout: () => void;
  cart: CartLine[];
  addToCart: (p: Product) => void;
  setQuantity: (productId: number, quantity: number) => void;
  clearCart: () => void;
}

const Ctx = createContext<AppState | null>(null);
const CART_KEY = "quickcart.cart";

function loadCart(): CartLine[] {
  try {
    return JSON.parse(localStorage.getItem(CART_KEY) ?? "[]");
  } catch {
    return [];
  }
}

export function AppProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(tokenStore.get());
  const [cart, setCart] = useState<CartLine[]>(loadCart);

  useEffect(() => localStorage.setItem(CART_KEY, JSON.stringify(cart)), [cart]);

  useEffect(() => {
    const onLogout = () => setToken(null);
    window.addEventListener("quickcart:logout", onLogout);
    return () => window.removeEventListener("quickcart:logout", onLogout);
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const { access_token } = await api.login(email, password);
    tokenStore.set(access_token);
    setToken(access_token);
  }, []);

  const logout = useCallback(() => {
    tokenStore.clear();
    setToken(null);
  }, []);

  const addToCart = useCallback((product: Product) => {
    setCart((lines) => {
      const existing = lines.find((l) => l.product.id === product.id);
      if (existing) {
        return lines.map((l) =>
          l.product.id === product.id ? { ...l, quantity: Math.min(l.quantity + 1, product.stock) } : l,
        );
      }
      return [...lines, { product, quantity: 1 }];
    });
  }, []);

  const setQuantity = useCallback((productId: number, quantity: number) => {
    setCart((lines) =>
      quantity <= 0
        ? lines.filter((l) => l.product.id !== productId)
        : lines.map((l) => (l.product.id === productId ? { ...l, quantity } : l)),
    );
  }, []);

  const clearCart = useCallback(() => setCart([]), []);

  const value = useMemo(
    () => ({ token, login, logout, cart, addToCart, setQuantity, clearCart }),
    [token, login, logout, cart, addToCart, setQuantity, clearCart],
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useApp(): AppState {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useApp must be used inside AppProvider");
  return ctx;
}

export function cartTotal(cart: CartLine[]): number {
  return cart.reduce((sum, l) => sum + l.product.price * l.quantity, 0);
}

export const money = (n: number) => `$${n.toFixed(2)}`;
