import { act, renderHook, waitFor } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import * as newsApi from "../src/features/news/newsApi";
import type { NewsFeed } from "../src/features/news/newsApi";
import useNewsFeed from "../src/features/news/useNewsFeed";
import { article, newsFeed } from "./newsFixture";

test.each(["success", "error"])(
  "clears a previous %s on feed changes and ignores late responses",
  async (outcome) => {
    const requests: Array<{
      signal: AbortSignal;
      resolve: (value: NewsFeed) => void;
      reject: (reason: Error) => void;
    }> = [];
    const fetchNews = vi.spyOn(newsApi, "getFinancialNews").mockImplementation(
      (signal) => new Promise<NewsFeed>((resolve, reject) => {
        requests.push({ signal, resolve, reject });
      }),
    );
    const view = renderHook(
      ({ feed }: { feed: NewsFeed["feed"] }) => useNewsFeed(feed),
      { initialProps: { feed: "overview" } },
    );

    await act(async () => {
      if (outcome === "success") requests[0].resolve(newsFeed([article]));
      else requests[0].reject(new Error("Unavailable"));
    });
    await waitFor(() => expect(view.result.current.loading).toBe(false));
    if (outcome === "success") {
      expect(view.result.current.articles).toEqual([article]);
    } else {
      expect(view.result.current.error).toMatch(/Financial news is temporarily unavailable/);
    }

    view.rerender({ feed: "housing" });
    expect(requests[0].signal.aborted).toBe(true);
    expect(view.result.current.loading).toBe(true);
    expect(view.result.current.snapshot).toBeNull();
    expect(view.result.current.error).toBe("");

    view.rerender({ feed: "overview" });
    expect(requests[1].signal.aborted).toBe(true);
    expect(view.result.current.loading).toBe(true);
    expect(view.result.current.articles).toEqual([]);

    // A provider can finish even after cancellation; its result must be ignored.
    await act(async () => {
      requests[1].resolve(newsFeed([article], "housing"));
    });
    expect(view.result.current.loading).toBe(true);
    expect(view.result.current.snapshot).toBeNull();

    const updated = { ...article, title: "New overview headline" };
    await act(async () => {
      requests[2].resolve(newsFeed([updated]));
    });
    expect(view.result.current.loading).toBe(false);
    expect(view.result.current.articles).toEqual([updated]);
    expect(view.result.current.error).toBe("");
    expect(fetchNews).toHaveBeenCalledTimes(3);
    view.unmount();
    expect(requests[2].signal.aborted).toBe(true);
  },
);
