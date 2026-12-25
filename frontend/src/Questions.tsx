import { useState, type FormEvent } from "react";
import { askQuestion, type AnswerResult } from "./api";
import Answer from "./Answer";

const EXAMPLES = [
  "My mother is 65. Will she have to pay part of the bill herself?",
  "How long is the wait for cataract surgery, and what is the limit?",
  "What happens if I pick a room that costs more than my limit?",
  "Does this policy cover treatment in Singapore?",
];

type Asked = { question: string; result: AnswerResult };

export default function Questions({ policyId }: { policyId: string }) {
  const [text, setText] = useState("");
  const [asked, setAsked] = useState<Asked[]>([]);
  const [waitingFor, setWaitingFor] = useState("");
  const [error, setError] = useState("");

  async function ask(question: string) {
    setWaitingFor(question);
    setError("");
    try {
      const result = await askQuestion(policyId, question);
      setAsked((previous) => [{ question, result }, ...previous]);
      setText("");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setWaitingFor("");
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (text.trim().length >= 3) ask(text.trim());
  }

  return (
    <main>
      <form onSubmit={submit}>
        <label htmlFor="question">Your question</label>
        <div className="ask-row">
          <input
            id="question"
            value={text}
            maxLength={500}
            placeholder="Is a knee replacement covered?"
            onChange={(event) => setText(event.target.value)}
          />
          <button className="button" disabled={waitingFor !== "" || text.trim().length < 3}>
            Ask
          </button>
        </div>
      </form>

      {asked.length === 0 && !waitingFor && (
        <ul className="examples">
          {EXAMPLES.map((example) => (
            <li key={example}>
              <button type="button" onClick={() => ask(example)}>
                {example}
              </button>
            </li>
          ))}
        </ul>
      )}

      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}

      <div aria-live="polite">
        {waitingFor && (
          <article>
            <h2>{waitingFor}</h2>
            <p className="muted">Reading the clauses…</p>
          </article>
        )}
        {asked.map(({ question, result }, index) => (
          <Answer key={asked.length - index} question={question} result={result} policyId={policyId} />
        ))}
      </div>
    </main>
  );
}
