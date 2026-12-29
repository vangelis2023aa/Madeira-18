import type { ReactNode } from "react";
import type { CoverTone } from "@/lib/madeira/model";
import { cn } from "@/lib/utils";

export function Monogram({ title, tone }: { title: string; tone: CoverTone }) {
  const bar = tone === "gold" ? "bg-primary" : tone === "laurel" ? "bg-laurel" : "bg-fg";
  return (
    <div className="relative grid h-14 w-14 shrink-0 place-items-center rounded-2xl bg-raised">
      <span className="font-display text-2xl leading-none">{title.slice(0, 1)}</span>
      <span className={cn("absolute inset-x-3 bottom-2 h-0.5", bar)} />
    </div>
  );
}

export function Chip({
  children,
  tone = "quiet",
}: {
  children: ReactNode;
  tone?: "quiet" | "laurel" | "gold";
}) {
  const cls =
    tone === "laurel"
      ? "bg-laurel text-laurel-fg"
      : tone === "gold"
        ? "bg-primary text-primary-fg"
        : "bg-raised text-muted";
  return (
    <span className={cn("inline-flex items-center rounded-full px-2.5 py-1 text-xs font-medium", cls)}>
      {children}
    </span>
  );
}

export function Panel({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <section className={cn("rounded-card border border-line bg-surface p-4", className)}>{children}</section>
  );
}
