import { useCallback, useEffect, useRef, useState } from "react";
import type { FormEvent, ReactNode } from "react";
import {
  Activity,
  ArrowDownLeft,
  ArrowRight,
  ArrowUpRight,
  Boxes,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  CircleAlert,
  Clock3,
  FileText,
  FlaskConical,
  LayoutDashboard,
  LogOut,
  Menu,
  Package,
  Plus,
  RefreshCw,
  Search,
  ShieldCheck,
  ShoppingBag,
  Trash2,
  Truck,
  Users,
  Workflow,
  X,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import {
  api,
  ApiError,
  clearSession,
  getSession,
  localDate,
  makeRequestIdentity,
  money,
  saveSession,
} from "./api";
import type {
  Customer,
  Job,
  Order,
  Product,
  User,
  View,
  Workspace,
} from "./types";

const navigation: { id: View; label: string; icon: LucideIcon }[] = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "orders", label: "Orders", icon: ShoppingBag },
  { id: "inventory", label: "Inventory", icon: Boxes },
  { id: "customers", label: "Customers", icon: Users },
  { id: "integrations", label: "Integrations", icon: Workflow },
  { id: "activity", label: "Activity log", icon: Activity },
];
const labels: Record<string, string> = {
  pending: "Queued",
  processing: "Processing",
  retrying: "Retry scheduled",
  succeeded: "Synced",
  failed: "Needs attention",
  confirmed: "Confirmed",
  invoiced: "Invoiced",
  fulfilled: "Fulfilled",
};
const actionLabel = (value: string) => value.replace(/[._]/g, " ");
const initials = (name: string) =>
  name
    .split(" ")
    .slice(0, 2)
    .map((x) => x[0])
    .join("")
    .toUpperCase();
const matches = (query: string, ...values: string[]) =>
  values.join(" ").toLowerCase().includes(query.toLowerCase());
const errorMessage = (error: unknown) =>
  error instanceof Error ? error.message : "Something went wrong.";

function Badge({ status }: { status: string }) {
  return (
    <span className={"badge " + status}>
      <span />
      {labels[status] || status}
    </span>
  );
}

function Empty({ title, text }: { title: string; text: string }) {
  return (
    <div className="empty">
      <Package size={30} />
      <h3>{title}</h3>
      <p>{text}</p>
    </div>
  );
}

function Modal({
  title,
  subtitle,
  children,
  onClose,
}: {
  title: string;
  subtitle: string;
  children: ReactNode;
  onClose: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const el = dialog.current;
    el?.showModal();
    return () => {
      el?.close();
    };
  }, []);
  return (
    <dialog
      ref={dialog}
      className="modal"
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
      aria-labelledby="modal-title"
    >
      <div className="modal-head">
        <div>
          <p className="eyebrow">RELAY WORKSPACE</p>
          <h2 id="modal-title">{title}</h2>
          <p>{subtitle}</p>
        </div>
        <button
          className="icon-button"
          onClick={onClose}
          aria-label="Close dialog"
        >
          <X size={20} />
        </button>
      </div>
      {children}
    </dialog>
  );
}

function Login({
  onLogin,
  demo,
}: {
  onLogin: (user: { user: User; access_token: string }) => void;
  demo: boolean;
}) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      onLogin(
        await api("/auth/login", {
          method: "POST",
          body: JSON.stringify({ email, password }),
        }),
      );
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="login-page">
      <section className="login-story">
        <div className="brand">
          <span className="brand-mark">
            <Workflow size={25} />
          </span>
          relay<span className="brand-dot">.</span>
        </div>
        <div className="login-copy">
          <span className="label-pill">
            <span /> ONE CONNECTED WORKSPACE
          </span>
          <h1>
            Less chasing.
            <br />
            More moving
            <br />
            <em>forward.</em>
          </h1>
          <p>
            Your orders, inventory and billing.
            <br />
            Finally working together.
          </p>
          <div className="login-flow">
            <span>
              <ShoppingBag size={20} />
              Order
            </span>
            <ArrowRight size={18} />
            <span>
              <Boxes size={20} />
              Reserve
            </span>
            <ArrowRight size={18} />
            <span>
              <FileText size={20} />
              Invoice
            </span>
          </div>
        </div>
        <p className="login-foot">Built for the work behind the business.</p>
      </section>
      <section className="login-form-wrap">
        <form onSubmit={submit} className="login-form">
          <p className="eyebrow">WELCOME TO RELAY</p>
          <h2>Everything in order.</h2>
          <p>Sign in to your operations workspace.</p>
          <label>
            Email address
            <input
              type="email"
              autoComplete="username"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@company.com"
            />
          </label>
          <label>
            Password
            <input
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Your password"
            />
          </label>
          {error && (
            <p className="form-error" role="alert">
              {error}
            </p>
          )}
          <button className="button primary wide" disabled={busy}>
            {busy ? "Signing in…" : "Sign in to workspace"}
            <ArrowRight size={18} />
          </button>
          {demo && (
            <div className="demo-accounts">
              <span>EXPLORE THE LOCAL DEMO</span>
              <div>
                <button
                  type="button"
                  className="button secondary"
                  onClick={() => {
                    setEmail("admin@relay.example");
                    setPassword("DemoAdmin123!");
                  }}
                >
                  Use admin demo
                </button>
                <button
                  type="button"
                  className="button secondary"
                  onClick={() => {
                    setEmail("staff@relay.example");
                    setPassword("DemoStaff123!");
                  }}
                >
                  Use staff demo
                </button>
              </div>
              <small>Demo accounts work after running the seed command.</small>
            </div>
          )}
          <p className="login-security">
            <ShieldCheck size={15} />
            Role-based access · Protected workspace
          </p>
        </form>
      </section>
    </main>
  );
}

