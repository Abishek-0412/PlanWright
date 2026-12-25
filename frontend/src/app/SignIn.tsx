import { ArrowLeft, Eye, EyeOff } from "lucide-react";
import { useRef, useState } from "react";
import { api } from "../api/client";
import { setAccess } from "../api/session";
import { Button, IconButton } from "../ui/controls";
import { errorText } from "./useResource";
import { Watchers, type Mood } from "./Watchers";

/** How long the pages take to duck behind the form. */
const LEAVING_MS = 380;

export function SignIn() {
  const input = useRef<HTMLInputElement>(null);
  const [isVisible, setIsVisible] = useState(false);
  const [typed, setTyped] = useState(0);
  const [mood, setMood] = useState<Mood>("watching");
  const [isWorking, setIsWorking] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const signIn = async () => {
    setIsWorking(true);
    setError(null);
    setMood("watching");
    try {
      const session = await api.signIn(input.current!.value);
      setMood("leaving");
      setTimeout(() => setAccess(session.access), LEAVING_MS);
    } catch (reason) {
      setError(errorText(reason));
      setMood("refusing");
      setIsWorking(false);
      input.current!.focus();
      input.current!.select();
    }
  };

  return (
    <div className="flex min-h-full flex-col overflow-clip bg-field bg-linear-150 from-field-soft to-transparent to-70% text-on-field">
      <header className="flex min-h-16 items-center justify-between px-6 lg:px-10">
        <a href="#" className="flex items-center gap-2.5 rounded-md text-lg font-medium focus-visible:outline-current">
          <img src="/icon.svg" alt="" className="size-6" />
          Planwright
        </a>
        <a
          href="#"
          className="inline-flex min-h-10 items-center gap-2 rounded-full px-4 text-[0.9375rem] font-medium transition-colors hover:bg-current/10 focus-visible:outline-current"
        >
          <ArrowLeft className="size-4" aria-hidden />
          Home page
        </a>
      </header>
      <main className="grid flex-1 place-items-center px-6 pt-36 pb-16">
        <div className="relative w-full max-w-[25rem]">
          <Watchers typed={typed} isShown={isVisible} mood={mood} />
          <form
            className="relative rounded-2xl bg-raised p-7 text-ink sm:p-9"
            onSubmit={(event) => {
              event.preventDefault();
              void signIn();
            }}
          >
            <h1 className="text-[2rem] leading-tight font-medium tracking-[-0.03em]">Sign in</h1>
            <p className="mt-2 text-quiet">This copy of Planwright is private. Enter its password to open your projects.</p>
            {/* There is one password and no user name. Password managers save it under this one. */}
            <input type="text" name="username" autoComplete="username" defaultValue="planwright" readOnly hidden />
            <label htmlFor="password" className="mt-7 block text-sm font-semibold">
              Password
            </label>
            <div className="relative mt-1.5">
              <input
                ref={input}
                id="password"
                name="password"
                type={isVisible ? "text" : "password"}
                autoComplete="current-password"
                autoCapitalize="none"
                spellCheck={false}
                enterKeyHint="go"
                autoFocus
                required
                maxLength={200}
                onChange={(event) => setTyped(event.target.value.length)}
                aria-invalid={error !== null}
                aria-describedby={error ? "password-error" : undefined}
                className="block h-12 w-full rounded-lg border border-control/70 bg-raised pr-12 pl-3.5 text-base aria-invalid:border-danger"
              />
              <IconButton
                label={isVisible ? "Hide password" : "Show password"}
                onClick={() => setIsVisible(!isVisible)}
                className="absolute top-1.5 right-1.5"
              >
                {isVisible ? <EyeOff className="size-4.5" aria-hidden /> : <Eye className="size-4.5" aria-hidden />}
              </IconButton>
            </div>
            {error && (
              <p id="password-error" className="mt-2 text-sm text-danger">
                {error}
              </p>
            )}
            <Button type="submit" variant="primary" disabled={isWorking} className="mt-6 min-h-12 w-full text-base">
              {isWorking ? "Signing in…" : "Sign in"}
            </Button>
          </form>
        </div>
      </main>
    </div>
  );
}
