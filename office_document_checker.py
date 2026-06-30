import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import List, Dict, Optional

try:
    import docx  # type: ignore
except ImportError:  # pragma: no cover
    docx = None

try:
    from pypdf import PdfReader  # type: ignore
except ImportError:  # pragma: no cover
    PdfReader = None


def extract_text_from_file(file_path: Path) -> str:
    suffix = file_path.suffix.lower()

    if suffix in {".txt", ".md", ".rst"}:
        return file_path.read_text(encoding="utf-8", errors="ignore")

    if suffix == ".docx":
        if docx is None:
            raise RuntimeError("python-docx is required for .docx files. Install it with: pip install python-docx")
        document = docx.Document(str(file_path))
        return "\n".join(paragraph.text for paragraph in document.paragraphs if paragraph.text.strip())

    if suffix == ".pdf":
        if PdfReader is None:
            raise RuntimeError("pypdf is required for .pdf files. Install it with: pip install pypdf")
        reader = PdfReader(str(file_path))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(pages)

    raise ValueError(f"Unsupported file type: {suffix}")


def load_knowledge_base(folder: Path) -> List[str]:
    if not folder.exists():
        return []

    chunks: List[str] = []
    for path in sorted(folder.rglob("*")):
        if path.is_file() and path.suffix.lower() in {".txt", ".md", ".rst"}:
            text = path.read_text(encoding="utf-8", errors="ignore")
            chunks.extend(chunk_text(text))
    return chunks


def chunk_text(text: str, chunk_size: int = 500, overlap: int = 80) -> List[str]:
    if not text.strip():
        return []

    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    chunks: List[str] = []
    current = ""

    for sentence in sentences:
        if not sentence.strip():
            continue
        if len(current) + len(sentence) < chunk_size:
            current = f"{current} {sentence}".strip()
        else:
            if current:
                chunks.append(current)
            current = sentence

    if current:
        chunks.append(current)

    return [c for c in chunks if c.strip()]


def tokenize(text: str) -> List[str]:
    return re.findall(r"[a-zA-Z0-9]+", text.lower())


def score_overlap(query: str, candidate: str) -> float:
    query_tokens = set(tokenize(query))
    candidate_tokens = set(tokenize(candidate))
    if not query_tokens:
        return 0.0
    return len(query_tokens & candidate_tokens) / len(query_tokens)


def retrieve_context(query: str, knowledge_base: List[str], top_k: int = 3) -> List[str]:
    if not knowledge_base:
        return []

    scored = [(chunk, score_overlap(query, chunk)) for chunk in knowledge_base]
    scored = sorted(scored, key=lambda item: item[1], reverse=True)
    top_matches = [chunk for chunk, score in scored if score > 0][:top_k]
    return top_matches or [knowledge_base[0]]


def heuristic_review(document_text: str, context_chunks: List[str]) -> Dict[str, object]:
    doc_lower = document_text.lower()
    findings: List[Dict[str, object]] = []

    required_terms = [
        ("approval", "approval or sign-off reference"),
        ("date", "date reference"),
        ("signature", "signature or signatory reference"),
        ("confidential", "confidentiality statement"),
    ]

    for term, label in required_terms:
        if re.search(rf"\b{re.escape(term)}\b", doc_lower):
            continue
        if any(term in chunk.lower() for chunk in context_chunks):
            findings.append(
                {
                    "issue": f"Missing {label}",
                    "evidence": f"The knowledge base suggests this document should include '{term}', but it was not found.",
                    "severity": "medium",
                }
            )

    if not findings:
        findings.append(
            {
                "issue": "No obvious compliance issues detected",
                "evidence": "The document appears to contain the expected topics based on the retrieved context.",
                "severity": "low",
            }
        )

    recommended_actions = [
        "Add any missing approval or signature details.",
        "Confirm that key dates and confidentiality language are present.",
        "Review the document against the retrieved policy context before final approval.",
    ]

    return {
        "summary": "Heuristic review completed using retrieved office-document context.",
        "findings": findings,
        "recommended_actions": recommended_actions,
        "confidence": "medium",
    }


def maybe_llm_review(document_text: str, context_chunks: List[str]) -> Optional[Dict[str, object]]:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return None

    try:
        from openai import OpenAI  # type: ignore
    except ImportError:  # pragma: no cover
        return None

    try:
        client = OpenAI(api_key=api_key)
        context_text = "\n".join(context_chunks[:3])
        prompt = f"""
You are an office document compliance reviewer.
Review the document below using the provided context.
Return JSON with: summary, findings (list of issue/evidence/severity), recommended_actions, confidence.

Document:
{document_text}

Context:
{context_text}
"""
        response = client.responses.create(
            model="gpt-4o-mini",
            input=prompt,
            temperature=0,
        )
        content = response.output_text
        return json.loads(content)
    except Exception:
        return None


def analyze_document(document_text: str, knowledge_base: List[str]) -> Dict[str, object]:
    context = retrieve_context(document_text, knowledge_base, top_k=3)
    llm_result = maybe_llm_review(document_text, context)
    if llm_result is not None:
        return llm_result
    return heuristic_review(document_text, context)


def main() -> int:
    parser = argparse.ArgumentParser(description="Review office documents against a local knowledge base")
    parser.add_argument("--document", required=True, help="Path to the source document (.txt, .md, .docx, .pdf)")
    parser.add_argument("--knowledge-base", default="knowledge_base", help="Path to a folder containing reference documents")
    parser.add_argument("--output", help="Optional JSON output path")
    args = parser.parse_args()

    document_path = Path(args.document)
    knowledge_path = Path(args.knowledge_base)

    if not document_path.exists():
        print(f"Document not found: {document_path}", file=sys.stderr)
        return 2

    document_text = extract_text_from_file(document_path)
    knowledge_base = load_knowledge_base(knowledge_path)
    result = analyze_document(document_text, knowledge_base)

    if args.output:
        output_path = Path(args.output)
        output_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
        print(f"Report written to {output_path}")

    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
