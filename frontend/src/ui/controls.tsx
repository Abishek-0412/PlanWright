import { TriangleAlert } from "lucide-react";
import { useEffect, useId, useRef, type ButtonHTMLAttributes, type ReactNode } from "react";

const BUTTON_STYLES = {
  primary: "bg-accent text-on-accent hover:bg-accent-strong",
  secondary: "border border-control/60 bg-raised hover:bg-hover",
  quiet: "text-quiet hover:bg-hover hover:text-ink",
  danger: "bg-danger text-page hover:opacity-90",
};

export const buttonClass = (variant: keyof typeof BUTTON_STYLES = "secondary") =>
  `inline-flex min-h-9 items-center justify-center gap-2 rounded-lg px-3.5 py-1.5 text-sm font-semibold whitespace-nowrap transition-colors disabled:cursor-not-allowed disabled:opacity-55 ${BUTTON_STYLES[variant]}`;

export function Button({
  variant,
  className = "",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: keyof typeof BUTTON_STYLES }) {
  return <button type="button" className={`${buttonClass(variant)} ${className}`} {...props} />;
}

export function IconButton({
  label,
  className = "",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { label: string }) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      className={`inline-flex size-9 shrink-0 items-center justify-center rounded-lg text-quiet transition-colors hover:bg-hover hover:text-ink disabled:opacity-50 ${className}`}
      {...props}
    />
  );
}

export function Notice({ children, action }: { children: ReactNode; action?: ReactNode }) {
  return (
    <div role="alert" className="flex items-start gap-2.5 rounded-lg bg-danger-tint px-3.5 py-3 text-sm text-danger">
      <TriangleAlert className="mt-0.5 size-4 shrink-0" aria-hidden />
      <div className="min-w-0 flex-1">{children}</div>
      {action}
    </div>
  );
}

export function EmptyState({ title, children, action }: { title: string; children: ReactNode; action?: ReactNode }) {
  return (
    <div className="mx-auto flex max-w-md flex-col items-center px-6 py-16 text-center">
      <h2 className="text-lg font-semibold">{title}</h2>
      <div className="mt-2 text-quiet">{children}</div>
      {action && <div className="mt-5 flex flex-wrap justify-center gap-2">{action}</div>}
    </div>
  );
}

export function LoadingLines({ label }: { label: string }) {
  return (
    <div role="status" className="space-y-3 p-6">
      <span className="sr-only">{label}</span>
      {[92, 74, 83, 58].map((width) => (
        <div key={width} className="h-4 animate-pulse rounded bg-hover" style={{ width: `${width}%` }} />
      ))}
    </div>
  );
}

/** Mounted only while open. Escape, the backdrop and Cancel all close it without acting. */
export function ConfirmDialog({
  title,
  children,
  action,
  onConfirm,
  onClose,
}: {
  title: string;
  children: ReactNode;
  action: string;
  onConfirm: () => void;
  onClose: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  useEffect(() => dialog.current?.showModal(), []);
  return (
    <dialog
      ref={dialog}
      aria-labelledby={titleId}
      onClose={(event) => {
        const isConfirmed = event.currentTarget.returnValue === "confirm";
        onClose();
        if (isConfirmed) onConfirm();
      }}
      {...{ closedby: "any" }}
      className="m-auto w-[min(26rem,calc(100vw-2rem))] rounded-xl bg-raised p-6 text-ink shadow-[0_16px_48px_rgb(0_0_0/0.22)]"
    >
      <h1 id={titleId} className="text-lg font-semibold">
        {title}
      </h1>
      <p className="mt-2 text-quiet">{children}</p>
      <form method="dialog" className="mt-6 flex justify-end gap-2">
        <button value="cancel" autoFocus className={buttonClass()}>
          Cancel
        </button>
        <button value="confirm" className={buttonClass("danger")}>
          {action}
        </button>
      </form>
    </dialog>
  );
}