function OrderForm({
  products,
  customers,
  onSave,
}: {
  products: Product[];
  customers: Customer[];
  onSave: (payload: unknown, key: string) => Promise<void>;
}) {
  const [customer, setCustomer] = useState("");
  const [lines, setLines] = useState([{ product_id: "", quantity: 1 }]);
  const [notes, setNotes] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const request = useRef({ signature: "", key: "" });
  const total = lines.reduce(
    (sum, line) =>
      sum +
      (products.find((p) => p.id === line.product_id)?.unit_price_paise || 0) *
        line.quantity,
    0,
  );
  async function submit(e: FormEvent) {
    e.preventDefault();
    setError("");
    setBusy(true);
    const payload = { customer_id: customer, items: lines, notes };
    const signature = makeRequestIdentity(payload);
    if (request.current.signature !== signature)
      request.current = { signature, key: crypto.randomUUID() };
    try {
      await onSave(payload, request.current.key);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }
  return (
    <form className="modal-body" onSubmit={submit}>
      {!customers.length || !products.length ? (
        <p className="notice">
          Add a customer and a product before creating an order.
        </p>
      ) : null}
      <label>
        Customer
        <select
          required
          value={customer}
          onChange={(e) => setCustomer(e.target.value)}
        >
          <option value="">Choose a customer</option>
          {customers.map((x) => (
            <option key={x.id} value={x.id}>
              {x.company} · {x.name}
            </option>
          ))}
        </select>
      </label>
      <div className="line-heading">
        <label>Order items</label>
        <span>Available stock is checked on confirmation</span>
      </div>
      {lines.map((line, i) => {
        const product = products.find((p) => p.id === line.product_id);
        return (
          <div className="order-line" key={i}>
            <div>
              <select
                aria-label={"Product " + (i + 1)}
                required
                value={line.product_id}
                onChange={(e) =>
                  setLines(
                    lines.map((x, index) =>
                      index === i ? { ...x, product_id: e.target.value } : x,
                    ),
                  )
                }
              >
                <option value="">Choose a product</option>
                {products
                  .filter(
                    (p) =>
                      p.id === line.product_id ||
                      !lines.some((x) => x.product_id === p.id),
                  )
                  .map((p) => (
                    <option key={p.id} value={p.id} disabled={p.available < 1}>
                      {p.name} · {p.available} available
                    </option>
                  ))}
              </select>
              <small>
                {product
                  ? money(product.unit_price_paise) + " / unit"
                  : "Select an item from inventory"}
              </small>
            </div>
            <input
              aria-label={"Quantity " + (i + 1)}
              type="number"
              required
              min={1}
              max={Math.min(10000, product?.available ?? 10000)}
              value={line.quantity}
              onChange={(e) =>
                setLines(
                  lines.map((x, index) =>
                    index === i
                      ? { ...x, quantity: Number(e.target.value) }
                      : x,
                  ),
                )
              }
            />
            <button
              className="icon-button"
              type="button"
              disabled={lines.length === 1}
              aria-label={"Remove item " + (i + 1)}
              onClick={() => setLines(lines.filter((_, index) => index !== i))}
            >
              <Trash2 size={17} />
            </button>
          </div>
        );
      })}
      <button
        type="button"
        className="text-button"
        disabled={lines.length >= products.length || lines.length >= 50}
        onClick={() => setLines([...lines, { product_id: "", quantity: 1 }])}
      >
        <Plus size={16} />
        Add another item
      </button>
      <label>
        Order notes <span className="optional">optional</span>
        <textarea
          maxLength={500}
          rows={2}
          value={notes}
          onChange={(e) => setNotes(e.target.value)}
          placeholder="Delivery instructions or an internal reference"
        />
      </label>
      <div className="order-total">
        <div>
          <small>ORDER TOTAL</small>
          <strong>{money(total)}</strong>
        </div>
        <span>
          Stock reserved on confirmation.
          <br />
          Invoice queued automatically.
        </span>
      </div>
      {error && (
        <p className="form-error" role="alert">
          {error}
        </p>
      )}
      <button
        className="button primary wide"
        disabled={busy || !customers.length || !products.length}
      >
        {busy ? "Confirming…" : "Confirm order"}
        <ArrowRight size={17} />
      </button>
    </form>
  );
}

function CustomerForm({
  onSave,
}: {
  onSave: (data: unknown) => Promise<void>;
}) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    setBusy(true);
    setError("");
    try {
      await onSave(Object.fromEntries(form));
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }
  return (
    <form className="modal-body" onSubmit={submit}>
      <label>
        Company
        <input
          name="company"
          required
          minLength={2}
          maxLength={120}
          placeholder="Company name"
        />
      </label>
      <label>
        Contact name
        <input
          name="name"
          required
          minLength={2}
          maxLength={120}
          placeholder="Full name"
        />
      </label>
      <label>
        Email address
        <input
          name="email"
          type="email"
          required
          maxLength={200}
          placeholder="contact@company.com"
        />
      </label>
      {error && (
        <p className="form-error" role="alert">
          {error}
        </p>
      )}
      <button className="button primary wide" disabled={busy}>
        {busy ? "Saving…" : "Add customer"}
        <Plus size={16} />
      </button>
    </form>
  );
}

