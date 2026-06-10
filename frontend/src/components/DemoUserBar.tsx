"use client";

import { useDemoUser } from "@/components/UserPicker";
import { Label } from "@/components/ui/Field";
import { inputClassName } from "@/components/ui/Field";

export function DemoUserBar() {
  const { users, userId, user, setUser } = useDemoUser();

  if (!users.length) return null;

  return (
    <div className="flex items-center gap-2 text-sm">
      <Label htmlFor="nav-demo-user" className="sr-only">
        Demo user
      </Label>
      <span className="hidden text-muted-foreground sm:inline">Viewing as</span>
      <select
        id="nav-demo-user"
        name="demo-user"
        autoComplete="off"
        className={inputClassName("mt-0 w-auto min-w-[10rem] py-1.5 text-xs sm:text-sm")}
        value={userId}
        onChange={(e) => setUser(e.target.value)}
        aria-label="Select demo user perspective"
      >
        {users.map((u) => (
          <option key={u.id} value={u.id}>
            {u.name} — {u.role}
          </option>
        ))}
      </select>
      {user && (
        <span className="hidden text-muted-foreground lg:inline" translate="no">
          ({user.persona})
        </span>
      )}
    </div>
  );
}
