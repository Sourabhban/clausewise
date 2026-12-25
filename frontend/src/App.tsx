import { useEffect, useState } from "react";
import { deleteDocument, getDocument, uploadDocument, type PolicyDocument } from "./api";
import Questions from "./Questions";

// localStorage key for the id of the last opened policy
const SAVED_ID = "clausewise-document";

export default function App() {
  const [policy, setPolicy] = useState<PolicyDocument | null>(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");

  function openPolicy(next: PolicyDocument) {
    localStorage.setItem(SAVED_ID, next.id);
    setPolicy(next);
  }

  useEffect(() => {
    getDocument(localStorage.getItem(SAVED_ID) ?? "sample")
      .catch(() => getDocument("sample")) // upload was deleted after 24 hours
      .then(openPolicy)
      .catch((e: Error) => setError(e.message));
  }, []);

  async function run(label: string, action: () => Promise<PolicyDocument>) {
    setBusy(label);
    setError("");
    try {
      openPolicy(await action());
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy("");
    }
  }

  const isSample = policy?.id === "sample";

  return (
    <div className="page">
      <header>
        <p className="brand">ClauseWise</p>
        <h1>Ask your health policy. See the clause that says so.</h1>
      </header>

      <section className="policy" aria-label="Policy">
        <div>
          <p className="policy-name">{policy ? (isSample ? "Sample policy (made up)" : policy.filename) : "Loading…"}</p>
          {policy && (
            <p className="muted">
              {policy.pages} pages, {policy.clauses} sections
            </p>
          )}
        </div>
        <div className="policy-actions">
          <label className={busy ? "button disabled" : "button"}>
            {busy || "Upload a policy PDF"}
            <input
              type="file"
              accept="application/pdf"
              disabled={busy !== ""}
              onChange={(event) => {
                const file = event.target.files?.[0];
                event.target.value = ""; // so the same file can be selected again
                if (file) run("Reading your policy…", () => uploadDocument(file));
              }}
            />
          </label>
          {policy && !isSample && (
            <button
              type="button"
              className="button quiet"
              disabled={busy !== ""}
              onClick={() =>
                run("Deleting…", async () => {
                  await deleteDocument(policy.id);
                  return getDocument("sample");
                })
              }
            >
              Delete my upload
            </button>
          )}
        </div>
        <p className="muted wide">
          Upload the general policy wording, not your personal schedule. Text is sent to Google Gemini, which may use it
          to improve its products. Uploads are removed after a day.
        </p>
        {error && (
          <p className="error wide" role="alert">
            {error}
          </p>
        )}
      </section>

      {/* key resets the questions when the policy changes */}
      {policy && <Questions key={policy.id} policyId={policy.id} />}

      <footer className="muted">For understanding a policy only. Your insurer's decision on a claim is what counts.</footer>
    </div>
  );
}
