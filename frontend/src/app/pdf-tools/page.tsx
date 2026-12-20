"use client";

import React, { useState } from "react";
import {
  ArrowDown,
  ArrowUp,
  Download,
  Eraser,
  FilePlus2,
  Loader2,
  Lock,
  RefreshCw,
  Scissors,
  ShieldCheck,
  Trash2,
} from "lucide-react";
import { api, triggerBlobDownload } from "@/lib/api";

type ToolTab = "merge" | "organize" | "redact" | "convert" | "sanitize";

const TABS: { id: ToolTab; label: string; icon: React.ElementType }[] = [
  { id: "merge", label: "Merge PDFs", icon: FilePlus2 },
  { id: "organize", label: "Edit & Organize", icon: Scissors },
  { id: "redact", label: "True Redact", icon: Eraser },
  { id: "convert", label: "Convert", icon: RefreshCw },
  { id: "sanitize", label: "Sanitize & Lock", icon: Lock },
];

export default function PdfToolsPage() {
  const [tab, setTab] = useState<ToolTab>("merge");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ kind: "ok" | "err"; text: string } | null>(null);

  // Merge state
  const [mergeFiles, setMergeFiles] = useState<File[]>([]);

  // Organize state
  const [orgFile, setOrgFile] = useState<File | null>(null);
  const [keepPages, setKeepPages] = useState("");
  const [deletePages, setDeletePages] = useState("");
  const [rotateDeg, setRotateDeg] = useState(0);
  const [watermarkText, setWatermarkText] = useState("CONFIDENTIAL");
  const [addPageNumbers, setAddPageNumbers] = useState(true);

  // Redact state
  const [redactFile, setRedactFile] = useState<File | null>(null);
  const [redactTerms, setRedactTerms] = useState("");
  const [redactEmails, setRedactEmails] = useState(true);
  const [redactPhones, setRedactPhones] = useState(true);
  const [redactMykad, setRedactMykad] = useState(true);

  // Convert state
  const [convFiles, setConvFiles] = useState<File[]>([]);
  const [convTarget, setConvTarget] = useState("pdf");

  // Sanitize state
  const [sanFile, setSanFile] = useState<File | null>(null);
  const [sanPassword, setSanPassword] = useState("");

  const runAction = async (fn: () => Promise<string>) => {
    setBusy(true);
    setMessage(null);
    try {
      const okMsg = await fn();
      setMessage({ kind: "ok", text: okMsg });
    } catch (err) {
      setMessage({ kind: "err", text: err instanceof Error ? err.message : "Operation failed." });
    } finally {
      setBusy(false);
    }
  };

  const moveMerge = (idx: number, dir: -1 | 1) => {
    const next = [...mergeFiles];
    const target = idx + dir;
    if (target < 0 || target >= next.length) return;
    [next[idx], next[target]] = [next[target], next[idx]];
    setMergeFiles(next);
  };

  return (
    <div className="mx-auto max-w-5xl space-y-6 px-4 py-8 sm:px-8">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
            Local PDF Toolkit
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Merge, split, rotate, watermark, permanently redact, convert, and sanitize confidential PDFs without touching external websites.
          </p>
        </div>
        <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-800">
          <ShieldCheck className="h-3.5 w-3.5" /> 100% Local • Zero Cloud Upload
        </span>
      </div>

      {/* Tabs */}
      <div className="flex flex-wrap gap-1.5 rounded-xl border border-slate-200 bg-white p-1.5">
        {TABS.map((t) => {
          const Icon = t.icon;
          const active = tab === t.id;
          return (
            <button
              key={t.id}
              onClick={() => {
                setTab(t.id);
                setMessage(null);
              }}
              className={`inline-flex shrink-0 items-center gap-2 rounded-lg px-3.5 py-2 text-sm font-semibold transition ${
                active ? "bg-indigo-700 text-white shadow-xs" : "text-slate-600 hover:bg-slate-100"
              }`}
            >
              <Icon className="h-4 w-4" />
              {t.label}
            </button>
          );
        })}
      </div>

      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
        {tab === "merge" && (
          <div className="space-y-4">
            <h2 className="text-base font-bold text-slate-900">Merge Multiple PDFs</h2>
            <input
              type="file"
              accept=".pdf"
              multiple
              onChange={(e) => setMergeFiles((prev) => [...prev, ...Array.from(e.target.files || [])])}
              className="block w-full text-sm text-slate-600 file:mr-4 file:rounded-lg file:border-0 file:bg-indigo-50 file:px-4 file:py-2 file:text-sm file:font-semibold file:text-indigo-700 hover:file:bg-indigo-100"
            />
            {mergeFiles.length > 0 && (
              <ul className="divide-y divide-slate-100 rounded-xl border border-slate-200">
                {mergeFiles.map((f, i) => (
                  <li key={`${f.name}-${i}`} className="flex items-center justify-between px-4 py-2.5 text-sm">
                    <span className="truncate font-medium text-slate-800">
                      {i + 1}. {f.name} <span className="text-xs text-slate-400">({(f.size / 1024).toFixed(1)} KB)</span>
                    </span>
                    <div className="flex gap-1">
                      <button type="button" onClick={() => moveMerge(i, -1)} className="rounded p-1 hover:bg-slate-100"><ArrowUp className="h-4 w-4" /></button>
                      <button type="button" onClick={() => moveMerge(i, 1)} className="rounded p-1 hover:bg-slate-100"><ArrowDown className="h-4 w-4" /></button>
                      <button type="button" onClick={() => setMergeFiles(mergeFiles.filter((_, j) => j !== i))} className="rounded p-1 text-rose-600 hover:bg-rose-50"><Trash2 className="h-4 w-4" /></button>
                    </div>
                  </li>
                ))}
              </ul>
            )}
            <button
              disabled={busy || mergeFiles.length < 2}
              onClick={() =>
                runAction(async () => {
                  const fd = new FormData();
                  mergeFiles.forEach((f) => fd.append("files", f));
                  const { blob, filename } = await api.pdfPostDownload("/api/pdf/merge", fd);
                  triggerBlobDownload(blob, filename);
                  return `Merged ${mergeFiles.length} PDFs locally → downloaded ${filename}`;
                })
              }
              className="inline-flex items-center gap-2 rounded-lg bg-indigo-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-800 disabled:opacity-50"
            >
              {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Download className="h-4 w-4" />}
              Merge &amp; Download
            </button>
          </div>
        )}

        {tab === "organize" && (
          <div className="space-y-4">
            <h2 className="text-base font-bold text-slate-900">Split, Delete, Rotate, Watermark &amp; Number Pages</h2>
            <input
              type="file"
              accept=".pdf"
              onChange={(e) => setOrgFile(e.target.files?.[0] || null)}
              className="block w-full text-sm text-slate-600 file:mr-4 file:rounded-lg file:border-0 file:bg-indigo-50 file:px-4 file:py-2 file:text-sm file:font-semibold file:text-indigo-700"
            />
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-600">Keep / Reorder Pages (optional)</label>
                <input value={keepPages} onChange={(e) => setKeepPages(e.target.value)} placeholder="e.g. 1-3, 5" className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-600">Delete Pages (optional)</label>
                <input value={deletePages} onChange={(e) => setDeletePages(e.target.value)} placeholder="e.g. 2, 4" className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-600">Rotate All Pages</label>
                <select value={rotateDeg} onChange={(e) => setRotateDeg(Number(e.target.value))} className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm">
                  <option value={0}>No rotation (0°)</option>
                  <option value={90}>90° Clockwise</option>
                  <option value={180}>180°</option>
                  <option value={270}>270° (90° CCW)</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-600">Watermark Stamp (blank for none)</label>
                <input value={watermarkText} onChange={(e) => setWatermarkText(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
              </div>
            </div>
            <label className="flex items-center gap-2 text-sm text-slate-700">
              <input type="checkbox" checked={addPageNumbers} onChange={(e) => setAddPageNumbers(e.target.checked)} className="h-4 w-4 accent-indigo-700" />
              Stamp footer page numbers (Page X of Y)
            </label>
            <button
              disabled={busy || !orgFile}
              onClick={() =>
                runAction(async () => {
                  const fd = new FormData();
                  fd.append("file", orgFile!);
                  fd.append("keep_pages", keepPages);
                  fd.append("delete_pages", deletePages);
                  fd.append("rotate_deg", String(rotateDeg));
                  fd.append("watermark_text", watermarkText);
                  fd.append("add_page_numbers", String(addPageNumbers));
                  const { blob, filename } = await api.pdfPostDownload("/api/pdf/organize", fd);
                  triggerBlobDownload(blob, filename);
                  return `Edited PDF saved locally → downloaded ${filename}`;
                })
              }
              className="inline-flex items-center gap-2 rounded-lg bg-indigo-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-800 disabled:opacity-50"
            >
              {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Download className="h-4 w-4" />}
              Apply Edits &amp; Download
            </button>
          </div>
        )}

        {tab === "redact" && (
          <div className="space-y-4">
            <h2 className="text-base font-bold text-slate-900">Permanent Byte-Level Redaction</h2>
            <p className="text-xs text-slate-600">
              Uses PyMuPDF <code>apply_redactions()</code> to permanently strip underlying text and image pixels — redacted strings cannot be copy-pasted or extracted afterward. Also scrubs PDF metadata automatically.
            </p>
            <input
              type="file"
              accept=".pdf"
              onChange={(e) => setRedactFile(e.target.files?.[0] || null)}
              className="block w-full text-sm text-slate-600 file:mr-4 file:rounded-lg file:border-0 file:bg-indigo-50 file:px-4 file:py-2 file:text-sm file:font-semibold file:text-indigo-700"
            />
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-600">Exact Phrases / Names to Redact (comma or newline separated)</label>
              <textarea
                rows={3}
                value={redactTerms}
                onChange={(e) => setRedactTerms(e.target.value)}
                placeholder="Project Falcon, 880102-14-5521, Acme Sdn Bhd"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div className="flex flex-wrap gap-5 text-sm text-slate-700">
              <label className="flex items-center gap-2"><input type="checkbox" checked={redactEmails} onChange={(e) => setRedactEmails(e.target.checked)} className="h-4 w-4 accent-indigo-700" /> Auto-redact Emails</label>
              <label className="flex items-center gap-2"><input type="checkbox" checked={redactPhones} onChange={(e) => setRedactPhones(e.target.checked)} className="h-4 w-4 accent-indigo-700" /> Auto-redact Phone Numbers</label>
              <label className="flex items-center gap-2"><input type="checkbox" checked={redactMykad} onChange={(e) => setRedactMykad(e.target.checked)} className="h-4 w-4 accent-indigo-700" /> Auto-redact MyKad / NRIC</label>
            </div>
            <button
              disabled={busy || !redactFile}
              onClick={() =>
                runAction(async () => {
                  const fd = new FormData();
                  fd.append("file", redactFile!);
                  fd.append("terms", redactTerms);
                  fd.append("redact_emails", String(redactEmails));
                  fd.append("redact_phones", String(redactPhones));
                  fd.append("redact_mykad", String(redactMykad));
                  const { blob, filename, headers } = await api.pdfPostDownload("/api/pdf/redact", fd);
                  triggerBlobDownload(blob, filename);
                  const hits = headers.get("X-ClauseGuard-Redactions") || "0";
                  return `Permanently redacted ${hits} region(s) & scrubbed metadata → downloaded ${filename}`;
                })
              }
              className="inline-flex items-center gap-2 rounded-lg bg-rose-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-rose-800 disabled:opacity-50"
            >
              {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Eraser className="h-4 w-4" />}
              Redact Permanently &amp; Download
            </button>
          </div>
        )}

        {tab === "convert" && (
          <div className="space-y-4">
            <h2 className="text-base font-bold text-slate-900">Convert Documents &amp; Images Locally</h2>
            <p className="text-xs text-slate-600">
              Convert <code>DOCX / TXT / MD / PNG / JPG</code> → <strong>PDF</strong>, or convert a <strong>PDF</strong> → <code>TXT / MD / DOCX / PNG ZIP</code>.
            </p>
            <input
              type="file"
              accept=".pdf,.docx,.txt,.md,.png,.jpg,.jpeg"
              multiple
              onChange={(e) => setConvFiles(Array.from(e.target.files || []))}
              className="block w-full text-sm text-slate-600 file:mr-4 file:rounded-lg file:border-0 file:bg-indigo-50 file:px-4 file:py-2 file:text-sm file:font-semibold file:text-indigo-700"
            />
            {convFiles.length > 0 && (
              <p className="text-xs text-slate-500">Selected: {convFiles.map((f) => f.name).join(", ")}</p>
            )}
            <div className="max-w-xs">
              <label className="mb-1 block text-xs font-semibold text-slate-600">Output Format</label>
              <select value={convTarget} onChange={(e) => setConvTarget(e.target.value)} className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm">
                <option value="pdf">To PDF (from DOCX, TXT, MD, PNG, JPG)</option>
                <option value="docx">PDF → DOCX (Word)</option>
                <option value="md">PDF → Markdown (.md)</option>
                <option value="txt">PDF → Plain Text (.txt)</option>
                <option value="png_zip">PDF → PNG Pages (.zip)</option>
              </select>
            </div>
            <button
              disabled={busy || convFiles.length === 0}
              onClick={() =>
                runAction(async () => {
                  const fd = new FormData();
                  convFiles.forEach((f) => fd.append("files", f));
                  fd.append("target_format", convTarget);
                  const { blob, filename } = await api.pdfPostDownload("/api/pdf/convert", fd);
                  triggerBlobDownload(blob, filename);
                  return `Converted locally → downloaded ${filename}`;
                })
              }
              className="inline-flex items-center gap-2 rounded-lg bg-indigo-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-800 disabled:opacity-50"
            >
              {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <RefreshCw className="h-4 w-4" />}
              Convert &amp; Download
            </button>
          </div>
        )}

        {tab === "sanitize" && (
          <div className="space-y-4">
            <h2 className="text-base font-bold text-slate-900">Sanitize Threats &amp; AES-256 Password Lock</h2>
            <p className="text-xs text-slate-600">
              Strips hidden metadata (author, company, XMP history), embedded attachments, JavaScript, and auto-open actions. Optionally encrypts the output PDF with AES-256 password protection.
            </p>
            <input
              type="file"
              accept=".pdf"
              onChange={(e) => setSanFile(e.target.files?.[0] || null)}
              className="block w-full text-sm text-slate-600 file:mr-4 file:rounded-lg file:border-0 file:bg-indigo-50 file:px-4 file:py-2 file:text-sm file:font-semibold file:text-indigo-700"
            />
            <div className="max-w-sm">
              <label className="mb-1 block text-xs font-semibold text-slate-600">Optional AES-256 Password</label>
              <input
                type="password"
                value={sanPassword}
                onChange={(e) => setSanPassword(e.target.value)}
                placeholder="Leave blank to sanitize without password"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <button
              disabled={busy || !sanFile}
              onClick={() =>
                runAction(async () => {
                  const fd = new FormData();
                  fd.append("file", sanFile!);
                  fd.append("password", sanPassword);
                  const { blob, filename, headers } = await api.pdfPostDownload("/api/pdf/sanitize", fd);
                  triggerBlobDownload(blob, filename);
                  const meta = headers.get("X-ClauseGuard-Meta-Removed") || "0";
                  const act = headers.get("X-ClauseGuard-Actions-Removed") || "0";
                  const enc = headers.get("X-ClauseGuard-Encrypted") === "1" ? " + AES-256 locked" : "";
                  return `Sanitized (${meta} metadata fields & ${act} actions/JS stripped${enc}) → downloaded ${filename}`;
                })
              }
              className="inline-flex items-center gap-2 rounded-lg bg-indigo-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-800 disabled:opacity-50"
            >
              {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Lock className="h-4 w-4" />}
              Sanitize &amp; Download
            </button>
          </div>
        )}

        {message && (
          <div
            className={`mt-5 rounded-lg border px-4 py-3 text-sm ${
              message.kind === "ok"
                ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                : "border-rose-200 bg-rose-50 text-rose-800"
            }`}
          >
            {message.text}
          </div>
        )}
      </div>
    </div>
  );
}
