from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
from langchain_core.embeddings import Embeddings


class LocalEmbeddings(Embeddings):
    """Embeddings from the small model that ships with Chroma (all-MiniLM-L6-v2), which runs on this computer."""
    def __init__(self):
        self.model = DefaultEmbeddingFunction()

    def embed_documents(self, texts):
        """Embed a list of texts."""
        return [[float(value) for value in vector] for vector in self.model(texts)]

    def embed_query(self, text):
        """Embed a single search text."""
        return self.embed_documents([text])[0]
