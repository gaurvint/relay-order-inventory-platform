export interface User {
  id: string;
  name: string;
  email: string;
  role: "admin" | "staff";
}
export interface Customer {
  id: string;
  name: string;
  company: string;
  email: string;
}
export interface Product {
  id: string;
  sku: string;
  name: string;
  category: string;
  unit_price_paise: number;
  stock_on_hand: number;
  stock_reserved: number;
  available: number;
  reorder_point: number;
}
export interface OrderItem {
  product_id: string;
  product_name: string;
  sku: string;
  quantity: number;
  unit_price_paise: number;
}
export interface Order {
  id: string;
  number: string;
  status: "confirmed" | "invoiced" | "fulfilled";
  customer: Customer;
  total_paise: number;
  currency: string;
  notes: string;
  invoice_id: string | null;
  created_at: string;
  items: OrderItem[];
}
export type JobStatus =
  "pending" | "processing" | "retrying" | "succeeded" | "failed";
export interface Job {
  id: string;
  order_id: string;
  order_number: string;
  customer: string;
  status: JobStatus;
  attempts: number;
  total_attempts: number;
  next_attempt_at: string;
  last_error: string | null;
  invoice_id: string | null;
  created_at: string;
  updated_at: string;
}
export interface Audit {
  id: string;
  actor: string;
  action: string;
  entity_id: string;
  details: Record<string, unknown>;
  created_at: string;
}
export interface Dashboard {
  order_count: number;
  customer_count: number;
  product_count: number;
  invoiced_total_paise: number;
  reserved_units: number;
  available_units: number;
  low_stock_count: number;
  integration_counts: Partial<Record<JobStatus, number>>;
}
export interface Workspace {
  dashboard: Dashboard;
  products: Product[];
  customers: Customer[];
  orders: Order[];
  jobs: Job[];
  audit: Audit[];
}
export type View =
  | "overview"
  | "orders"
  | "inventory"
  | "customers"
  | "integrations"
  | "activity";
