
from pathlib import Path
from langchain_chroma import Chroma
from fastembed import TextEmbedding

DB_PATH = Path(__file__).resolve().parents[1] / "chroma_db"
COLLECTION_NAME = "hospital_documents_fastembed"


class FastEmbedAdapter:
    def __init__(self):
        self.model = TextEmbedding(
            model_name="BAAI/bge-small-en-v1.5"
        )

    def embed_documents(self, texts):
        return [vector.tolist() for vector in self.model.embed(texts)]

    def embed_query(self, text):
        return next(self.model.query_embed(text)).tolist()


embeddings = FastEmbedAdapter()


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
    vector_store.delete(where={"document_id": document_id})
    return True