function ProductForm({ onSave }: { onSave: (data: unknown) => Promise<void> }) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const data = Object.fromEntries(new FormData(e.currentTarget));
    setBusy(true);
    setError("");
    try {
      await onSave({
        ...data,
        unit_price_paise: Math.round(Number(data.price) * 100),
        price: undefined,
        stock_on_hand: Number(data.stock_on_hand),
        reorder_point: Number(data.reorder_point),
      });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }
  return (
    <form className="modal-body" onSubmit={submit}>
      <div className="form-grid">
        <label>
          SKU
          <input
            name="sku"
            required
            minLength={2}
            maxLength={40}
            pattern="[A-Za-z0-9_-]+"
            placeholder="KEY-007"
          />
        </label>
        <label>
          Category
          <input
            name="category"
            required
            minLength={2}
            maxLength={60}
            placeholder="Accessories"
          />
        </label>
      </div>
      <label>
        Product name
        <input
          name="name"
          required
          minLength={2}
          maxLength={120}
          placeholder="Product name"
        />
      </label>
      <div className="form-grid">
        <label>
          Unit price (₹)
          <input
            name="price"
            type="number"
            required
            min={0.01}
            max={1000000}
            step={0.01}
            placeholder="1499"
          />
        </label>
        <label>
          Initial stock
          <input
            name="stock_on_hand"
            type="number"
            required
            min={0}
            max={1000000}
            defaultValue={0}
          />
        </label>
      </div>
      <label>
        Low-stock threshold
        <input
          name="reorder_point"
          type="number"
          required
          min={0}
          max={1000000}
          defaultValue={10}
        />
      </label>
      {error && (
        <p className="form-error" role="alert">
          {error}
        </p>
      )}
      <button className="button primary wide" disabled={busy}>
        {busy ? "Saving…" : "Add product"}
        <Plus size={16} />
      </button>
    </form>
  );
}

function StockForm({
  product,
  onSave,
}: {
  product: Product;
  onSave: (data: unknown) => Promise<void>;
}) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const data = Object.fromEntries(new FormData(e.currentTarget));
    setBusy(true);
    setError("");
    try {
      await onSave({ delta: Number(data.delta), reason: data.reason });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }
  return (
    <form className="modal-body" onSubmit={submit}>
      <div className="stock-summary">
        <span>
          On hand<strong>{product.stock_on_hand}</strong>
        </span>
        <span>
          Reserved<strong>{product.stock_reserved}</strong>
        </span>
        <span>
          Available<strong>{product.available}</strong>
        </span>
      </div>
      <label>
        Quantity adjustment
        <input
          name="delta"
          required
          type="number"
          min={-1000000}
          max={1000000}
          placeholder="e.g. 20 or -5"
        />
      </label>
      <p className="field-help">
        Positive adds stock. Negative removes only unreserved stock.
      </p>
      <label>
        Reason
        <input
          name="reason"
          required
          minLength={3}
          maxLength={200}
          placeholder="Supplier delivery, damaged units…"
        />
      </label>
      {error && (
        <p className="form-error" role="alert">
          {error}
        </p>
      )}
      <button className="button primary wide" disabled={busy}>
        {busy ? "Updating…" : "Update inventory"}
        <Check size={17} />
      </button>
    </form>
  );
}

