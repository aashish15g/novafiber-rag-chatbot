def retrieve_passages(question, embeddings, store, top_k, document_ids, source_url):
    """Embed a question, search Qdrant, and format retrieved passages."""
    vector = embeddings.encode([question], query=True)[0]
    points = store.search(vector, top_k, document_ids)
    passages = []
    for index, point in enumerate(points):
        p = point.payload
        passages.append({
            "source_id": f"S{index + 1}", "document_id": p["document_id"],
            "filename": p["filename"], "page_number": p["page_number"],
            "chunk_index": p["chunk_index"], "chunk_id": str(point.id),
            "excerpt": p["text"], "text": p["text"], "metadata": p.get("metadata", {}),
            "char_start": p.get("char_start"), "char_end": p.get("char_end"),
            "score": float(point.score),
            "source_url": source_url(p["document_id"], p["page_number"]),
            "passage_url": f"/sources/{p['document_id']}/{point.id}#passage"})
    return passages
