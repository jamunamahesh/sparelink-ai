import React from "react";

export function BrandLogo({ size = 32, showText = true }: { size?: number; showText?: boolean }) {
  return (
    <div className="inline-flex items-center gap-2.5 select-none">
      <svg
        width={size}
        height={size}
        viewBox="0 0 40 40"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        aria-label="SpareLink AI Logo"
        className="shrink-0"
      >
        <rect width="40" height="40" rx="10" fill="#111C2E" stroke="#2563EB" strokeWidth="1.5" />
        <circle cx="20" cy="20" r="11" stroke="#3B82F6" strokeWidth="2" strokeDasharray="5 3" />
        <circle cx="20" cy="20" r="5" fill="#2563EB" />
        <path d="M20 4V9M20 31V36M4 20H9M31 20H36" stroke="#F59E0B" strokeWidth="2.2" strokeLinecap="round" />
        <circle cx="20" cy="20" r="2" fill="#FFFFFF" />
      </svg>
      {showText && (
        <div className="leading-tight">
          <div className="font-bold tracking-tight text-base text-slate-900 dark:text-white flex items-center gap-1.5">
            SpareLink <span className="text-blue-500">AI</span>
          </div>
          <div className="text-[10px] uppercase tracking-widest text-slate-500 dark:text-slate-400 font-medium">
            Recovery Network
          </div>
        </div>
      )}
    </div>
  );
}
