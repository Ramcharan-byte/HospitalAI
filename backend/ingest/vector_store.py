
from pathlib import Path

from langchain_chroma import Chroma
from langchain_community.embeddings.fastembed import FastEmbedEmbeddings


# Initialize FastEmbed locally on the backend
embeddings = FastEmbedEmbeddings(
    model_name="BAAI/bge-small-en-v1.5"
)

# Database storage location
DB_PATH = Path(__file__).resolve().parents[1] / "chroma_db"

# Use a new collection because the embedding model has changed
COLLECTION_NAME = "hospital_documents_fastembed"


def get_vector_store():
    return Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=embeddings,
        persist_directory=str(DB_PATH)
    )


def store_documents(chunks, document_id: str):
    vector_store = get_vector_store()

    for chunk in chunks:
        chunk.metadata["document_id"] = document_id

    vector_store.add_documents(chunks)

    return vector_store


def delete_document_vectors(document_id: str):
    vector_store = get_vector_store()

    vector_store.delete(
        where={"document_id": document_id}
    )

    return True
