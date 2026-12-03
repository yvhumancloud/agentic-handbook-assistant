"""Chunk the handbook, embed it, and persist it in a local Chroma vector store.

    uv run python -m ai.ingest
"""
import re
from pathlib import Path

from langchain_chroma import Chroma
from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter

from .llm import embedding_name, get_embeddings

ROOT = Path(__file__).parent


def get_store() -> Chroma:
    # One collection per embedding model: vectors from different models must never mix.
    return Chroma(
        collection_name="handbook-" + re.sub(r"[^a-z0-9]+", "-", embedding_name().lower()).strip("-"),
        embedding_function=get_embeddings(),
        persist_directory=str(ROOT / ".chroma"),
        collection_metadata={"hnsw:space": "cosine"},
    )


def plain(markdown: str) -> str:
    """Flatten a markdown chunk to one line of prose: no heading lines, list markers or emphasis."""
    lines = [re.sub(r"^\s*([-*+]|\d+\.)\s+", "", line) for line in markdown.splitlines() if not line.lstrip().startswith("#")]
    return " ".join(re.sub(r"[*_`]+", "", " ".join(lines)).split())


def ingest() -> int:
    store = get_store()
    store.reset_collection()
    by_header = MarkdownHeaderTextSplitter([("#", "title"), ("##", "section"), ("###", "subsection")])
    by_size = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=50)
    docs = []
    for f in sorted((ROOT / "handbook").glob("*.md")):
        for d in by_size.split_documents(by_header.split_text(f.read_text())):
            d.metadata["source"] = f.name
            d.page_content = plain(d.page_content)
            if len(d.page_content) >= 40:  # skip heading-only fragments
                docs.append(d)
    store.add_documents(docs)
    return len(docs)


if __name__ == "__main__":
    print(f"Indexed {ingest()} chunks with {embedding_name()} embeddings")
