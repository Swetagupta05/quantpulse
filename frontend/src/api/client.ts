export interface Product {
  id: number;
  product_code: string;
  title: string;
  category: string;
  brand?: string | null;
  model_number?: string | null;
  sku?: string | null;
  avg_score?: number | null;
}

export interface ProductCreatePayload {
  product_code: string;
  title: string;
  category_slug: string;
  brand_name?: string;
  model_number?: string;
  sku?: string;
}

export interface ObservationPayload {
  product_id: string;
  retailer_id: string;
  retailer_product_name: string;
  brand?: string;
  model_number?: string;
  category: string;
  listed_price?: number;
  selling_price: number;
  currency: string;
  shipping_cost?: number;
  availability: "IN_STOCK" | "OUT_OF_STOCK" | "LIMITED" | "UNKNOWN";
  product_url?: string;
  observation_timestamp: string;
  source_type: "MANUAL_VERIFIED" | "CSV_IMPORT" | "PERMITTED_API";
  verification_status: "VERIFIED" | "UNVERIFIED";
  matching_confidence: number;
}

export interface ProductMatchItem {
  id: number;
  listing_name: string;
  matched_product_code?: string | null;
  confidence: number;
  match_method: string;
  review_status: string;
  reason?: string | null;
}

export interface ValidationIssueItem {
  id: number;
  ingestion_run_id: number;
  row_index?: number | null;
  issue_type: string;
  severity: string;
  field_name?: string | null;
  message: string;
  resolution_status: string;
  created_at: string;
}

export interface DataSourceItem {
  id: number;
  source_code: string;
  name: string;
  source_type: string;
  attribution_url?: string | null;
  recent_runs: Array<{
    id: number;
    status: string;
    total_rows: number;
    accepted_rows: number;
    rejected_rows: number;
    started_at: string;
  }>;
}

export interface InstrumentItem {
  id: number;
  symbol: string;
  name: string;
  asset_class: string;
  currency: string;
  is_benchmark: boolean;
}

export interface ExperimentItem {
  id: number;
  experiment_code: string;
  domain: string;
  model_name: string;
  target_variable: string;
  train_period: string;
  test_period: string;
  random_seed: number;
  metrics: Record<string, unknown>;
}

export interface DatasetItem {
  id: number;
  dataset_code: string;
  domain: string;
  collection_method: string;
  coverage_start?: string | null;
  coverage_end?: string | null;
  accepted_record_count: number;
  rejected_record_count: number;
}

const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

async function request<T>(path: string, options: RequestInit = {}, adminKey?: string): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> | undefined),
  };
  if (adminKey) {
    headers["X-API-Key"] = adminKey;
  }
  const resp = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (!resp.ok) {
    const body = await resp.json().catch(() => ({}));
    throw new Error(body.detail || `Request failed with status ${resp.status}`);
  }
  return resp.json() as Promise<T>;
}

export const apiClient = {
  getProducts: (search?: string) =>
    request<Product[]>(`/products${search ? `?search=${encodeURIComponent(search)}` : ""}`),
  createProduct: (payload: ProductCreatePayload, adminKey: string) =>
    request<Product>("/products", { method: "POST", body: JSON.stringify(payload) }, adminKey),
  submitObservation: (payload: ObservationPayload, adminKey: string) =>
    request<Record<string, unknown>>(
      "/observations",
      { method: "POST", body: JSON.stringify(payload) },
      adminKey
    ),
  getMatches: () => request<ProductMatchItem[]>("/matches"),
  reviewMatch: (id: number, reviewStatus: "APPROVED" | "REJECTED", adminKey: string) =>
    request<{ id: number; review_status: string }>(
      `/matches/${id}/review`,
      { method: "POST", body: JSON.stringify({ review_status: reviewStatus, reviewed_by: "research_analyst" }) },
      adminKey
    ),
  getValidationIssues: () => request<ValidationIssueItem[]>("/validation-issues"),
  resolveIssue: (id: number, resolutionStatus: "APPROVED" | "DISMISSED" | "RESOLVED", adminKey: string) =>
    request<{ id: number; resolution_status: string }>(
      `/validation-issues/${id}/resolve`,
      { method: "POST", body: JSON.stringify({ resolution_status: resolutionStatus }) },
      adminKey
    ),
  getDataSources: () => request<DataSourceItem[]>("/data-sources"),
  getInstruments: () => request<InstrumentItem[]>("/api/v1/quant/instruments"),
  getExperiments: () => request<ExperimentItem[]>("/api/v1/experiments"),
  getDatasets: () => request<DatasetItem[]>("/api/v1/data/datasets"),
};
