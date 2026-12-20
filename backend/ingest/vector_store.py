
from pathlib import Path

from langchain_chroma import Chroma
from langchain_ollama import OllamaEmbeddings


# Initialize Ollama embedding model
embeddings = OllamaEmbeddings(
    model="nomic-embed-text"
)

# Database storage location
DB_PATH = Path(__file__).resolve().parents[1] / "chroma_db"

COLLECTION_NAME = "hospital_documents"


def get_vector_store():
    return Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=embeddings,
        persist_directory=str(DB_PATH)
    )


def store_documents(chunks, document_id: str):
    # Connect to ChromaDB
    vector_store = get_vector_store()

    # Attach the uploaded PDF's ID to every chunk
    for chunk in chunks:
        chunk.metadata["document_id"] = document_id

    # Store chunks and their embeddings
    vector_store.add_documents(chunks)

    return vector_store


def delete_document_vectors(document_id: str):
    # Connect to ChromaDB
    vector_store = get_vector_store()

    # Delete only chunks belonging to this document
    vector_store.delete(
        where={"document_id": document_id}
    )

    return True
