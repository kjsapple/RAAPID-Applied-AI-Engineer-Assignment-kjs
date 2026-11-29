import argparse
import json
from dotenv import load_dotenv
from google import genai
from google.genai import types

from corpus import MOCK_CORPUS
from chunker import build_chunks
from retriever import InMemoryRetriever
from service import ClinicalRAGService
import tools as tool_module


def main():
    parser = argparse.ArgumentParser(description="RAAPID Grounded Clinical RAG Micro-Service")
    parser.add_argument("query", type=str, help="Natural language clinical/policy query")
    parser.add_argument("--prompt", choices=["v1", "v2"], default="v2")
    parser.add_argument("--simulate-timeout", action="store_true", help="Demo tool-timeout guardrail")
    args = parser.parse_args()

    load_dotenv()
    tool_module.SIMULATE_TOOL_TIMEOUT = args.simulate_timeout

    client = genai.Client(http_options=types.HttpOptions(timeout=30_000))
    chunks = build_chunks(MOCK_CORPUS)
    retriever = InMemoryRetriever(chunks, client, min_score=0.45)
    service = ClinicalRAGService(client, retriever)

    result = service.query(args.query, prompt_version=args.prompt)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()