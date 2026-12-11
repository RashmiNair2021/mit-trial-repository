// shadcn/ui-style primitives (copied-in components, Tailwind + cva).
import { cva, type VariantProps } from "class-variance-authority";
import { forwardRef, useState, type ButtonHTMLAttributes, type HTMLAttributes, type InputHTMLAttributes, type ReactNode,
  type SelectHTMLAttributes, type TextareaHTMLAttributes } from "react";
import { cn } from "@/lib/utils";
import { AlertTriangle, CheckCircle2, Info, Loader2, X } from "lucide-react";

const buttonVariants = cva(
  "inline-flex items-center justify-center gap-2 rounded-lg text-sm font-semibold transition-colors disabled:pointer-events-none disabled:opacity-50",
  {
    variants: {
      variant: {
        primary: "bg-teal-600 text-white hover:bg-teal-700",
        navy: "bg-navy-800 text-white hover:bg-navy-900",
        outline: "border border-slate-300 bg-white text-navy-800 hover:bg-slate-50",
        ghost: "text-navy-700 hover:bg-slate-100",
        danger: "bg-red-600 text-white hover:bg-red-700",
        link: "text-teal-700 underline-offset-4 hover:underline px-0",
      },
      size: { sm: "h-8 px-3", md: "h-10 px-4", lg: "h-12 px-6 text-base" },
    },
    defaultVariants: { variant: "primary", size: "md" },
  },
);
export type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & VariantProps<typeof buttonVariants> & { loading?: boolean };
export const Button = forwardRef<HTMLButtonElement, ButtonProps>(({ className, variant, size, loading, children, ...p }, ref) => (
  <button ref={ref} className={cn(buttonVariants({ variant, size }), className)} disabled={loading || p.disabled} {...p}>
    {loading && <Loader2 className="h-4 w-4 animate-spin" aria-hidden />}
    {children}
  </button>
));
Button.displayName = "Button";
export { buttonVariants };

export const Card = ({ className, ...p }: HTMLAttributes<HTMLDivElement>) => (
  <div className={cn("rounded-xl border border-slate-200 bg-white shadow-sm", className)} {...p} />
);
export const CardHeader = ({ className, ...p }: HTMLAttributes<HTMLDivElement>) => (
  <div className={cn("flex items-start justify-between gap-3 border-b border-slate-100 px-5 py-4", className)} {...p} />
);
export const CardTitle = ({ className, ...p }: HTMLAttributes<HTMLHeadingElement>) => (
  <h2 className={cn("text-base font-semibold text-navy-900", className)} {...p} />
);
export const CardBody = ({ className, ...p }: HTMLAttributes<HTMLDivElement>) => <div className={cn("px-5 py-4", className)} {...p} />;

const badgeVariants = cva("inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold whitespace-nowrap", {
  variants: {
    tone: {
      teal: "bg-teal-50 text-teal-700 ring-1 ring-teal-100",
      amber: "bg-amberx-50 text-amberx-700 ring-1 ring-amberx-100",
      slate: "bg-slate-100 text-slate-700 ring-1 ring-slate-200",
      navy: "bg-navy-50 text-navy-700 ring-1 ring-navy-100",
      red: "bg-red-50 text-red-700 ring-1 ring-red-100",
      demo: "bg-amberx-100 text-amberx-700",
    },
  },
  defaultVariants: { tone: "slate" },
});
export const Badge = ({ className, tone, ...p }: HTMLAttributes<HTMLSpanElement> & VariantProps<typeof badgeVariants>) => (
  <span className={cn(badgeVariants({ tone }), className)} {...p} />
);

export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(({ className, ...p }, ref) => (
  <input ref={ref} className={cn("h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm placeholder:text-slate-400 focus:border-teal-500", className)} {...p} />
));
Input.displayName = "Input";
export const Textarea = forwardRef<HTMLTextAreaElement, TextareaHTMLAttributes<HTMLTextAreaElement>>(({ className, ...p }, ref) => (
  <textarea ref={ref} className={cn("w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-teal-500", className)} {...p} />
));
Textarea.displayName = "Textarea";
export const Select = forwardRef<HTMLSelectElement, SelectHTMLAttributes<HTMLSelectElement>>(({ className, ...p }, ref) => (
  <select ref={ref} className={cn("h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm focus:border-teal-500", className)} {...p} />
));
Select.displayName = "Select";

export function Field({ label, htmlFor, hint, children }: { label: string; htmlFor?: string; hint?: string; children: ReactNode }) {
  return (
    <div>
      <label className="label" htmlFor={htmlFor}>{label}</label>
      {children}
      {hint && <p className="mt-1 text-xs text-slate-500">{hint}</p>}
    </div>
  );
}

