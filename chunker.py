from dataclasses import dataclass
from typing import List
from corpus import Document


@dataclass
class Chunk:
    chunk_id: str
    doc_id: str
    doc_type: str
    title: str
    text: str
    word_count: int


def chunk_document(
    doc: Document,
    chunk_size_words: int = 90,
    overlap_words: int = 20,
) -> List[Chunk]:
    """
    Splits clinical/policy documents into overlapping word windows.
    Why 90 words / 20 overlap:
      - Clinical notes have compact Assessment/Plan items (~40-80 words each).
      - 90 words preserves a full diagnosis + MEAT evidence in one chunk while
        keeping retrieval surgical (low token noise).
      - 20-word overlap prevents losing clinical qualifiers across boundaries.
    Scaling to long docs (>context window):
      - Same sliding-window chunker + section-header prefixing per chunk +
        top-K vector retrieval caps prompt tokens regardless of total doc length.
    """
    words = doc.content.split()
    chunks: List[Chunk] = []

    if len(words) <= chunk_size_words:
        chunks.append(
            Chunk(
                chunk_id=f"{doc.doc_id}:c0",
                doc_id=doc.doc_id,
                doc_type=doc.doc_type,
                title=doc.title,
                text=f"[{doc.doc_id} | {doc.title}]\n{doc.content}",
                word_count=len(words),
            )
        )
        return chunks

    step = max(1, chunk_size_words - overlap_words)
    idx = 0
    for start in range(0, len(words), step):
        window = words[start : start + chunk_size_words]
        if not window:
            break
        chunk_text = " ".join(window)
        chunks.append(
            Chunk(
                chunk_id=f"{doc.doc_id}:c{idx}",
                doc_id=doc.doc_id,
                doc_type=doc.doc_type,
                title=doc.title,
                text=f"[{doc.doc_id} | {doc.title}]\n{chunk_text}",
                word_count=len(window),
            )
        )
        idx += 1
        if start + chunk_size_words >= len(words):
            break

    return chunks


def build_chunks(docs: List[Document]) -> List[Chunk]:
    all_chunks: List[Chunk] = []
    for d in docs:
        all_chunks.extend(chunk_document(d))
    return all_chunks