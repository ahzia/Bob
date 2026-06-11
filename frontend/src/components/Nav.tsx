"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { DemoUserBar } from "@/components/DemoUserBar";
import { ThemeToggle } from "@/components/ui/ThemeToggle";
import { cn } from "@/lib/cn";

const links = [
  { href: "/", label: "Home" },
  { href: "/pod", label: "Agent Pod" },
  { href: "/routing", label: "Live Graph" },
  { href: "/update", label: "Submit Update" },
  { href: "/brain", label: "Company Brain" },
  { href: "/dashboard", label: "Dashboard" },
];

function NavLink({ href, label, className }: { href: string; label: string; className?: string }) {
  const pathname = usePathname();
  const active = pathname === href;
  return (
    <Link
      href={href}
      aria-current={active ? "page" : undefined}
      className={cn(
        "focus-ring touch-manipulation rounded-lg px-2.5 py-1.5 transition-colors sm:px-3",
        active
          ? "bg-accent font-medium text-accent-foreground"
          : "text-muted-foreground hover:bg-muted hover:text-foreground",
        className
      )}
    >
      {label}
    </Link>
  );
}

export function Nav() {
  return (
    <header className="sticky top-0 z-40 border-b border-border bg-header backdrop-blur-md">
      <div className="mx-auto max-w-6xl px-4 py-3">
        <div className="flex items-center justify-between gap-4">
          <Link
            href="/"
            className="focus-ring rounded-md text-lg font-semibold text-foreground"
            translate="no"
          >
            BOB <span className="font-normal text-muted-foreground">Company Brain</span>
          </Link>

          <div className="flex items-center gap-2 sm:gap-3">
            <div className="hidden sm:block">
              <DemoUserBar />
            </div>
            <nav aria-label="Main" className="hidden gap-1 text-sm sm:flex sm:gap-2">
              {links.map((l) => (
                <NavLink key={l.href} href={l.href} label={l.label} />
              ))}
            </nav>
            <ThemeToggle />
          </div>
        </div>

        <nav
          aria-label="Main mobile"
          className="mt-2 flex gap-1 border-t border-border pt-2 text-sm sm:hidden"
        >
          {links.map((l) => (
            <NavLink
              key={l.href}
              href={l.href}
              label={l.label.split(" ")[0]}
              className="flex-1 text-center text-xs"
            />
          ))}
        </nav>
      </div>
    </header>
  );
}