export function Checkbox({ label, checked, onChange, id }: { label: ReactNode; checked: boolean; onChange: (v: boolean) => void; id?: string }) {
  return (
    <label className="flex cursor-pointer items-start gap-2 text-sm" htmlFor={id}>
      <input id={id} type="checkbox" className="mt-0.5 h-4 w-4 rounded border-slate-300 accent-teal-600" checked={checked}
        onChange={(e) => onChange(e.target.checked)} />
      <span>{label}</span>
    </label>
  );
}

export function Chip({ active, onClick, children }: { active: boolean; onClick: () => void; children: ReactNode }) {
  return (
    <button type="button" onClick={onClick} aria-pressed={active}
      className={cn("rounded-full border px-3 py-1.5 text-sm transition-colors",
        active ? "border-teal-600 bg-teal-50 font-semibold text-teal-700" : "border-slate-300 bg-white text-navy-700 hover:border-teal-400")}>
      {children}
    </button>
  );
}

export function Alert({ tone = "info", title, children, onClose }: { tone?: "info" | "success" | "warning" | "error"; title?: string; children?: ReactNode; onClose?: () => void }) {
  const styles = { info: "border-navy-100 bg-navy-50 text-navy-800", success: "border-teal-100 bg-teal-50 text-teal-700",
    warning: "border-amberx-100 bg-amberx-50 text-amberx-700", error: "border-red-200 bg-red-50 text-red-700" }[tone];
  const Icon = { info: Info, success: CheckCircle2, warning: AlertTriangle, error: AlertTriangle }[tone];
  return (
    <div role={tone === "error" ? "alert" : "status"} className={cn("flex gap-3 rounded-lg border px-4 py-3 text-sm", styles)}>
      <Icon className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
      <div className="flex-1">{title && <p className="font-semibold">{title}</p>}{children}</div>
      {onClose && <button onClick={onClose} aria-label="Dismiss"><X className="h-4 w-4" /></button>}
    </div>
  );
}

export const Spinner = ({ label = "Loading…" }: { label?: string }) => (
  <div className="flex items-center gap-2 py-8 text-sm text-slate-500" role="status"><Loader2 className="h-4 w-4 animate-spin" />{label}</div>
);

export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="rounded-xl border border-dashed border-slate-300 bg-white px-6 py-10 text-center">
      <p className="font-semibold text-navy-800">{title}</p>
      {children && <div className="mt-2 text-sm text-slate-500">{children}</div>}
    </div>
  );
}

export function Tabs({ tabs, value, onChange }: { tabs: { value: string; label: ReactNode }[]; value: string; onChange: (v: string) => void }) {
  return (
    <div role="tablist" className="flex flex-wrap gap-1 rounded-lg bg-slate-100 p-1">
      {tabs.map((t) => (
        <button key={t.value} role="tab" aria-selected={value === t.value} onClick={() => onChange(t.value)}
          className={cn("rounded-md px-3 py-1.5 text-sm font-medium", value === t.value ? "bg-white text-navy-900 shadow-sm" : "text-slate-600 hover:text-navy-800")}>
          {t.label}
        </button>
      ))}
    </div>
  );
}

export function Modal({ open, onClose, title, children, wide }: { open: boolean; onClose: () => void; title: string; children: ReactNode; wide?: boolean }) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-navy-900/40 p-4" role="dialog" aria-modal="true" aria-label={title}
      onClick={(e) => e.target === e.currentTarget && onClose()}>
      <div className={cn("mt-10 w-full rounded-xl bg-white shadow-xl", wide ? "max-w-4xl" : "max-w-lg")}>
        <div className="flex items-center justify-between border-b px-5 py-3">
          <h2 className="font-semibold">{title}</h2>
          <button onClick={onClose} aria-label="Close"><X className="h-5 w-5" /></button>
        </div>
        <div className="max-h-[75vh] overflow-y-auto p-5">{children}</div>
      </div>
    </div>
  );
}

export function useAsync<T>() {
  const [state, set] = useState<{ loading: boolean; error: string | null; data: T | null }>({ loading: false, error: null, data: null });
  const run = async (fn: () => Promise<T>) => {
    set((s) => ({ ...s, loading: true, error: null }));
    try { const data = await fn(); set({ loading: false, error: null, data }); return data; }
    catch (e) { set((s) => ({ ...s, loading: false, error: (e as Error).message })); return null; }
  };
  return { ...state, run, setData: (data: T | null) => set((s) => ({ ...s, data })) };
}
