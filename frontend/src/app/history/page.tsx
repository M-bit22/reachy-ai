"use client";

import { useCallback, useEffect, useState } from "react";
import TopBar from "@/components/TopBar";
import { getDrafts, setDraftStatus } from "@/lib/api";
import { useAgent } from "@/lib/agent";
import type { Draft } from "@/lib/types";

const COLUMNS: { status: Draft["status"]; label: string }[] = [
  { status: "draft", label: "Draft" },
  { status: "approved", label: "Approved" },
  { status: "scheduled", label: "Scheduled" },
  { status: "posted", label: "Posted" },
];

export default function HistoryPage() {
  const [drafts, setDrafts] = useState<Draft[]>([]);
  const [error, setError] = useState("");
  const agent = useAgent();

  const load = useCallback(async () => {
    try {
      const data = await getDrafts();
      setDrafts(data.drafts);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Backend not reachable.");
    }
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- fetching data on mount is this effect's purpose.
    load();
  }, [load]);

  async function move(draft: Draft, status: Draft["status"]) {
    agent.poke();
    await setDraftStatus(draft.id, status);
    load();
  }

  return (
    <>
      <TopBar title="History / Calendar" />
      <main className="content space">
        <p className="muted">
          Kanban board for your drafts. Duplicates are blocked server-side —
          the same trend on the same day can only be saved once.
          Post 1 post, wait 2–3 days, then post the next one.
        </p>
        {error && <div className="error">{error}</div>}
        <div className="kanban">
          {COLUMNS.map((column) => (
            <div key={column.status} className="col">
              <h3>
                {column.label} ({drafts.filter((d) => d.status === column.status).length})
              </h3>
              {drafts
                .filter((d) => d.status === column.status)
                .map((draft) => (
                  <article key={draft.id} className="card kanban-card" style={{ marginBottom: 12 }}>
                    <strong>{draft.trend}</strong>
                    <p className="small muted">
                      {draft.date} · Quality {draft.quality_score ?? "—"}/100 · {draft.model || ""}
                    </p>
                    {draft.sample && <span className="badge sample">SAMPLE</span>}
                    <pre className="draft small" style={{ marginTop: 8 }}>
                      {draft.text.slice(0, 280)}
                      {draft.text.length > 280 ? "…" : ""}
                    </pre>
                    <div className="row" style={{ marginTop: 8 }}>
                      {draft.status === "draft" && (
                        <button type="button" onClick={() => move(draft, "approved")}>Approve</button>
                      )}
                      {draft.status === "approved" && (
                        <button type="button" onClick={() => move(draft, "scheduled")}>Schedule</button>
                      )}
                      {draft.status === "scheduled" && (
                        <button type="button" className="primary" onClick={() => move(draft, "posted")}>
                          Mark posted
                        </button>
                      )}
                      <button type="button" onClick={() => navigator.clipboard.writeText(draft.text)}>
                        Copy
                      </button>
                    </div>
                  </article>
                ))}
            </div>
          ))}
        </div>
      </main>
    </>
  );
}
