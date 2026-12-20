"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BookOpenCheck,
  FileSearch,
  Files,
  History,
  Lock,
  ShieldCheck,
} from "lucide-react";

const NAV_ITEMS = [
  { href: "/", label: "Contract Review", icon: FileSearch },
  { href: "/pdf-tools", label: "Local PDF Tools", icon: Files },
  { href: "/playbooks", label: "Policy Playbooks", icon: BookOpenCheck },
  { href: "/audit", label: "Audit Log", icon: History },
  { href: "/settings", label: "Security & Vault", icon: Lock },
];

export function Sidebar() {
  const pathname = usePathname();
  return (
    <aside className="flex w-full shrink-0 flex-col border-b border-slate-200 bg-white lg:w-64 lg:border-r lg:border-b-0">
      <div className="flex items-center gap-3 px-5 py-5">
        <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-700 text-white shadow-sm">
          <ShieldCheck className="h-5 w-5" />
        </div>
        <div>
          <div className="text-sm font-bold tracking-tight text-slate-900">
            ClauseGuard
          </div>
          <div className="text-[11px] font-medium text-slate-500">
            Confidential Legal Ops
          </div>
        </div>
      </div>

      <nav className="flex flex-wrap gap-1 px-3 pb-3 lg:flex-col lg:pb-0">
        {NAV_ITEMS.map((item) => {
          const active =
            item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
          const Icon = item.icon;
          return (
            <Link
              key={item.href}
              href={item.href}
              className={`flex items-center gap-2.5 whitespace-nowrap rounded-lg px-3 py-2 text-sm font-medium transition ${
                active
                  ? "bg-indigo-50 text-indigo-800"
                  : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
              }`}
            >
              <Icon className={`h-4 w-4 ${active ? "text-indigo-700" : "text-slate-400"}`} />
              {item.label}
            </Link>
          );
        })}
      </nav>

      <div className="mt-auto hidden p-4 lg:block">
        <div className="rounded-xl border border-emerald-200 bg-emerald-50/70 p-3.5 text-xs">
          <div className="flex items-center gap-1.5 font-semibold text-emerald-900">
            <Lock className="h-3.5 w-3.5" /> Zero-Retention Default
          </div>
          <p className="mt-1 leading-relaxed text-emerald-800/90">
            PDF tools run 100% locally. Redacted Cloud AI masks PII before Gemini calls and wipes temp files after review.
          </p>
        </div>
      </div>
    </aside>
  );
}
