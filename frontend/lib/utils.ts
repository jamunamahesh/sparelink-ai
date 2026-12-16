import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatINR(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "₹0";
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(value);
}

export function formatMinutes(minutes: number | null | undefined): string {
  if (minutes === null || minutes === undefined) return "--";
  if (minutes < 60) return `${minutes} min`;
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  return m > 0 ? `${h}h ${m}m` : `${h}h`;
}

export function formatStopwatch(seconds: number): string {
  const s = Math.max(0, Math.floor(seconds));
  const hrs = Math.floor(s / 3600);
  const mins = Math.floor((s % 3600) / 60);
  const secs = s % 60;
  return [hrs, mins, secs].map((v) => String(v).padStart(2, "0")).join(":");
}

export const STATUS_COLORS: Record<string, string> = {
  CREATED: "bg-slate-500/20 text-slate-300 border-slate-500/40",
  IDENTIFICATION_REVIEW: "bg-amber-500/20 text-amber-300 border-amber-500/40",
  DISCOVERY: "bg-blue-500/20 text-blue-300 border-blue-500/40",
  PLAN_GENERATED: "bg-blue-500/20 text-blue-300 border-blue-500/40",
  TECHNICAL_APPROVAL: "bg-amber-500/20 text-amber-300 border-amber-500/40",
  PROCUREMENT_APPROVAL: "bg-amber-500/20 text-amber-300 border-amber-500/40",
  REAPPROVAL_REQUIRED: "bg-red-500/20 text-red-300 border-red-500/40",
  REPLANNING: "bg-amber-500/20 text-amber-300 border-amber-500/40",
  RESERVED: "bg-emerald-500/20 text-emerald-300 border-emerald-500/40",
  DISPATCHED: "bg-blue-500/20 text-blue-300 border-blue-500/40",
  IN_TRANSIT: "bg-blue-500/20 text-blue-300 border-blue-500/40",
  DELIVERED: "bg-emerald-500/20 text-emerald-300 border-emerald-500/40",
  INSTALLED: "bg-emerald-500/20 text-emerald-300 border-emerald-500/40",
  RESOLVED: "bg-emerald-500/20 text-emerald-300 border-emerald-500/40",
  PARTIALLY_FULFILLED: "bg-amber-500/20 text-amber-300 border-amber-500/40",
  NO_FEASIBLE_PLAN: "bg-red-500/20 text-red-300 border-red-500/40",
  CANCELLED: "bg-red-500/20 text-red-300 border-red-500/40",
  EXACT_VERIFIED_MATCH: "bg-emerald-500/20 text-emerald-300 border-emerald-500/40",
  POTENTIAL_EQUIVALENT: "bg-amber-500/20 text-amber-300 border-amber-500/40",
  INSUFFICIENT_INFO: "bg-slate-500/20 text-slate-300 border-slate-500/40",
  INCOMPATIBLE: "bg-red-500/20 text-red-300 border-red-500/40",
};
