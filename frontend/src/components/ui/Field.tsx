import { cn } from "@/lib/cn";

export function Label({
  className,
  htmlFor,
  children,
}: {
  className?: string;
  htmlFor: string;
  children: React.ReactNode;
}) {
  return (
    <label htmlFor={htmlFor} className={cn("block text-sm font-medium text-foreground", className)}>
      {children}
    </label>
  );
}

export function FieldError({ id, children }: { id?: string; children: React.ReactNode }) {
  return (
    <p id={id} role="alert" className="text-sm text-destructive-foreground">
      {children}
    </p>
  );
}

export function inputClassName(className?: string) {
  return cn(
    "mt-1.5 w-full rounded-lg border border-input bg-card px-3 py-2 text-sm text-foreground",
    "placeholder:text-muted-foreground",
    "focus-ring transition-colors",
    className
  );
}
