from dotenv import load_dotenv
from google import genai
from corpus import MOCK_CORPUS
from chunker import build_chunks
from retriever import InMemoryRetriever
from tools import lookup_icd10_hcc

load_dotenv()
client = genai.Client()

chunks = build_chunks(MOCK_CORPUS)
print(f"Total chunks created: {len(chunks)}")

retriever = InMemoryRetriever(chunks, client, min_score=0.45)

for q in [
    "What HCC codes apply to Patient P-101's diabetes and kidney disease?",
    "Can we code Patient P-102's pulmonary hypertension?",
    "What is the dosage protocol for chemotherapy in stage 4 glioblastoma?",
]:
    print(f"\nQUERY: {q}")
    hits = retriever.retrieve(q, top_k=3)
    print(f"  Retrieved {len(hits)} chunks:")
    for chunk, score in hits:
        print(f"    - {chunk.chunk_id} (score={score})")

print("\nTOOL TEST:", lookup_icd10_hcc("E11.22"))