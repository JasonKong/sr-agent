import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { DocumentSearch } from "./DocumentSearch";

const HIT = {
  chunk_id: "attachments#0",
  document_id: "attachments",
  title: "Attachment and File Size Policy",
  filename: "attachments.pdf",
  page_no: 1,
  text: "The referral PDF must not exceed 15 MB.",
  score: 0.03279,
};

async function searchFor(query: string) {
  await userEvent.type(screen.getByLabelText(/search the policy documents/i), query);
  await userEvent.click(screen.getByRole("button", { name: "Search" }));
}

describe("DocumentSearch", () => {
  it("lists each passage with its document and page, without the score", async () => {
    const search = vi.fn().mockResolvedValue({ hits: [HIT], truncated: false });
    render(<DocumentSearch search={search} />);

    await searchFor("  size limit  ");

    expect(search).toHaveBeenCalledWith("size limit");
    const results = await screen.findByRole("region", { name: "Results" });
    expect(results).toHaveTextContent("Attachment and File Size Policy");
    expect(results).toHaveTextContent("attachments.pdf, page 1");
    expect(results).toHaveTextContent("must not exceed 15 MB");
    expect(results).not.toHaveTextContent("0.03");
  });

  it("does not search for fewer than three characters", async () => {
    const search = vi.fn();
    render(<DocumentSearch search={search} />);

    await userEvent.type(screen.getByLabelText(/search the policy documents/i), " ab ");

    expect(screen.getByRole("button", { name: "Search" })).toBeDisabled();
    expect(search).not.toHaveBeenCalled();
  });

  it("says when nothing was found", async () => {
    render(<DocumentSearch search={vi.fn().mockResolvedValue({ hits: [], truncated: false })} />);

    await searchFor("size limit");

    expect(await screen.findByText(/no passages found/i)).toBeInTheDocument();
  });

  it("says when some passages were left out", async () => {
    render(<DocumentSearch search={vi.fn().mockResolvedValue({ hits: [HIT], truncated: true })} />);

    await searchFor("size limit");

    expect(await screen.findByText(/some passages were left out/i)).toBeInTheDocument();
  });

  it("shows a failure, and clears the earlier results", async () => {
    const search = vi
      .fn()
      .mockResolvedValueOnce({ hits: [HIT], truncated: false })
      .mockRejectedValueOnce(new Error("document search failed"));
    render(<DocumentSearch search={search} />);
    await searchFor("size limit");
    await screen.findByRole("region", { name: "Results" });

    await userEvent.click(screen.getByRole("button", { name: "Search" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("document search failed");
    expect(screen.queryByRole("region", { name: "Results" })).not.toBeInTheDocument();
  });
});
