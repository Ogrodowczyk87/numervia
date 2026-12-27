import { render, screen } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import FinancialNews from "../src/features/news/FinancialNews";
import { newsFeed } from "./newsFixture";

test("renders an empty state", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify(newsFeed()))));
  render(<FinancialNews />);
  expect(await screen.findByText("No headlines available right now.")).toBeInTheDocument();
});
