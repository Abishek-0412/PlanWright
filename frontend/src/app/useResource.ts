import { useCallback, useEffect, useRef, useState } from "react";

export type Resource<T> = { data: T | null; error: string | null; reload: () => Promise<void> };

/** Loads data for a key, keeps the old data while reloading, and ignores replies for an old key. */
export function useResource<T>(key: string, load: () => Promise<T>): Resource<T> {
  const [state, setState] = useState<{ key: string; data: T | null; error: string | null }>({
    key,
    data: null,
    error: null,
  });
  const latest = useRef({ key, load });
  latest.current = { key, load };

  const reload = useCallback(async () => {
    const request = latest.current;
    const isCurrent = () => latest.current.key === request.key;
    try {
      const data = await request.load();
      if (isCurrent()) setState({ key: request.key, data, error: null });
    } catch (error) {
      if (isCurrent()) {
        setState((previous) => ({
          key: request.key,
          data: previous.key === request.key ? previous.data : null,
          error: errorText(error),
        }));
      }
    }
  }, []);

  useEffect(() => void reload(), [key, reload]);
  const isCurrent = state.key === key;
  return { data: isCurrent ? state.data : null, error: isCurrent ? state.error : null, reload };
}

export const errorText = (error: unknown) => (error instanceof Error ? error.message : String(error));
