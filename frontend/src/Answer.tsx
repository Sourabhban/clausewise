import { pdfLink, type AnswerResult, type Clause } from "./api";

const MESSAGES = {
  not_found: "The policy text doesn't answer this. Ask your insurer before you rely on it.",
  unverified: "An answer was written, but its quotes aren't in your policy, so it is hidden. Read these clauses instead.",
  search_only: "Written answers are unavailable right now. These are the closest clauses.",
};

// highlights the quotes in the clause text, \s+ is used because line breaks can be different
function Highlighted({ text, quotes }: { text: string; quotes: string[] }) {
  if (quotes.length === 0) return <>{text}</>;
  const patterns = quotes.map((quote) =>
    quote
      .trim()
      .split(/\s+/)
      .map((word) => word.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"))
      .join("\\s+"),
  );
  // split with a capture group keeps the matched text at the odd indexes
  const parts = text.split(new RegExp(`(${patterns.join("|")})`, "i"));
  return <>{parts.map((part, index) => (index % 2 === 1 ? <mark key={index}>{part}</mark> : part))}</>;
}

function ClauseCard({ clause, policyId }: { clause: Clause; policyId: string }) {
  return (
    <li className="clause">
      <div className="clause-head">
        <h3>
          {clause.clause} {clause.title}
        </h3>
        <a href={pdfLink(policyId, clause.page)} target="_blank" rel="noreferrer">
          Open page {clause.page}
        </a>
      </div>
      <p>
        <Highlighted text={clause.text} quotes={clause.quotes} />
      </p>
    </li>
  );
}

type Props = { question: string; result: AnswerResult; policyId: string };

export default function Answer({ question, result, policyId }: Props) {
  const { status, answer, clauses } = result;
  const cards = (
    <ul className="clauses">
      {clauses.map((clause, index) => (
        <ClauseCard key={index} clause={clause} policyId={policyId} />
      ))}
    </ul>
  );

  return (
    <article>
      <h2>{question}</h2>
      {status === "answered" ? <p className="answer">{answer}</p> : <p className="notice">{MESSAGES[status]}</p>}
      {status === "not_found" && clauses.length > 0 ? (
        <details>
          <summary>Show the closest clauses</summary>
          {cards}
        </details>
      ) : (
        cards
      )}
    </article>
  );
}
