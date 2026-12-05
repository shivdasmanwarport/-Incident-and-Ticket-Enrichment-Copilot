import argparse
import os

from rag.retrieval.tool import get_rag_index


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate and build the local support-document index.")
    parser.add_argument(
        "--strategy",
        choices=("recursive", "semantic"),
        default=os.getenv("RAG_CHUNKING_STRATEGY", "recursive"),
        help="Chunking strategy (default: RAG_CHUNKING_STRATEGY or recursive).",
    )
    arguments = parser.parse_args()
    index = get_rag_index(arguments.strategy)
    print(f"Stored {len(index.chunks)} chunks in the persistent Chroma {arguments.strategy} collection.")


if __name__ == "__main__":
    main()