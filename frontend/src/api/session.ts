import { useSyncExternalStore } from "react";

/** "open" is a copy without a password, such as the one on your own computer. */
export type Access = "open" | "signed_in" | "signed_out";

let access: Access | null = null;
const listeners = new Set<() => void>();

export function setAccess(next: Access): void {
  access = next;
  listeners.forEach((listener) => listener());
}

const subscribe = (listener: () => void) => {
  listeners.add(listener);
  return () => void listeners.delete(listener);
};

/** Null until the server has answered. */
export const useAccess = () => useSyncExternalStore(subscribe, () => access);
