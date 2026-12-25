import { lazy, Suspense, useEffect, useState } from "react";
import { api } from "../api/client";
import { setAccess, useAccess } from "../api/session";
import { Button, LoadingLines, Notice } from "../ui/controls";
import { SignIn } from "./SignIn";
import { errorText } from "./useResource";

const loadApp = () => import("./App").then((module) => ({ default: module.App }));
const App = lazy(loadApp);

const checkAccess = () => api.session().then((session) => setAccess(session.access));
// Asked as soon as the site opens, so the answer is usually here before anyone chooses "Open app".
let firstCheck: Promise<void> | null = checkAccess();
firstCheck.catch(() => {});

/** Shows the sign-in page or the app. The app is large, so it downloads while the password is typed. */
export function Gate() {
  const access = useAccess();
  const [error, setError] = useState<string | null>(null);

  const check = () => {
    setError(null);
    const pending = firstCheck ?? checkAccess();
    firstCheck = null;
    pending.catch((reason) => setError(errorText(reason)));
  };
  useEffect(() => {
    if (!access) check();
    loadApp().catch(() => {}); // The lazy component reports a failure when it is shown.
  }, []);

  if (error) {
    return (
      <main className="mx-auto max-w-lg p-8">
        <Notice action={<Button onClick={check}>Try again</Button>}>{error}</Notice>
      </main>
    );
  }
  if (access === "signed_out") return <SignIn />;
  const loading = <LoadingLines label="Loading Planwright" />;
  return access ? (
    <Suspense fallback={loading}>
      <App />
    </Suspense>
  ) : (
    loading
  );
}
