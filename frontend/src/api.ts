export type PolicyDocument = { id: string; filename: string; pages: number; clauses: number };

export type Clause = { clause: string; title: string; page: number; text: string; quotes: string[] };

export type AnswerResult = {
  status: "answered" | "not_found" | "unverified" | "search_only";
  answer: string;
  clauses: Clause[];
};

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, options);
  } catch {
    throw new Error("Can't reach the server. Check your connection and try again.");
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    const message = typeof body?.detail === "string" ? body.detail : "Something went wrong. Try again.";
    throw new Error(message);
  }
  return response.status === 204 ? (undefined as T) : response.json();
}

export const getDocument = (id: string) => request<PolicyDocument>(`/documents/${id}`);

export const deleteDocument = (id: string) => request<void>(`/documents/${id}`, { method: "DELETE" });

export function uploadDocument(file: File) {
  const form = new FormData();
  form.append("file", file);
  return request<PolicyDocument>("/documents", { method: "POST", body: form });
}

export const askQuestion = (id: string, question: string) =>
  request<AnswerResult>(`/documents/${id}/ask`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question }),
  });

export const pdfLink = (id: string, page: number) => `/api/documents/${id}/file#page=${page}`;
