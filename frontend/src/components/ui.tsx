import { cva, type VariantProps } from "class-variance-authority";
import { Slot } from "@radix-ui/react-slot";
import { forwardRef, useEffect, useId, useRef } from "react";
import { cn } from "../lib/cn";

const button = cva(
  "inline-flex min-h-10 items-center justify-center gap-2 rounded-md px-3 py-2 text-sm font-semibold transition duration-ui disabled:cursor-not-allowed disabled:opacity-50",
  {
    variants: {
      variant: {
        primary: "bg-teal text-white hover:bg-[#115e59]",
        navy: "bg-navy text-white hover:bg-[#1e293b]",
        ghost: "bg-white text-ink border border-line hover:bg-mist",
        danger: "bg-[#B91C1C] text-white hover:bg-[#991b1b]",
      },
    },
    defaultVariants: { variant: "primary" },
  },
);

export const Button = forwardRef<
  HTMLButtonElement,
  React.ButtonHTMLAttributes<HTMLButtonElement> & VariantProps<typeof button> & { asChild?: boolean }
>(function Button({ className, variant, asChild, ...props }, ref) {
  const Comp = asChild ? Slot : "button";
  return <Comp ref={ref} className={cn(button({ variant }), className)} {...props} />;
});

export function Card({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("rounded-xl border border-line bg-white shadow-card", className)} {...props} />;
}

export function Badge({ tone, children }: { tone: string; children: React.ReactNode }) {
  const tones: Record<string, string> = {
    low: "bg-emerald-50 text-emerald-800 ring-emerald-200",
    APPROVE: "bg-emerald-50 text-emerald-800 ring-emerald-200",
    stable: "bg-emerald-50 text-emerald-800 ring-emerald-200",
    medium: "bg-amber-50 text-amber-900 ring-amber-200",
    REVIEW: "bg-amber-50 text-amber-900 ring-amber-200",
    moderate: "bg-amber-50 text-amber-900 ring-amber-200",
    high: "bg-orange-50 text-orange-900 ring-orange-200",
    critical: "bg-red-50 text-red-800 ring-red-200",
    DECLINE: "bg-red-50 text-red-800 ring-red-200",
    significant: "bg-red-50 text-red-800 ring-red-200",
    unknown: "bg-slate-100 text-slate-700 ring-slate-200",
  };
  return (
    <span className={cn("inline-flex items-center rounded-full px-2 py-0.5 text-xs font-semibold ring-1 ring-inset", tones[tone] || tones.unknown)}>
      {children}
    </span>
  );
}

export function Field({ label, children, hint }: { label: string; children: React.ReactNode; hint?: string }) {
  return (
    <label className="block text-sm">
      <span className="mb-1 block font-medium text-ink">{label}</span>
      {children}
      {hint && <span className="mt-1 block text-xs leading-5 text-slate-500">{hint}</span>}
    </label>
  );
}

export function TextInput(props: React.InputHTMLAttributes<HTMLInputElement>) {
  return <input {...props} className={cn("w-full rounded-md border border-line bg-white px-3 py-2 text-sm text-ink", props.className)} />;
}

export function Select(props: React.SelectHTMLAttributes<HTMLSelectElement>) {
  return <select {...props} className={cn("w-full rounded-md border border-line bg-white px-3 py-2 text-sm text-ink", props.className)} />;
}

export function PageHeader({ eyebrow, title, lede, action }: { eyebrow?: string; title: string; lede: string; action?: React.ReactNode }) {
  return (
    <header className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
      <div className="max-w-3xl">
        {eyebrow && <p className="text-sm font-medium text-teal">{eyebrow}</p>}
        <h1 className="text-[1.75rem] font-semibold leading-tight text-ink sm:text-[2rem]">{title}</h1>
        <p className="mt-2 text-base leading-relaxed text-slate-600">{lede}</p>
      </div>
      {action}
    </header>
  );
}

export function Kpi({ label, value, note, icon }: { label: string; value: string; note?: string; icon?: React.ReactNode }) {
  return (
    <Card className="p-4" data-kpi="true">
      <div className="flex items-center justify-between gap-3">
        <p className="text-sm font-medium text-slate-600">{label}</p>
        {icon && <span className="text-teal" aria-hidden="true">{icon}</span>}
      </div>
      <p className="mt-3 text-[2rem] font-semibold leading-none tabular text-ink">{value}</p>
      {note && <p className="mt-3 text-sm leading-relaxed text-slate-500">{note}</p>}
    </Card>
  );
}

export function Disclosure({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <details className="rounded-xl border border-line bg-white">
      <summary className="cursor-pointer list-none px-4 py-3 text-sm font-semibold text-ink marker:content-none [&::-webkit-details-marker]:hidden">
        <span className="mr-2 text-teal" aria-hidden="true">+</span>
        {title}
      </summary>
      <div className="border-t border-line px-4 py-3 text-sm">{children}</div>
    </details>
  );
}

export function State({
  loading,
  error,
  empty,
  emptyLabel,
  onRetry,
  children,
}: {
  loading?: boolean;
  error?: Error | null;
  empty?: boolean;
  emptyLabel?: string;
  onRetry?: () => void;
  children: React.ReactNode;
}) {
  if (loading) {
    return (
      <div role="status" className="mt-4 space-y-3" aria-busy="true">
        <p className="text-sm text-slate-600">Loading from the API…</p>
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <div className="h-28 animate-pulse rounded-xl bg-mist" />
          <div className="h-28 animate-pulse rounded-xl bg-mist" />
          <div className="hidden h-28 animate-pulse rounded-xl bg-mist sm:block" />
          <div className="hidden h-28 animate-pulse rounded-xl bg-mist xl:block" />
        </div>
      </div>
    );
  }
  if (error) {
    return (
      <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800" role="alert">
        <p>{error.message}</p>
        {onRetry && (
          <button type="button" className="mt-2 min-h-10 font-semibold text-red-900 underline" onClick={onRetry}>
            Try again
          </button>
        )}
      </div>
    );
  }
  if (empty) return <p className="text-sm text-slate-600">{emptyLabel || "Nothing here yet."}</p>;
  return <>{children}</>;
}

export function ConfirmDialog({
  title,
  body,
  confirmLabel,
  busy,
  onConfirm,
  onCancel,
}: {
  title: string;
  body: string;
  confirmLabel: string;
  busy?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  const titleId = useId();
  const cancelRef = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    cancelRef.current?.focus();
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onCancel();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onCancel]);
  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-slate-900/40 p-4">
      <div role="dialog" aria-modal="true" aria-labelledby={titleId} className="w-full max-w-md rounded-xl border border-line bg-white p-5 shadow-card">
        <h2 id={titleId} className="font-serif text-xl text-ink">
          {title}
        </h2>
        <p className="mt-2 text-sm leading-6 text-slate-600">{body}</p>
        <div className="mt-4 flex justify-end gap-2">
          <Button ref={cancelRef} type="button" variant="ghost" onClick={onCancel}>
            Cancel
          </Button>
          <Button type="button" variant="danger" disabled={busy} onClick={onConfirm}>
            {busy ? "Working…" : confirmLabel}
          </Button>
        </div>
      </div>
    </div>
  );
}
