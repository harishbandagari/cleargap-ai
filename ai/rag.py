"""ClearGap AI — Semantic Search + RAG Assistant (Component 4, AI).

Powers the "Ask ClearGap" feature. Answers are grounded in two sources:
  1. the simplified HEDIS measure specifications (data/measure_specs/), and
  2. per-member compliance summaries derived from the engine results.

Routing (a lightweight version of the NexusSupply query classifier):
  - STRUCTURED: list-type questions ("which members have open diabetes gaps")
    are answered deterministically from engine results — exact, no hallucination.
  - SEMANTIC:   everything else uses retrieval (embeddings or keyword fallback)
    + an LLM answer grounded in the retrieved context.

Embeddings are used when OPENAI_API_KEY is set; otherwise a transparent keyword
retriever is used so the feature still works offline.
"""

import re

from pydantic import BaseModel

import config
from engine.measure_engine import age_as_of
from engine.models import MEASURE_NAMES, MeasureCode, MeasureResult
from ingestion.loader import DataStore

try:
    import numpy as np
except ImportError:  # pandas pulls numpy in, but stay defensive
    np = None


# ── Corpus ──────────────────────────────────────────────────────────────


class Document(BaseModel):
    doc_id: str
    source: str
    text: str


class RetrievedChunk(BaseModel):
    doc_id: str
    source: str
    text: str
    score: float


def build_corpus(store: DataStore, results: list[MeasureResult]) -> list[Document]:
    docs: list[Document] = []

    # 1. Measure specs (one doc per spec file)
    if config.MEASURE_SPECS_DIR.exists():
        for path in sorted(config.MEASURE_SPECS_DIR.glob("*.md")):
            docs.append(Document(doc_id=path.stem, source=f"spec:{path.name}",
                                 text=path.read_text()))

    # 2. Per-member compliance summaries
    by_member: dict[str, list[MeasureResult]] = {}
    for r in results:
        by_member.setdefault(r.member_id, []).append(r)
    for member_id, rs in by_member.items():
        m = store.member(member_id)
        if not m:
            continue
        lines = [f"Member {member_id}: {m.first_name} {m.last_name}, "
                 f"age {age_as_of(m.date_of_birth)}, gender {m.gender.value}."]
        for r in rs:
            lines.append(f"{r.measure.value} ({MEASURE_NAMES[r.measure]}): "
                         f"{r.status.value}. {r.reason}")
        docs.append(Document(doc_id=member_id, source=f"member:{member_id}",
                             text="\n".join(lines)))
    return docs


# ── Knowledge base (retriever) ──────────────────────────────────────────


class KnowledgeBase:
    def __init__(self, docs: list[Document]):
        self.docs = docs
        self.embeddings = None
        self.mode = "keyword"
        if config.OPENAI_API_KEY and np is not None:
            try:
                self.embeddings = self._embed([d.text for d in docs])
                self.mode = "embeddings"
            except Exception:
                self.embeddings = None
                self.mode = "keyword"

    def _embed(self, texts: list[str]):
        from openai import OpenAI
        client = OpenAI(api_key=config.OPENAI_API_KEY)
        out = client.embeddings.create(model=config.EMBEDDING_MODEL, input=texts)
        return np.array([d.embedding for d in out.data])

    def search(self, query: str, k: int = 5) -> list[RetrievedChunk]:
        if self.mode == "embeddings":
            return self._semantic_search(query, k)
        return self._keyword_search(query, k)

    def _semantic_search(self, query: str, k: int) -> list[RetrievedChunk]:
        q = self._embed([query])[0]
        sims = self.embeddings @ q / (
            np.linalg.norm(self.embeddings, axis=1) * np.linalg.norm(q) + 1e-9)
        order = sims.argsort()[::-1][:k]
        return [RetrievedChunk(doc_id=self.docs[i].doc_id, source=self.docs[i].source,
                               text=self.docs[i].text, score=float(sims[i]))
                for i in order]

    def _keyword_search(self, query: str, k: int) -> list[RetrievedChunk]:
        terms = set(re.findall(r"[a-z0-9]+", query.lower()))
        scored = []
        for d in self.docs:
            text_terms = re.findall(r"[a-z0-9]+", d.text.lower())
            if not text_terms:
                continue
            overlap = sum(1 for t in text_terms if t in terms)
            score = overlap / len(text_terms) ** 0.5
            if overlap:
                scored.append((score, d))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [RetrievedChunk(doc_id=d.doc_id, source=d.source, text=d.text, score=float(s))
                for s, d in scored[:k]]


