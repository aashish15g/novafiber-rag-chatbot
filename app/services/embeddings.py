class EmbeddingService:
    def __init__(self, name, device="cpu", cache_folder=None, dimension=1024, batch_size=8):
        self.dimension = dimension
        self.batch_size = batch_size
        self.name = name
        self.device = device
        self.cache_folder = str(cache_folder) if cache_folder else None
        self.model = None

    def load(self):
        from sentence_transformers import SentenceTransformer

        self.model = SentenceTransformer(
            self.name, device=self.device, cache_folder=self.cache_folder)
        if self.model.get_sentence_embedding_dimension() != self.dimension:
            raise ValueError("Embedding dimension does not match EMBEDDING_DIMENSION.")

    @property
    def tokenizer(self):
        return self.model.tokenizer

    def encode(self, texts, query=False):
        """Embed passages or questions as normalized vectors."""
        options = {"prompt_name": "query"} if query else {}
        return self.model.encode(
            texts, batch_size=self.batch_size, normalize_embeddings=True, **options).tolist()
