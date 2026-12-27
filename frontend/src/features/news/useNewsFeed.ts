import { useEffect, useState } from "react";
import { getFinancialNews } from "./newsApi";
import type { NewsFeed } from "./newsApi";

type Feed = NewsFeed["feed"];
type LoadState = {
  feed: Feed;
  snapshot: NewsFeed | null;
  loading: boolean;
  error: string;
};

function pending(feed: Feed): LoadState {
  return { feed, snapshot: null, loading: true, error: "" };
}

export default function useNewsFeed(feed: Feed) {
  const [state, setState] = useState<LoadState>(() => pending(feed));
  const [now, setNow] = useState(Date.now);

  // Reset only when the requested feed changes, before committing its UI.
  // The guard also handles switching back to a previously requested feed.
  if (state.feed !== feed) {
    setState(pending(feed));
  }
  const current = state.feed === feed ? state : pending(feed);
  const { snapshot, loading, error } = current;
  const unavailable = feed === "housing"
    ? "Housing news is temporarily unavailable. Please try again later."
    : "Financial news is temporarily unavailable. Please try again later.";

  useEffect(() => {
    const controller = new AbortController();
    async function load() {
      try {
        const result = await getFinancialNews(controller.signal, feed);
        if (!controller.signal.aborted) {
          setState({ feed, snapshot: result, loading: false, error: "" });
          setNow(Date.now());
        }
      } catch {
        if (!controller.signal.aborted) {
          setState({ feed, snapshot: null, loading: false, error: unavailable });
        }
      }
    }
    void load();
    return () => controller.abort();
  }, [feed, unavailable]);

  useEffect(() => {
    if (!snapshot) return;
    const deadlines = [snapshot.fresh_until, snapshot.serve_until].map(Date.parse);
    const next = deadlines.filter((deadline) => deadline > now).sort((a, b) => a - b)[0];
    const timer = next === undefined ? undefined : window.setTimeout(
      () => setNow(Date.now()), Math.min(2_147_483_647, Math.max(1, next - Date.now())),
    );
    const update = () => setNow(Date.now());
    document.addEventListener("visibilitychange", update);
    return () => {
      window.clearTimeout(timer);
      document.removeEventListener("visibilitychange", update);
    };
  }, [snapshot, now]);

  const expired = !!snapshot && now >= Date.parse(snapshot.serve_until);
  const usable = expired ? null : snapshot;
  return {
    snapshot: usable,
    articles: usable?.articles ?? [],
    loading,
    error: expired ? unavailable : error,
    stale: !!usable && (usable.stale || now >= Date.parse(usable.fresh_until)),
  };
}