# ── Structured route (deterministic) ────────────────────────────────────

_MEASURE_HINTS = {
    MeasureCode.CDC: ["diabetes", "diabetic", "hba1c", "a1c", "cdc"],
    MeasureCode.EED: ["eye", "retinal", "eed", "ophthalm"],
    MeasureCode.BCS: ["breast", "mammogram", "bcs", "cancer"],
    MeasureCode.CBP: ["blood pressure", "hypertension", "cbp", "bp"],
}
_LIST_TRIGGERS = ["which member", "list", "who has", "who are", "show me", "how many member"]


def _detect_structured(question: str) -> MeasureCode | None:
    q = question.lower()
    if not any(t in q for t in _LIST_TRIGGERS):
        return None
    if not any(w in q for w in ["gap", "open", "non-compliant", "noncompliant", "overdue", "missing"]):
        return None
    for measure, hints in _MEASURE_HINTS.items():
        if any(h in q for h in hints):
            return measure
    return None


class Answer(BaseModel):
    route: str            # "Structured" | "Semantic"
    answer: str
    sources: list[str] = []
    members: list[dict] = []


def answer_question(question: str, kb: KnowledgeBase, store: DataStore,
                    results: list[MeasureResult]) -> Answer:
    measure = _detect_structured(question)
    if measure is not None:
        return _answer_structured(measure, store, results)
    return _answer_semantic(question, kb)


def _answer_structured(measure: MeasureCode, store: DataStore,
                       results: list[MeasureResult]) -> Answer:
    rows = []
    for r in results:
        if r.measure == measure and r.is_open_gap:
            m = store.member(r.member_id)
            rows.append({"member_id": r.member_id,
                         "name": f"{m.first_name} {m.last_name}" if m else "",
                         "reason": r.reason})
    name = MEASURE_NAMES[measure]
    answer = (f"{len(rows)} member(s) have an open {measure.value} ({name}) gap. "
              "Listed below (computed directly from the deterministic engine).")
    return Answer(route="Structured", answer=answer,
                  sources=["Deterministic measure engine"], members=rows)


_SYSTEM = """You are ClearGap AI's assistant for healthcare quality teams. Answer the \
user's question using ONLY the provided context (HEDIS measure specs and member \
compliance summaries). If the answer isn't in the context, say so. Be concise and cite \
which sources you used."""


def _answer_semantic(question: str, kb: KnowledgeBase) -> Answer:
    chunks = kb.search(question, k=5)
    sources = [c.source for c in chunks]

    if not config.OPENAI_API_KEY:
        # Offline: return the most relevant retrieved context, clearly labelled.
        if not chunks:
            return Answer(route="Semantic", answer="No relevant context found.", sources=[])
        body = "\n\n".join(f"[{c.source}]\n{c.text[:400]}" for c in chunks[:3])
        return Answer(route="Semantic",
                      answer="(Offline retrieval — no API key set; showing the most "
                             "relevant grounded context.)\n\n" + body, sources=sources)

    from openai import OpenAI
    client = OpenAI(api_key=config.OPENAI_API_KEY)
    context = "\n\n".join(f"[{c.source}]\n{c.text}" for c in chunks)
    resp = client.chat.completions.create(
        model=config.OPENAI_MODEL, temperature=0,
        messages=[
            {"role": "system", "content": _SYSTEM},
            {"role": "user", "content": f"Context:\n{context}\n\nQuestion: {question}"},
        ],
    )
    return Answer(route="Semantic", answer=resp.choices[0].message.content, sources=sources)
