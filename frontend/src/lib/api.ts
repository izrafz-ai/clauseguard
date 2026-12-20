import type {
  AuditEvent,
  HealthInfo,
  Playbook,
  RedactPreviewResponse,
  ReviewResponse,
  VaultItem,
} from "./types";

export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8001";

async function parseError(res: Response): Promise<string> {
  try {
    const data = await res.json();
    if (typeof data?.detail === "string") return data.detail;
  } catch {
    // ignore
  }
  return `Request failed (${res.status})`;
}

export const api = {
  async health(): Promise<HealthInfo> {
    const res = await fetch(`${API_BASE}/api/health`, { cache: "no-store" });
    if (!res.ok) throw new Error(await parseError(res));
    return res.json();
  },
  async getPlaybooks(): Promise<Playbook[]> {
    const res = await fetch(`${API_BASE}/api/playbooks`, { cache: "no-store" });
    if (!res.ok) throw new Error(await parseError(res));
    return res.json();
  },
  async createPlaybook(body: {
    name: string;
    description: string;
    jurisdiction: string;
    rules: Playbook["rules"];
  }): Promise<Playbook> {
    const res = await fetch(`${API_BASE}/api/playbooks`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (!res.ok) throw new Error(await parseError(res));
    return res.json();
  },
  async updatePlaybook(
    id: string,
    body: {
      name: string;
      description: string;
      jurisdiction: string;
      rules: Playbook["rules"];
    }
  ): Promise<Playbook> {
    const res = await fetch(`${API_BASE}/api/playbooks/${id}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (!res.ok) throw new Error(await parseError(res));
    return res.json();
  },
  async deletePlaybook(id: string): Promise<void> {
    const res = await fetch(`${API_BASE}/api/playbooks/${id}`, { method: "DELETE" });
    if (!res.ok) throw new Error(await parseError(res));
  },
  async redactPreview(form: FormData): Promise<RedactPreviewResponse> {
    const res = await fetch(`${API_BASE}/api/review/redact-preview`, {
      method: "POST",
      body: form,
    });
    if (!res.ok) throw new Error(await parseError(res));
    return res.json();
  },
  async analyzeContract(form: FormData): Promise<ReviewResponse> {
    const res = await fetch(`${API_BASE}/api/review/analyze`, {
      method: "POST",
      body: form,
    });
    if (!res.ok) throw new Error(await parseError(res));
    return res.json();
  },
  async getAudit(): Promise<AuditEvent[]> {
    const res = await fetch(`${API_BASE}/api/audit`, { cache: "no-store" });
    if (!res.ok) throw new Error(await parseError(res));
    return res.json();
  },
  async verifyAudit(): Promise<{
    valid: boolean;
    total_events: number;
    broken_at_id: number | null;
    reason?: string;
    latest_hash?: string;
  }> {
    const res = await fetch(`${API_BASE}/api/audit/verify`, { cache: "no-store" });
    if (!res.ok) throw new Error(await parseError(res));
    return res.json();
  },
  async getVault(): Promise<VaultItem[]> {
    const res = await fetch(`${API_BASE}/api/vault`, { cache: "no-store" });
    if (!res.ok) throw new Error(await parseError(res));
    return res.json();
  },
  async deleteVaultItem(id: string): Promise<void> {
    const res = await fetch(`${API_BASE}/api/vault/${id}`, { method: "DELETE" });
    if (!res.ok) throw new Error(await parseError(res));
  },
  async shredAllVault(): Promise<{ shredded_count: number }> {
    const res = await fetch(`${API_BASE}/api/vault/shred`, { method: "POST" });
    if (!res.ok) throw new Error(await parseError(res));
    return res.json();
  },
  async pdfPostDownload(
    endpoint: string,
    form: FormData
  ): Promise<{ blob: Blob; filename: string; headers: Headers }> {
    const res = await fetch(`${API_BASE}${endpoint}`, {
      method: "POST",
      body: form,
    });
    if (!res.ok) throw new Error(await parseError(res));
    const cd = res.headers.get("Content-Disposition") || "";
    const match = cd.match(/filename="?([^"]+)"?/i);
    const filename = match ? match[1] : "output.pdf";
    return { blob: await res.blob(), filename, headers: res.headers };
  },
};

export function triggerBlobDownload(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
