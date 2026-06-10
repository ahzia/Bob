import { cn } from "@/lib/cn";

type BadgeVariant = "default" | "success" | "warning" | "muted";

const variants: Record<BadgeVariant, string> = {
  default: "border border-border bg-card text-foreground",
  success: "border border-success-border bg-success text-success-foreground",
  warning: "border border-warning-border bg-warning text-warning-foreground",
  muted: "bg-muted text-muted-foreground",
};

export function Badge({
  variant = "default",
  className,
  children,
}: {
  variant?: BadgeVariant;
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full px-3 py-1 text-xs font-medium",
        variants[variant],
        className
      )}
    >
      {children}
    </span>
  );
}
