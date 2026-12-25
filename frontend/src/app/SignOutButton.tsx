import { LogOut } from "lucide-react";
import { api } from "../api/client";
import { setAccess, useAccess } from "../api/session";
import { Button } from "../ui/controls";

/** Shown only on a copy that has a password. */
export function SignOutButton({ className }: { className?: string }) {
  if (useAccess() !== "signed_in") return null;
  return (
    <Button
      variant="quiet"
      className={className}
      onClick={() => void api.signOut().then(() => setAccess("signed_out"), () => {})}
    >
      <LogOut className="size-4" aria-hidden />
      Sign out
    </Button>
  );
}
