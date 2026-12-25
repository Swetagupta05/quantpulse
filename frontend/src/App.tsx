import { FormEvent, useEffect, useState } from "react";
import { Link, Route, Routes, useLocation } from "react-router-dom";
import {
  apiClient,
  DataSourceItem,
  DatasetItem,
  ExperimentItem,
  InstrumentItem,
  Product,
  ProductMatchItem,
  ValidationIssueItem,
} from "./api/client";

function StatusBanner({ error, success }: { error: string | null; success: string | null }) {
  if (!error && !success) return null;
  return (
    <div
      role="status"
      className={`mb-4 rounded-md border px-4 py-3 text-sm ${
        error
          ? "border-red-200 bg-red-50 text-red-800"
          : "border-emerald-200 bg-emerald-50 text-emerald-800"
      }`}
    >
      {error || success}
    </div>
  );
}

function ProductsPage({ adminKey }: { adminKey: string }) {
  const [products, setProducts] = useState<Product[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [code, setCode] = useState("");
  const [title, setTitle] = useState("");
  const [category, setCategory] = useState("");
  const [brand, setBrand] = useState("");

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      setProducts(await apiClient.getProducts());
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    if (!code.trim() || !title.trim() || !category.trim()) {
      setError("Product code, title, and category are required.");
      return;
    }
    try {
      await apiClient.createProduct(
        { product_code: code.trim(), title: title.trim(), category_slug: category.trim(), brand_name: brand.trim() || undefined },
        adminKey
      );
      setSuccess(`Product ${code.trim()} added to catalog.`);
      setCode("");
      setTitle("");
      setCategory("");
      setBrand("");
      await load();
    } catch (e) {
      setError((e as Error).message);
    }
  };

  return (
    <div className="space-y-6">
      <h2 className="text-xl font-semibold text-slate-900">Product Catalogue Management</h2>
      <StatusBanner error={error} success={success} />
      <form onSubmit={handleSubmit} className="grid grid-cols-1 gap-3 rounded-lg border border-slate-200 bg-white p-4 md:grid-cols-5">
        <input aria-label="Product Code" placeholder="Product Code" value={code} onChange={(e) => setCode(e.target.value)} className="rounded border border-slate-300 px-3 py-2 text-sm" />
        <input aria-label="Title" placeholder="Product Title" value={title} onChange={(e) => setTitle(e.target.value)} className="rounded border border-slate-300 px-3 py-2 text-sm" />
        <input aria-label="Category Slug" placeholder="Category Slug" value={category} onChange={(e) => setCategory(e.target.value)} className="rounded border border-slate-300 px-3 py-2 text-sm" />
        <input aria-label="Brand" placeholder="Brand (optional)" value={brand} onChange={(e) => setBrand(e.target.value)} className="rounded border border-slate-300 px-3 py-2 text-sm" />
        <button type="submit" className="rounded bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800">
          Add Product
        </button>
      </form>
      {loading ? (
        <p className="text-sm text-slate-500">Loading products...</p>
      ) : products.length === 0 ? (
        <p className="text-sm text-slate-500">No products in catalog.</p>
      ) : (
        <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-600">
              <tr>
                <th className="px-4 py-3">Code</th>
                <th className="px-4 py-3">Title</th>
                <th className="px-4 py-3">Category</th>
                <th className="px-4 py-3">Brand</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {products.map((p) => (
                <tr key={p.id}>
                  <td className="px-4 py-2 font-mono text-xs">{p.product_code}</td>
                  <td className="px-4 py-2">{p.title}</td>
                  <td className="px-4 py-2">{p.category}</td>
                  <td className="px-4 py-2 text-slate-500">{p.brand || "-"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function ObservationsPage({ adminKey }: { adminKey: string }) {
  const [productId, setProductId] = useState("");
  const [retailerId, setRetailerId] = useState("amazon_in");
  const [listingName, setListingName] = useState("");
  const [category, setCategory] = useState("");
  const [sellingPrice, setSellingPrice] = useState("");
  const [listedPrice, setListedPrice] = useState("");
  const [currency, setCurrency] = useState("INR");
  const [productUrl, setProductUrl] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    const sp = Number(sellingPrice);
    if (!productId.trim() || !listingName.trim() || !category.trim() || Number.isNaN(sp) || sp <= 0) {
      setError("Product ID, listing title, category, and positive selling price are required.");
      return;
    }
    try {
      await apiClient.submitObservation(
        {
          product_id: productId.trim(),
          retailer_id: retailerId,
          retailer_product_name: listingName.trim(),
          category: category.trim(),
          selling_price: sp,
          listed_price: listedPrice ? Number(listedPrice) : undefined,
          currency: currency.trim().toUpperCase(),
          availability: "IN_STOCK",
          product_url: productUrl.trim() || undefined,
          observation_timestamp: new Date().toISOString(),
          source_type: "MANUAL_VERIFIED",
          verification_status: "VERIFIED",
          matching_confidence: 1.0,
        },
        adminKey
      );
      setSuccess("Competitor observation recorded and validated.");
      setSellingPrice("");
      setListedPrice("");
      setProductUrl("");
    } catch (e) {
      setError((e as Error).message);
    }
  };

  return (
    <div className="space-y-6">
      <h2 className="text-xl font-semibold text-slate-900">Retailer Observation Submission</h2>
      <StatusBanner error={error} success={success} />
      <form onSubmit={handleSubmit} className="grid grid-cols-1 gap-4 rounded-lg border border-slate-200 bg-white p-5 md:grid-cols-2">
        <input aria-label="Product ID" placeholder="Canonical Product ID" value={productId} onChange={(e) => setProductId(e.target.value)} className="rounded border border-slate-300 px-3 py-2 text-sm" />
        <select aria-label="Retailer" value={retailerId} onChange={(e) => setRetailerId(e.target.value)} className="rounded border border-slate-300 px-3 py-2 text-sm">
          <option value="amazon_in">Amazon India</option>
          <option value="flipkart">Flipkart</option>
          <option value="croma">Croma</option>
          <option value="reliance_digital">Reliance Digital</option>
        </select>
        <input aria-label="Retailer Listing Name" placeholder="Exact Retailer Listing Title" value={listingName} onChange={(e) => setListingName(e.target.value)} className="rounded border border-slate-300 px-3 py-2 text-sm" />
        <input aria-label="Category" placeholder="Category" value={category} onChange={(e) => setCategory(e.target.value)} className="rounded border border-slate-300 px-3 py-2 text-sm" />
        <input aria-label="Selling Price" type="number" step="0.01" placeholder="Selling Price (> 0)" value={sellingPrice} onChange={(e) => setSellingPrice(e.target.value)} className="rounded border border-slate-300 px-3 py-2 text-sm" />
        <input aria-label="Listed Price" type="number" step="0.01" placeholder="Listed / MRP Price (optional)" value={listedPrice} onChange={(e) => setListedPrice(e.target.value)} className="rounded border border-slate-300 px-3 py-2 text-sm" />
        <input aria-label="Currency" maxLength={3} placeholder="Currency (e.g. INR)" value={currency} onChange={(e) => setCurrency(e.target.value)} className="rounded border border-slate-300 px-3 py-2 text-sm" />
        <input aria-label="Source URL" placeholder="Verified Source URL" value={productUrl} onChange={(e) => setProductUrl(e.target.value)} className="rounded border border-slate-300 px-3 py-2 text-sm" />
        <div className="md:col-span-2">
          <button type="submit" className="rounded bg-slate-900 px-5 py-2 text-sm font-medium text-white hover:bg-slate-800">
            Submit Verified Observation
          </button>
        </div>
      </form>
    </div>
  );
}

function MatchingReviewPage({ adminKey }: { adminKey: string }) {
  const [matches, setMatches] = useState<ProductMatchItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    try {
      setMatches(await apiClient.getMatches());
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  const act = async (id: number, status: "APPROVED" | "REJECTED") => {
    setError(null);
    try {
      await apiClient.reviewMatch(id, status, adminKey);
      await load();
    } catch (e) {
      setError((e as Error).message);
    }
  };

  return (
    <div className="space-y-4">
      <h2 className="text-xl font-semibold text-slate-900">Product Matching Review</h2>
      <StatusBanner error={error} success={null} />
      {loading ? (
        <p className="text-sm text-slate-500">Loading match candidates...</p>
      ) : matches.length === 0 ? (
        <p className="text-sm text-slate-500">No ambiguous product matches awaiting review.</p>
      ) : (
        <div className="space-y-2">
          {matches.map((m) => (
            <div key={m.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 bg-white p-4 text-sm">
              <div>
                <p className="font-medium">{m.listing_name}</p>
                <p className="text-xs text-slate-500">
                  Candidate: {m.matched_product_code || "None"} | Confidence: {(m.confidence * 100).toFixed(1)}% | Status: {m.review_status}
                </p>
              </div>
              <div className="flex gap-2">
                <button onClick={() => act(m.id, "APPROVED")} className="rounded bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white">Approve</button>
                <button onClick={() => act(m.id, "REJECTED")} className="rounded bg-red-600 px-3 py-1.5 text-xs font-medium text-white">Reject</button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function ValidationIssuesPage({ adminKey }: { adminKey: string }) {
  const [issues, setIssues] = useState<ValidationIssueItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    try {
      setIssues(await apiClient.getValidationIssues());
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  const resolve = async (id: number, status: "APPROVED" | "DISMISSED") => {
    setError(null);
    try {
      await apiClient.resolveIssue(id, status, adminKey);
      await load();
    } catch (e) {
      setError((e as Error).message);
    }
  };

  return (
    <div className="space-y-4">
      <h2 className="text-xl font-semibold text-slate-900">Suspicious Record & Validation Review</h2>
      <StatusBanner error={error} success={null} />
      {loading ? (
        <p className="text-sm text-slate-500">Loading validation issues...</p>
      ) : issues.length === 0 ? (
        <p className="text-sm text-slate-500">No validation issues recorded.</p>
      ) : (
        <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-600">
              <tr>
                <th className="px-4 py-3">Type</th>
                <th className="px-4 py-3">Severity</th>
                <th className="px-4 py-3">Message</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {issues.map((i) => (
                <tr key={i.id}>
                  <td className="px-4 py-2 font-mono text-xs">{i.issue_type}</td>
                  <td className="px-4 py-2">{i.severity}</td>
                  <td className="px-4 py-2">{i.message}</td>
                  <td className="px-4 py-2">{i.resolution_status}</td>
                  <td className="px-4 py-2">
                    <div className="flex gap-2">
                      <button onClick={() => resolve(i.id, "APPROVED")} className="rounded bg-slate-800 px-2.5 py-1 text-xs text-white">Approve</button>
                      <button onClick={() => resolve(i.id, "DISMISSED")} className="rounded border border-slate-300 px-2.5 py-1 text-xs">Dismiss</button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function DataSourcesPage() {
  const [sources, setSources] = useState<DataSourceItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiClient
      .getDataSources()
      .then(setSources)
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-4">
      <h2 className="text-xl font-semibold text-slate-900">Data Source Management</h2>
      <StatusBanner error={error} success={null} />
      {loading ? (
        <p className="text-sm text-slate-500">Loading data sources...</p>
      ) : sources.length === 0 ? (
        <p className="text-sm text-slate-500">No data sources registered.</p>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {sources.map((s) => (
            <div key={s.id} className="rounded-lg border border-slate-200 bg-white p-4">
              <div className="flex items-center justify-between">
                <h3 className="font-semibold text-slate-900">{s.name}</h3>
                <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700">{s.source_type}</span>
              </div>
              <p className="mt-1 font-mono text-xs text-slate-500">{s.source_code}</p>
              {s.recent_runs.length > 0 && (
                <p className="mt-3 text-xs text-slate-600">
                  Latest Run: {s.recent_runs[0].status} ({s.recent_runs[0].accepted_rows}/{s.recent_runs[0].total_rows} accepted)
                </p>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function InstrumentsPage() {
  const [items, setItems] = useState<InstrumentItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiClient.getInstruments().then(setItems).catch((e: Error) => setError(e.message)).finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-4">
      <h2 className="text-xl font-semibold text-slate-900">QuantLab Financial Instruments</h2>
      <StatusBanner error={error} success={null} />
      {loading ? <p className="text-sm text-slate-500">Loading instruments...</p> : items.length === 0 ? <p className="text-sm text-slate-500">No instruments ingested yet.</p> : (
        <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-600">
              <tr><th className="px-4 py-3">Symbol</th><th className="px-4 py-3">Name</th><th className="px-4 py-3">Asset Class</th><th className="px-4 py-3">Currency</th></tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {items.map((i) => (
                <tr key={i.id}><td className="px-4 py-2 font-mono font-semibold">{i.symbol}</td><td className="px-4 py-2">{i.name}</td><td className="px-4 py-2">{i.asset_class}</td><td className="px-4 py-2">{i.currency}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function ExperimentsPage() {
  const [exps, setExps] = useState<ExperimentItem[]>([]);
  const [datasets, setDatasets] = useState<DatasetItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([apiClient.getExperiments(), apiClient.getDatasets()])
      .then(([e, d]) => { setExps(e); setDatasets(d); })
      .catch((err: Error) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-6">
      <h2 className="text-xl font-semibold text-slate-900">Experiment & Dataset Registry</h2>
      <StatusBanner error={error} success={null} />
      {loading ? <p className="text-sm text-slate-500">Loading registry...</p> : (
        <>
          <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-600">
                <tr><th className="px-4 py-3">Experiment</th><th className="px-4 py-3">Domain</th><th className="px-4 py-3">Model</th><th className="px-4 py-3">Test Period</th></tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {exps.map((e) => (
                  <tr key={e.id}><td className="px-4 py-2 font-mono text-xs">{e.experiment_code}</td><td className="px-4 py-2">{e.domain}</td><td className="px-4 py-2">{e.model_name}</td><td className="px-4 py-2">{e.test_period}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-600">
                <tr><th className="px-4 py-3">Dataset</th><th className="px-4 py-3">Domain</th><th className="px-4 py-3">Coverage</th><th className="px-4 py-3">Accepted</th></tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {datasets.map((d) => (
                  <tr key={d.id}><td className="px-4 py-2 font-mono text-xs">{d.dataset_code}</td><td className="px-4 py-2">{d.domain}</td><td className="px-4 py-2">{d.coverage_start} to {d.coverage_end}</td><td className="px-4 py-2">{d.accepted_record_count}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}

export default function App() {
  const [adminKey, setAdminKey] = useState("change-me-in-production");
  const location = useLocation();

  const nav = [
    { to: "/", label: "Product Catalogue" },
    { to: "/observations", label: "Submit Observation" },
    { to: "/matching", label: "Matching Review" },
    { to: "/issues", label: "Suspicious Records" },
    { to: "/sources", label: "Data Sources" },
    { to: "/instruments", label: "Quant Instruments" },
    { to: "/experiments", label: "Experiments & Datasets" },
  ];

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-6 py-4">
          <div>
            <h1 className="text-lg font-bold text-slate-900">MarketPulse AI Console</h1>
            <p className="text-xs text-slate-500">Research & Data Governance Workspace</p>
          </div>
          <div className="flex items-center gap-2">
            <label htmlFor="admin-key" className="text-xs font-medium text-slate-600">API Key:</label>
            <input
              id="admin-key"
              type="password"
              value={adminKey}
              onChange={(e) => setAdminKey(e.target.value)}
              className="rounded border border-slate-300 px-2.5 py-1 text-xs"
            />
          </div>
        </div>
        <nav className="mx-auto flex max-w-6xl gap-4 overflow-x-auto px-6 pb-3 text-sm">
          {nav.map((item) => (
            <Link
              key={item.to}
              to={item.to}
              className={`whitespace-nowrap rounded px-3 py-1.5 font-medium ${
                location.pathname === item.to ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-100"
              }`}
            >
              {item.label}
            </Link>
          ))}
        </nav>
      </header>
      <main className="mx-auto max-w-6xl px-6 py-6">
        <Routes>
          <Route path="/" element={<ProductsPage adminKey={adminKey} />} />
          <Route path="/observations" element={<ObservationsPage adminKey={adminKey} />} />
          <Route path="/matching" element={<MatchingReviewPage adminKey={adminKey} />} />
          <Route path="/issues" element={<ValidationIssuesPage adminKey={adminKey} />} />
          <Route path="/sources" element={<DataSourcesPage />} />
          <Route path="/instruments" element={<InstrumentsPage />} />
          <Route path="/experiments" element={<ExperimentsPage />} />
        </Routes>
      </main>
    </div>
  );
}
