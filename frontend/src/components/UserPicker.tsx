"use client";

import { useEffect, useState } from "react";
import { getUsers, type User } from "@/lib/api";

const STORAGE_KEY = "bob_demo_user";

export function useDemoUser() {
  const [users, setUsers] = useState<User[]>([]);
  const [userId, setUserId] = useState<string>("");

  useEffect(() => {
    getUsers()
      .then((data) => {
        setUsers(data.users);
        const saved = localStorage.getItem(STORAGE_KEY);
        const match = data.users.find((u) => u.id === saved) || data.users.find((u) => u.name === "Maria");
        if (match) setUserId(match.id);
        else if (data.users[0]) setUserId(data.users[0].id);
      })
      .catch(() => {});
  }, []);

  const setUser = (id: string) => {
    setUserId(id);
    localStorage.setItem(STORAGE_KEY, id);
  };

  const user = users.find((u) => u.id === userId);
  return { users, userId, user, setUser };
}

export function UserPicker({ value, onChange }: { value: string; onChange: (id: string) => void }) {
  const { users } = useDemoUser();
  return (
    <select
      className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
      value={value}
      onChange={(e) => onChange(e.target.value)}
    >
      {users.map((u) => (
        <option key={u.id} value={u.id}>
          {u.name} — {u.role}
        </option>
      ))}
    </select>
  );
}
