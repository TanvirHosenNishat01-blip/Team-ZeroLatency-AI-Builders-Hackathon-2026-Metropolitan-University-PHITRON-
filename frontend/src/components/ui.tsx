import { cva, type VariantProps } from "class-variance-authority";
import { Slot } from "@radix-ui/react-slot";
import { cn } from "../lib/cn";

const button = cva(
  "inline-flex items-center justify-center gap-2 rounded-md px-3 py-2 text-sm font-semibold transition disabled:cursor-not-allowed disabled:opacity-50",
  {
    variants: {
      variant: {
        primary: "bg-teal text-white hover:bg-[#115e59]",
        navy: "bg-navy text-white hover:bg-[#16344d]",
        ghost: "bg-white text-ink border border-line hover:bg-mist",
        danger: "bg-[#B42318] text-white hover:bg-[#8f1c14]",
      },
    },
    defaultVariants: { variant: "primary" },
  },
);

export function Button({
  className,
  variant,
  asChild,
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & VariantProps<typeof button> & { asChild?: boolean }) {
  const Comp = asChild ? Slot : "button";
  return <Comp className={cn(button({ variant }), className)} {...props} />;
}

export function Card({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("rounded-xl border border-line bg-white shadow-sm", className)} {...props} />;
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

export function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className="block text-sm">
      <span className="mb-1 block font-medium text-ink">{label}</span>
      {children}
    </label>
  );
}

export function TextInput(props: React.InputHTMLAttributes<HTMLInputElement>) {
  return <input {...props} className={cn("w-full rounded-md border border-line bg-white px-3 py-2 text-sm", props.className)} />;
}

export function Select(props: React.SelectHTMLAttributes<HTMLSelectElement>) {
  return <select {...props} className={cn("w-full rounded-md border border-line bg-white px-3 py-2 text-sm", props.className)} />;
}

export function State({ loading, error, empty, children }: { loading?: boolean; error?: Error | null; empty?: boolean; children: React.ReactNode }) {
  if (loading) return <p className="text-sm text-slate-600">Loading from the API…</p>;
  if (error) return <p className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-800" role="alert">{error.message}</p>;
  if (empty) return <p className="text-sm text-slate-600">Nothing here yet.</p>;
  return <>{children}</>;
}