function OrdersTable({
  orders,
  onOpen,
}: {
  orders: Order[];
  onOpen: (order: Order) => void;
}) {
  if (!orders.length)
    return (
      <Empty
        title="No orders to show"
        text="Create an order or change your search to get started."
      />
    );
  return (
    <div className="table-scroll">
      <table>
        <thead>
          <tr>
            <th>Order</th>
            <th>Customer</th>
            <th>Amount</th>
            <th>Status</th>
            <th>Created</th>
            <th>
              <span className="sr-only">Details</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {orders.map((order) => (
            <tr key={order.id}>
              <td>
                <button className="order-link" onClick={() => onOpen(order)}>
                  {order.number}
                </button>
                <small>
                  {order.items.reduce((s, x) => s + x.quantity, 0)} units
                </small>
              </td>
              <td>
                <strong>{order.customer.company}</strong>
                <small>{order.customer.name}</small>
              </td>
              <td className="money">{money(order.total_paise)}</td>
              <td>
                <Badge status={order.status} />
              </td>
              <td className="muted">{localDate(order.created_at)}</td>
              <td>
                <button
                  className="icon-button"
                  aria-label={"View " + order.number}
                  onClick={() => onOpen(order)}
                >
                  <ArrowUpRight size={17} />
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function App() {
  const [session, setSession] = useState(getSession);
  const [demo, setDemo] = useState(false);
  const [view, setView] = useState<View>("overview");
  const [workspace, setWorkspace] = useState<Workspace | null>(null);
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState("all");
  const [mobile, setMobile] = useState(false);
  const [modal, setModal] = useState<"order" | "customer" | "product" | null>(
    null,
  );
  const [stock, setStock] = useState<Product | null>(null);
  const [detail, setDetail] = useState<Order | null>(null);
  const [toast, setToast] = useState<{
    message: string;
    error?: boolean;
  } | null>(null);
  const [loadError, setLoadError] = useState("");
  const [refreshing, setRefreshing] = useState(false);
  const [busy, setBusy] = useState(false);
  const [lastSync, setLastSync] = useState<Date | null>(null);
  const [fault, setFault] = useState("lose_response_next");
  const isAdmin = session?.user.role === "admin";
  const notify = (message: string, error = false) =>
    setToast({ message, error });
  function logout() {
    clearSession();
    setSession(null);
    setWorkspace(null);
    setDetail(null);
    setStock(null);
    setModal(null);
  }
  useEffect(() => {
    api<{ demo_mode: boolean }>("/config")
      .then((x) => setDemo(x.demo_mode))
      .catch(() => {});
  }, []);
  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(() => setToast(null), 6000);
    return () => clearTimeout(t);
  }, [toast]);

  const refresh = useCallback(async () => {
    if (!session) return;
    setRefreshing(true);
    try {
      const [dashboard, products, customers, orders, jobs, audit] =
        await Promise.all([
          api<Workspace["dashboard"]>("/dashboard"),
          api<Product[]>("/products"),
          api<Customer[]>("/customers"),
          api<Order[]>("/orders"),
          api<Job[]>("/integrations"),
          api<Workspace["audit"]>("/audit"),
        ]);
      if (getSession()?.access_token !== session.access_token) return;
      setWorkspace({ dashboard, products, customers, orders, jobs, audit });
      setLoadError("");
      setLastSync(new Date());
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        clearSession();
        setSession(null);
        setWorkspace(null);
      } else setLoadError(errorMessage(err));
    } finally {
      setRefreshing(false);
    }
  }, [session]);
  useEffect(() => {
    void refresh();
    const t = setInterval(() => void refresh(), 8000);
    return () => clearInterval(t);
  }, [refresh]);

  async function mutate<T>(
    path: string,
    data?: unknown,
    headers?: HeadersInit,
    method = "POST",
  ) {
    const value = await api<T>(path, {
      method,
      headers,
      ...(data !== undefined ? { body: JSON.stringify(data) } : {}),
    });
    await refresh();
    return value;
  }
  async function action(path: string, success: string) {
    setBusy(true);
    try {
      await mutate(path);
      notify(success);
    } catch (err) {
      notify(errorMessage(err), true);
    } finally {
      setBusy(false);
    }
  }
  function navigate(next: View) {
    setView(next);
    setQuery("");
    setFilter("all");
    setMobile(false);
  }

  if (!session)
    return (
      <Login
        demo={demo}
        onLogin={(value) => {
          saveSession(value);
          setSession(value);
        }}
      />
    );
  const d = workspace?.dashboard;
  const counts = d?.integration_counts || {};
  const needsAttention = (counts.failed || 0) + (counts.retrying || 0);
  const totalJobs = Object.values(counts).reduce((a, b) => a + (b || 0), 0);
  const syncRate = totalJobs
    ? Math.round(((counts.succeeded || 0) / totalJobs) * 100)
    : 0;
  const filteredOrders =
    workspace?.orders.filter(
      (x) =>
        matches(query, x.number, x.customer.company, x.customer.name) &&
        (filter === "all" || x.status === filter),
    ) || [];
  const filteredJobs =
    workspace?.jobs.filter(
      (x) =>
        matches(query, x.order_number, x.customer, x.invoice_id || "") &&
        (filter === "all" || x.status === filter),
    ) || [];
  const titles: Record<View, [string, string]> = {
    overview: [
      "Your operations, in sync.",
      "A clear view of your orders, stock and everything in between.",
    ],
    orders: [
      "Every order. One place.",
      "Track each order from confirmation to invoice and fulfilment.",
    ],
    inventory: [
      "Know what’s available.",
      "Keep stock accurate, reservations visible and orders moving.",
    ],
    customers: [
      "The people you work with.",
      "Customer contacts, ready for the next order.",
    ],
    integrations: [
      "Keep the handoffs flowing.",
      "Track billing deliveries, inspect failures and recover safely.",
    ],
    activity: [
      "A trail you can follow.",
      "See who changed what, and when it happened.",
    ],
  };

  return (
    <div className="app-shell">
      {mobile && (
        <button
          className="nav-backdrop"
          aria-label="Close navigation"
          onClick={() => setMobile(false)}
        />
      )}
      <aside className={"sidebar" + (mobile ? " mobile-open" : "")}>
        <div className="brand">
          <span className="brand-mark">
            <Workflow size={25} />
          </span>
          relay<span className="brand-dot">.</span>
        </div>
        <div className="workspace-switch">
          <span className="workspace-avatar">GV</span>
          <div>
            <strong>Operations workspace</strong>
            <small>Gaurvint’s project</small>
          </div>
          <ChevronDown size={15} />
        </div>
        <p className="nav-label">WORKSPACE</p>
        <nav aria-label="Main navigation">
          {navigation.map((item) => (
            <button
              key={item.id}
              className={"nav-item" + (view === item.id ? " active" : "")}
              onClick={() => navigate(item.id)}
              aria-current={view === item.id ? "page" : undefined}
            >
              <item.icon size={19} />
              <span>{item.label}</span>
              {item.id === "integrations" && needsAttention > 0 && (
                <b>{needsAttention}</b>
              )}
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="connection-note">
            <span />
            <div>
              <strong>
                {demo ? "Local demo workspace" : "Operations workspace"}
              </strong>
              <small>Orders → Inventory → Billing</small>
            </div>
          </div>
          <div className="user-card">
            <span className="avatar">{initials(session.user.name)}</span>
            <div>
              <strong>{session.user.name}</strong>
              <small>
                {session.user.role === "admin"
                  ? "Administrator"
                  : "Staff member"}
              </small>
            </div>
            <button
              className="icon-button"
              aria-label="Sign out"
              onClick={logout}
            >
              <LogOut size={17} />
            </button>
          </div>
        </div>
      </aside>
      <div className="main-shell">
        <header className="topbar">
          <div className="breadcrumb">
            <button
              className="icon-button mobile-menu"
              aria-label="Open navigation"
              onClick={() => setMobile(true)}
            >
              <Menu size={21} />
            </button>
            <span>Workspace</span>
            <ChevronRight size={14} />
            <strong>{navigation.find((x) => x.id === view)?.label}</strong>
          </div>
          <div className="topbar-right">
            <span className="workspace-status">
              <span />
              {demo ? "Demo environment" : "Workspace"}
            </span>
            <span className="top-avatar">{initials(session.user.name)}</span>
          </div>
        </header>
        <main className="content">
          <section className="page-heading">
            <div>
              <p className="eyebrow">
                OPERATIONS /{" "}
                {navigation.find((x) => x.id === view)?.label.toUpperCase()}
              </p>
              <h1>{titles[view][0]}</h1>
              <p>{titles[view][1]}</p>
            </div>
            <button
              className="button primary"
              onClick={() => setModal("order")}
              disabled={!workspace}
            >
              <Plus size={17} />
              New order
            </button>
          </section>
          {loadError && (
            <div className="error-banner" role="alert">
              <CircleAlert size={18} />
              <span>{loadError}</span>
              <button className="text-button" onClick={() => void refresh()}>
                Try again
              </button>
            </div>
          )}
          {!workspace ? (
            <div className="loading">
              <RefreshCw className="spin" size={26} />
              <p>Connecting your workspace…</p>
            </div>
          ) : (
            <>
              {view === "overview" ? (
                <>
                  <div className="overview-strip">
                    <span>
                      <span className="live-dot" />
                      WORKSPACE SNAPSHOT
                    </span>
                    <button
                      className="text-button subtle"
                      disabled={refreshing}
                      onClick={() => void refresh()}
                    >
                      <RefreshCw
                        size={14}
                        className={refreshing ? "spin" : ""}
                      />
                      {lastSync
                        ? "Updated " +
                          lastSync.toLocaleTimeString("en-IN", {
                            hour: "2-digit",
                            minute: "2-digit",
                          })
                        : "Refresh"}
                    </button>
                  </div>
                  <div className="metric-grid">
                    {[
                      {
                        label: "Total orders",
                        value: String(d!.order_count).padStart(2, "0"),
                        note: "Across all customers",
                        icon: ShoppingBag,
                      },
                      {
                        label: "Invoiced value",
                        value: money(d!.invoiced_total_paise),
                        note: "Successfully billed · all time",
                        icon: FileText,
                      },
                      {
                        label: "Available stock",
                        value: String(d!.available_units),
                        note: d!.product_count + " products in your catalogue",
                        icon: Boxes,
                      },
                      {
                        label: "Billing handoffs",
                        value: String(needsAttention).padStart(2, "0"),
                        note: needsAttention
                          ? "Need attention or are retrying"
                          : "No failures waiting for you",
                        icon: Workflow,
                      },
                    ].map((metric, i) => (
                      <article
                        className={"metric-card metric-" + i}
                        key={metric.label}
                      >
                        <div>
                          <span>{metric.label}</span>
                          <metric.icon size={19} />
                        </div>
                        <strong>{metric.value}</strong>
                        <small>
                          {i === 3 && needsAttention === 0 ? (
                            <CheckCircle2 size={13} />
                          ) : (
                            <span className="metric-dot" />
                          )}
                          {metric.note}
                        </small>
                      </article>
                    ))}
                  </div>
                  <div className="dashboard-middle">
                    <section className="panel pipeline-panel">
                      <div className="panel-header">
                        <div>
                          <h2>Billing pipeline</h2>
                          <p>From confirmed order to a single invoice.</p>
                        </div>
                        <span className="soft-icon">
                          <Workflow size={20} />
                        </span>
                      </div>
                      <div className="pipeline-score">
                        <strong>
                          {syncRate}
                          <span>%</span>
                        </strong>
                        <div>
                          <b>successfully synced</b>
                          <small>
                            {counts.succeeded || 0} of {totalJobs} billing jobs
                          </small>
                        </div>
                        <span className="all-time">ALL TIME</span>
                      </div>
                      <div
                        className="pipeline-track"
                        aria-label={syncRate + "% of billing jobs synced"}
                      >
                        {(
                          [
                            "succeeded",
                            "processing",
                            "pending",
                            "retrying",
                            "failed",
                          ] as const
                        ).map(
                          (status) =>
                            (counts[status] || 0) > 0 && (
                              <span
                                key={status}
                                className={status}
                                style={{
                                  width:
                                    ((counts[status] || 0) / totalJobs) * 100 +
                                    "%",
                                }}
                              />
                            ),
                        )}
                      </div>
                      <div className="pipeline-legend">
                        {(
                          [
                            "succeeded",
                            "pending",
                            "processing",
                            "retrying",
                            "failed",
                          ] as const
                        ).map((status) => (
                          <div key={status}>
                            <span className={"legend-dot " + status} />
                            <span>{labels[status]}</span>
                            <b>{counts[status] || 0}</b>
                          </div>
                        ))}
                      </div>
                      <button
                        className="panel-footer-link"
                        onClick={() => navigate("integrations")}
                      >
                        Open integration centre
                        <ArrowRight size={16} />
                      </button>
                    </section>
                    <section className="panel stock-watch">
                      <div className="panel-header">
                        <div>
                          <h2>Inventory watch</h2>
                          <p>A little visibility goes a long way.</p>
                        </div>
                        <span className="count-chip">
                          {d!.low_stock_count} low stock
                        </span>
                      </div>
                      {[...workspace.products]
                        .sort((a, b) => a.available - b.available)
                        .slice(0, 4)
                        .map((product) => (
                          <div className="stock-watch-row" key={product.id}>
                            <span className="product-icon">
                              <Package size={20} />
                            </span>
                            <div>
                              <strong>{product.name}</strong>
                              <small>{product.sku}</small>
                            </div>
                            <div
                              className={
                                product.available <= product.reorder_point
                                  ? "low-stock"
                                  : ""
                              }
                            >
                              <strong>{product.available}</strong>
                              <small>available</small>
                            </div>
                          </div>
                        ))}
                      {!workspace.products.length && (
                        <Empty
                          title="Your shelves are empty"
                          text="Add your first product to start tracking stock."
                        />
                      )}
                      <button
                        className="panel-footer-link"
                        onClick={() => navigate("inventory")}
                      >
                        View inventory
                        <ArrowRight size={16} />
                      </button>
                    </section>
                  </div>
                  <section className="panel">
                    <div className="panel-header">
                      <div>
                        <h2>
                          Recent orders{" "}
                          <span className="heading-count">
                            {workspace.orders.length}
                          </span>
                        </h2>
                        <p>The latest activity across your customers.</p>
                      </div>
                      <button
                        className="button secondary small"
                        onClick={() => navigate("orders")}
                      >
                        View all orders
                        <ArrowUpRight size={15} />
                      </button>
                    </div>
                    <OrdersTable
                      orders={workspace.orders.slice(0, 5)}
                      onOpen={setDetail}
                    />
                  </section>
                  <div className="reliability-note">
                    <ShieldCheck size={20} />
                    <div>
                      <strong>Every handoff has a safety net.</strong>
                      <span>
                        Stock reservations stay consistent. Billing retries
                        reuse the same invoice key.
                      </span>
                    </div>
                    <button
                      className="text-button"
                      onClick={() => navigate("integrations")}
                    >
                      See it in action
                      <ArrowRight size={15} />
                    </button>
                  </div>
                </>
              ) : (
                <>
                  <div className="view-toolbar">
                    <div className="search-box">
                      <Search size={17} />
                      <input
                        aria-label="Search current view"
                        placeholder={
                          "Search " +
                          (view === "activity" ? "activity" : view) +
                          "…"
                        }
                        value={query}
                        onChange={(e) => setQuery(e.target.value)}
                      />
                    </div>
                    <div className="toolbar-actions">
                      {(view === "orders" || view === "integrations") && (
                        <select
                          aria-label="Filter by status"
                          value={filter}
                          onChange={(e) => setFilter(e.target.value)}
                        >
                          <option value="all">All statuses</option>
                          {(view === "orders"
                            ? ["confirmed", "invoiced", "fulfilled"]
                            : [
                                "pending",
                                "processing",
                                "retrying",
                                "succeeded",
                                "failed",
                              ]
                          ).map((x) => (
                            <option key={x} value={x}>
                              {labels[x]}
                            </option>
                          ))}
                        </select>
                      )}
                      {view === "inventory" && isAdmin && (
                        <button
                          className="button secondary"
                          onClick={() => setModal("product")}
                        >
                          <Plus size={16} />
                          Add product
                        </button>
                      )}
                      {view === "customers" && (
                        <button
                          className="button secondary"
                          onClick={() => setModal("customer")}
                        >
                          <Plus size={16} />
                          Add customer
                        </button>
                      )}
                      <button
                        className="icon-button bordered"
                        aria-label="Refresh workspace"
                        disabled={refreshing}
                        onClick={() => void refresh()}
                      >
                        <RefreshCw
                          size={17}
                          className={refreshing ? "spin" : ""}
                        />
                      </button>
                    </div>
                  </div>
                  {view === "orders" && (
                    <section className="panel">
                      <div className="panel-header">
                        <div>
                          <h2>
                            Orders{" "}
                            <span className="heading-count">
                              {filteredOrders.length}
                            </span>
                          </h2>
                          <p>
                            Latest 200 orders · stock reserved at confirmation
                          </p>
                        </div>
                      </div>
                      <OrdersTable orders={filteredOrders} onOpen={setDetail} />
                    </section>
                  )}
                  {view === "inventory" && (
                    <section className="panel">
                      <div className="panel-header">
                        <div>
                          <h2>Product catalogue</h2>
                          <p>
                            {d!.reserved_units} units reserved · fulfil invoiced
                            orders to dispatch stock
                          </p>
                        </div>
                        <span className="count-chip">
                          {d!.product_count} products
                        </span>
                      </div>
                      <div className="table-scroll">
                        <table>
                          <thead>
                            <tr>
                              <th>Product</th>
                              <th>Unit price</th>
                              <th>On hand</th>
                              <th>Reserved</th>
                              <th>Available</th>
                              <th>Stock level</th>
                              {isAdmin && <th>Action</th>}
                            </tr>
                          </thead>
                          <tbody>
                            {workspace.products
                              .filter((p) =>
                                matches(query, p.name, p.sku, p.category),
                              )
                              .map((p) => (
                                <tr key={p.id}>
                                  <td>
                                    <div className="product-cell">
                                      <span className="product-icon">
                                        <Package size={20} />
                                      </span>
                                      <div>
                                        <strong>{p.name}</strong>
                                        <small>
                                          {p.sku} · {p.category}
                                        </small>
                                      </div>
                                    </div>
                                  </td>
                                  <td className="money">
                                    {money(p.unit_price_paise)}
                                  </td>
                                  <td>{p.stock_on_hand}</td>
                                  <td className="muted">{p.stock_reserved}</td>
                                  <td>
                                    <b>{p.available}</b>
                                  </td>
                                  <td>
                                    <span
                                      className={
                                        "stock-level " +
                                        (p.available <= p.reorder_point
                                          ? "low"
                                          : "")
                                      }
                                    >
                                      <span />
                                      {p.available <= p.reorder_point
                                        ? "Low stock"
                                        : "Healthy"}
                                    </span>
                                  </td>
                                  {isAdmin && (
                                    <td>
                                      <button
                                        className="text-button"
                                        onClick={() => setStock(p)}
                                      >
                                        Adjust
                                        <ArrowUpRight size={14} />
                                      </button>
                                    </td>
                                  )}
                                </tr>
                              ))}
                          </tbody>
                        </table>
                      </div>
                      {!workspace.products.filter((p) =>
                        matches(query, p.name, p.sku, p.category),
                      ).length && (
                        <Empty
                          title="No matching products"
                          text="Try another search or add a product."
                        />
                      )}
                    </section>
                  )}
                  {view === "customers" && (
                    <div className="customer-grid">
                      {workspace.customers
                        .filter((c) =>
                          matches(query, c.name, c.company, c.email),
                        )
                        .map((c) => (
                          <article className="panel customer-card" key={c.id}>
                            <div>
                              <span className="customer-avatar">
                                {initials(c.company)}
                              </span>
                              <span className="count-chip">
                                {
                                  workspace.orders.filter(
                                    (o) => o.customer.id === c.id,
                                  ).length
                                }{" "}
                                recent orders
                              </span>
                            </div>
                            <h2>{c.company}</h2>
                            <p>{c.name}</p>
                            <a href={"mailto:" + c.email}>
                              {c.email}
                              <ArrowUpRight size={14} />
                            </a>
                            <div className="customer-foot">
                              <Users size={15} />
                              Customer contact
                            </div>
                          </article>
                        ))}
                      {!workspace.customers.filter((c) =>
                        matches(query, c.name, c.company, c.email),
                      ).length && (
                        <Empty
                          title="No matching customers"
                          text="Add a customer or try another search."
                        />
                      )}
                    </div>
                  )}
                  {view === "integrations" && (
                    <>
                      <div className="integration-summary">
                        <span>
                          <CheckCircle2 size={18} />
                          <strong>{counts.succeeded || 0}</strong>synced
                        </span>
                        <span>
                          <Clock3 size={18} />
                          <strong>
                            {(counts.pending || 0) + (counts.processing || 0)}
                          </strong>
                          in progress
                        </span>
                        <span>
                          <CircleAlert size={18} />
                          <strong>{needsAttention}</strong>need attention
                        </span>
                      </div>
                      <section className="panel">
                        <div className="panel-header">
                          <div>
                            <h2>Billing deliveries</h2>
                            <p>
                              Latest 200 jobs · stable invoice keys across every
                              retry
                            </p>
                          </div>
                          {demo && isAdmin && (
                            <button
                              className="button secondary small"
                              disabled={busy}
                              onClick={() =>
                                void action(
                                  "/demo/process-next",
                                  "Queue checked. Refreshing billing status.",
                                )
                              }
                            >
                              <RefreshCw size={15} />
                              Process next job
                            </button>
                          )}
                        </div>
                        {!filteredJobs.length ? (
                          <Empty
                            title="No billing jobs to show"
                            text="Create an order to queue its invoice automatically."
                          />
                        ) : (
                          <div className="table-scroll">
                            <table>
                              <thead>
                                <tr>
                                  <th>Order / destination</th>
                                  <th>Status</th>
                                  <th>Attempts</th>
                                  <th>Invoice / latest result</th>
                                  <th>Action</th>
                                </tr>
                              </thead>
                              <tbody>
                                {filteredJobs.map((j) => (
                                  <tr key={j.id}>
                                    <td>
                                      <strong className="mono">
                                        {j.order_number}
                                      </strong>
                                      <small>{j.customer} → Billing</small>
                                    </td>
                                    <td>
                                      <Badge status={j.status} />
                                      {j.status === "retrying" && (
                                        <small>
                                          Next:{" "}
                                          {localDate(j.next_attempt_at, true)}
                                        </small>
                                      )}
                                    </td>
                                    <td>
                                      <b>{j.attempts}</b>
                                      <small>{j.total_attempts} lifetime</small>
                                    </td>
                                    <td className="job-result">
                                      {j.invoice_id ? (
                                        <span className="invoice-ref">
                                          <Check size={14} />
                                          {j.invoice_id}
                                        </span>
                                      ) : j.last_error ? (
                                        <span className="error-text">
                                          {j.last_error}
                                        </span>
                                      ) : (
                                        <span className="muted">
                                          Waiting for delivery
                                        </span>
                                      )}
                                    </td>
                                    <td>
                                      {isAdmin &&
                                      ["failed", "retrying"].includes(
                                        j.status,
                                      ) ? (
                                        <button
                                          className="button secondary small"
                                          disabled={busy}
                                          onClick={() =>
                                            void action(
                                              "/integrations/" +
                                                j.id +
                                                "/retry",
                                              "Billing job queued for another attempt.",
                                            )
                                          }
                                        >
                                          <RefreshCw size={14} />
                                          Retry
                                        </button>
                                      ) : (
                                        <span className="muted">—</span>
                                      )}
                                    </td>
                                  </tr>
                                ))}
                              </tbody>
                            </table>
                          </div>
                        )}
                      </section>
                      {demo && isAdmin && (
                        <section className="fault-lab">
                          <span className="lab-icon">
                            <FlaskConical size={24} />
                          </span>
                          <div>
                            <p className="eyebrow">RELIABILITY LAB</p>
                            <h2>Give your safety net a test.</h2>
                            <p>
                              Arm a billing fault, then create a new order.
                              Watch the retry recover without a second invoice.
                            </p>
                            <div className="lab-controls">
                              <select
                                aria-label="Billing fault scenario"
                                value={fault}
                                onChange={(e) => setFault(e.target.value)}
                              >
                                <option value="lose_response_next">
                                  Save invoice, then lose response
                                </option>
                                <option value="fail_next">
                                  Fail before creating invoice
                                </option>
                                <option value="normal">
                                  Clear armed faults
                                </option>
                              </select>
                              <button
                                className="button dark"
                                disabled={busy}
                                onClick={async () => {
                                  setBusy(true);
                                  try {
                                    await mutate(
                                      "/demo/billing",
                                      { mode: fault },
                                      undefined,
                                      "PUT",
                                    );
                                    notify(
                                      fault === "normal"
                                        ? "Billing faults cleared."
                                        : "Fault armed. Create a new order to test recovery.",
                                    );
                                  } catch (err) {
                                    notify(errorMessage(err), true);
                                  } finally {
                                    setBusy(false);
                                  }
                                }}
                              >
                                <FlaskConical size={16} />
                                {fault === "normal"
                                  ? "Clear faults"
                                  : "Arm scenario"}
                              </button>
                            </div>
                          </div>
                        </section>
                      )}
                    </>
                  )}
                  {view === "activity" && (
                    <section className="panel">
                      <div className="panel-header">
                        <div>
                          <h2>Workspace activity</h2>
                          <p>
                            Latest 100 events · timestamps shown in your local
                            time
                          </p>
                        </div>
                        <ShieldCheck size={21} className="muted" />
                      </div>
                      <div className="activity-list">
                        {workspace.audit
                          .filter((a) =>
                            matches(
                              query,
                              a.actor,
                              a.action,
                              JSON.stringify(a.details),
                            ),
                          )
                          .map((a) => (
                            <article key={a.id} className="activity-row">
                              <span
                                className={
                                  "activity-icon " +
                                  (a.action.includes("failed") ||
                                  a.action.includes("retrying")
                                    ? "warning"
                                    : "")
                                }
                              >
                                {a.action.includes("invoice") ? (
                                  <FileText size={17} />
                                ) : a.action.includes("inventory") ? (
                                  <ArrowDownLeft size={17} />
                                ) : (
                                  <Activity size={17} />
                                )}
                              </span>
                              <div>
                                <strong>{actionLabel(a.action)}</strong>
                                <p>
                                  {a.actor}
                                  {typeof a.details.number === "string"
                                    ? " · " + a.details.number
                                    : ""}
                                </p>
                                <small>
                                  {Object.entries(a.details)
                                    .filter(([key]) => key !== "number")
                                    .map(
                                      ([key, value]) =>
                                        actionLabel(key) + ": " + String(value),
                                    )
                                    .join(" · ")}
                                </small>
                              </div>
                              <time>{localDate(a.created_at, true)}</time>
                            </article>
                          ))}
                      </div>
                      {!workspace.audit.filter((a) =>
                        matches(
                          query,
                          a.actor,
                          a.action,
                          JSON.stringify(a.details),
                        ),
                      ).length && (
                        <Empty
                          title="No matching activity"
                          text="Workspace changes will appear here."
                        />
                      )}
                    </section>
                  )}
                </>
              )}
              <footer className="page-footer">
                <span>
                  relay. <span>Operations, connected.</span>
                </span>
                <span>All amounts in INR · Refreshes every 8 seconds</span>
              </footer>
            </>
          )}
        </main>
      </div>
      {modal === "order" && workspace && (
        <Modal
          title="Create a new order"
          subtitle="Reserve stock now. We’ll take care of the billing handoff."
          onClose={() => setModal(null)}
        >
          <OrderForm
            products={workspace.products}
            customers={workspace.customers}
            onSave={async (data, key) => {
              await mutate("/orders", data, { "Idempotency-Key": key });
              setModal(null);
              notify("Order confirmed. Stock reserved and invoice queued.");
            }}
          />
        </Modal>
      )}
      {modal === "customer" && (
        <Modal
          title="Add a customer"
          subtitle="Keep the right contact close to every order."
          onClose={() => setModal(null)}
        >
          <CustomerForm
            onSave={async (data) => {
              await mutate("/customers", data);
              setModal(null);
              notify("Customer added to your workspace.");
            }}
          />
        </Modal>
      )}
      {modal === "product" && (
        <Modal
          title="Add a product"
          subtitle="Create a catalogue entry and set its opening stock."
          onClose={() => setModal(null)}
        >
          <ProductForm
            onSave={async (data) => {
              await mutate("/products", data);
              setModal(null);
              notify("Product added to inventory.");
            }}
          />
        </Modal>
      )}
      {stock && (
        <Modal
          title={"Adjust " + stock.name}
          subtitle={stock.sku + " · Inventory adjustment"}
          onClose={() => setStock(null)}
        >
          <StockForm
            product={stock}
            onSave={async (data) => {
              await mutate("/products/" + stock.id + "/stock", data);
              setStock(null);
              notify(
                "Inventory updated. Adjustment recorded in the activity log.",
              );
            }}
          />
        </Modal>
      )}
      {detail && (
        <Modal
          title={detail.number}
          subtitle={
            detail.customer.company + " · " + localDate(detail.created_at, true)
          }
          onClose={() => setDetail(null)}
        >
          <div className="modal-body">
            <div className="detail-status">
              <Badge status={detail.status} />
              <span>
                {detail.invoice_id ||
                  "Invoice awaiting billing synchronisation"}
              </span>
            </div>
            <div className="detail-items">
              {detail.items.map((item) => (
                <div key={item.product_id}>
                  <div>
                    <strong>{item.product_name}</strong>
                    <small>
                      {item.quantity} × {money(item.unit_price_paise)}
                    </small>
                  </div>
                  <b>{money(item.quantity * item.unit_price_paise)}</b>
                </div>
              ))}
            </div>
            <div className="order-total">
              <span>Total amount</span>
              <strong>{money(detail.total_paise)}</strong>
            </div>
            {detail.notes && <p className="detail-notes">{detail.notes}</p>}
            {detail.status === "invoiced" && (
              <button
                className="button primary wide"
                disabled={busy}
                onClick={async () => {
                  setBusy(true);
                  try {
                    const updated = await mutate<Order>(
                      "/orders/" + detail.id + "/fulfil",
                    );
                    setDetail(updated);
                    notify(
                      "Order fulfilled. Reserved stock has been dispatched.",
                    );
                  } catch (err) {
                    notify(errorMessage(err), true);
                  } finally {
                    setBusy(false);
                  }
                }}
              >
                <Truck size={17} />
                Mark as fulfilled
              </button>
            )}
            {detail.status === "confirmed" && (
              <p className="notice">
                Stock is reserved. Fulfilment becomes available after the
                invoice synchronises.
              </p>
            )}
          </div>
        </Modal>
      )}
      {toast && (
        <div
          className={"toast" + (toast.error ? " error" : "")}
          role={toast.error ? "alert" : "status"}
        >
          {toast.error ? <CircleAlert size={19} /> : <CheckCircle2 size={19} />}
          <span>{toast.message}</span>
          <button
            className="icon-button"
            aria-label="Dismiss notification"
            onClick={() => setToast(null)}
          >
            <X size={17} />
          </button>
        </div>
      )}
    </div>
  );
}
