import { useCallback, useEffect, useState } from "react";

import {
  diagnose,
  getDiagnosis,
  getHistory,
  searchDocuments,
  sendFeedback,
  type DiagnosisRequest,
  type DiagnosisResponse,
  type HistoryItem,
  type Progress,
} from "./api/client";
import { AskForm } from "./components/AskForm";
import { DiagnosisView } from "./components/DiagnosisView";
import { DocumentSearch } from "./components/DocumentSearch";
import { FeedbackPanel } from "./components/FeedbackPanel";
import { HistoryList } from "./components/HistoryList";
import { ProgressList } from "./components/ProgressList";

function message(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

// The page is named in the address (#search), so a reload and the back button keep it.
const PAGES = [
  {
    id: "diagnose",
    href: "#",
    label: "Diagnose",
    intro:
      "Why did a referral fail or not arrive? Ask in your own words; every answer cites the records it relied on.",
  },
  {
    id: "search",
    href: "#search",
    label: "Policy search",
    intro: "Find the passages of the policy documents closest to your question.",
  },
] as const;

function currentPage() {
  return window.location.hash === "#search" ? PAGES[1] : PAGES[0];
}

export function App() {
  const [page, setPage] = useState(currentPage);
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState<Progress[]>([]);
  const [result, setResult] = useState<DiagnosisResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [history, setHistory] = useState<HistoryItem[]>([]);

  const refresh = useCallback(() => {
    getHistory(20).then(setHistory, (e: unknown) => {
      setError(`could not load your history: ${message(e)}`);
    });
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  useEffect(() => {
    const changed = () => {
      setPage(currentPage());
    };
    window.addEventListener("hashchange", changed);
    return () => {
      window.removeEventListener("hashchange", changed);
    };
  }, []);

  async function ask(request: DiagnosisRequest) {
    setBusy(true);
    setProgress([]);
    setResult(null);
    setError(null);
    try {
      setResult(
        await diagnose(request, (p) => {
          setProgress((items) => [...items, p]);
        }),
      );
      refresh();
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }

  async function open(id: string) {
    setError(null);
    setProgress([]);
    try {
      setResult(await getDiagnosis(id));
    } catch (e) {
      setError(message(e));
    }
  }

  return (
    <div className="mx-auto max-w-5xl p-4 sm:p-8">
      <header className="mb-4">
        <h1 className="text-2xl font-semibold">SR-Agent</h1>
        <p className="text-slate-600">{page.intro}</p>
        <nav aria-label="Pages" className="mt-3 flex gap-4 border-b border-slate-200">
          {PAGES.map((p) => (
            <a
              key={p.id}
              href={p.href}
              aria-current={p.id === page.id ? "page" : undefined}
              className={
                p.id === page.id
                  ? "border-b-2 border-blue-700 pb-2 font-medium text-blue-800"
                  : "border-b-2 border-transparent pb-2 text-slate-600 hover:text-slate-900"
              }
            >
              {p.label}
            </a>
          ))}
        </nav>
      </header>
      <div hidden={page.id !== "diagnose"}>
        {/* minmax(0, …): a long history entry must not stretch the columns past the screen. */}
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,1fr)_18rem]">
          <main className="space-y-4">
            <AskForm busy={busy} onSubmit={(r) => void ask(r)} />
            {error && (
              <p role="alert" className="rounded bg-red-50 p-3 text-red-900">
                Something went wrong: {error}
              </p>
            )}
            <ProgressList items={progress} busy={busy} />
            {result && (
              <DiagnosisView result={result}>
                <FeedbackPanel key={result.id} diagnosisId={result.id} send={sendFeedback} />
              </DiagnosisView>
            )}
          </main>
          <aside>
            <HistoryList items={history} onOpen={(id) => void open(id)} />
          </aside>
        </div>
      </div>
      <div hidden={page.id !== "search"}>
        <DocumentSearch search={searchDocuments} />
      </div>
    </div>
  );
}
