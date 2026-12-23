import { useState, type SyntheticEvent } from "react";

import type { DocumentSearchResponse } from "../api/client";

interface Props {
  search: (query: string) => Promise<DocumentSearchResponse>;
}

export function DocumentSearch({ search }: Props) {
  const [query, setQuery] = useState("");
  const [busy, setBusy] = useState(false);
  const [found, setFound] = useState<DocumentSearchResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const ready = query.trim().length >= 3 && !busy;

  async function submit(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!ready) return;
    setBusy(true);
    setFound(null);
    setError(null);
    try {
      setFound(await search(query.trim()));
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-4">
      <form
        onSubmit={(e) => void submit(e)}
        className="space-y-4 rounded-lg bg-white p-4 shadow-sm sm:p-6"
      >
        <div>
          <label htmlFor="document-query" className="block font-medium">
            Search the policy documents
          </label>
          <input
            id="document-query"
            type="search"
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
            }}
            maxLength={500}
            placeholder="How big can attachments be?"
            className="mt-1 w-full rounded border border-slate-300 p-2 focus:outline-2 focus:outline-blue-600"
          />
        </div>
        <button
          type="submit"
          disabled={!ready}
          className="rounded bg-blue-700 px-4 py-2 font-medium text-white hover:bg-blue-800 disabled:cursor-not-allowed disabled:bg-slate-400"
        >
          {busy ? "Searching…" : "Search"}
        </button>
      </form>
      {error && (
        <p role="alert" className="rounded bg-red-50 p-3 text-red-900">
          Something went wrong: {error}
        </p>
      )}
      {found && (
        <section aria-label="Results" className="rounded-lg bg-white p-4 shadow-sm sm:p-6">
          <h2 className="font-medium">Closest passages</h2>
          {found.hits.length === 0 ? (
            <p className="mt-2 text-sm text-slate-600">No passages found.</p>
          ) : (
            <>
              <p className="mt-1 text-sm text-slate-600">
                These are the nearest matches, whether or not any of them answers your question.
              </p>
              <ol className="mt-2 divide-y divide-slate-100">
                {found.hits.map((hit) => (
                  <li key={hit.chunk_id} className="py-3">
                    <h3 className="font-medium">{hit.title}</h3>
                    <p className="text-xs break-words text-slate-600">
                      {hit.filename}, page {hit.page_no}
                    </p>
                    <p className="mt-1 text-sm break-words">{hit.text}</p>
                  </li>
                ))}
              </ol>
            </>
          )}
          {found.truncated && (
            <p className="mt-2 text-sm text-slate-600">
              Some passages were left out to keep the answer short.
            </p>
          )}
        </section>
      )}
    </div>
  );
}
