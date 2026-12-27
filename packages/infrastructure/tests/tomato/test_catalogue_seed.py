"""Agreed Gemini/Groq catalogue seed stays unique and complete."""

from infrastructure.tomato.catalogue_seed import RETIRED_MODEL_NAMES, SEEDED_CATALOGUE


def test_seeded_catalogue_model_names_are_unique() -> None:
    names = [(spec.provider_slug, spec.model_name) for spec in SEEDED_CATALOGUE]
    assert len(names) == len(set(names))


def test_seeded_catalogue_covers_agreed_chat_and_embedding_models() -> None:
    names = {spec.model_name for spec in SEEDED_CATALOGUE}
    assert names == {
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite",
        "gemini-2.5-flash-lite",
        "gemini-3.8-flash",
        "gemini-3.6-flash",
        "gemini-3-flash-preview",
        "gemini-helium",
        "gemini-4-hydrogen",
        "gemma-4-26b-a4b-it",
        "gemma-4-31b-it",
        "openai/gpt-oss-20b",
        "openai/gpt-oss-120b",
        "qwen/qwen3.8-27b",
        "gemini-embedding-2",
    }
    embedding = next(spec for spec in SEEDED_CATALOGUE if spec.model_name == "gemini-embedding-2")
    assert embedding.is_embeddings_supported
    assert not embedding.is_streaming_supported
    chat = [spec for spec in SEEDED_CATALOGUE if spec.model_name != "gemini-embedding-2"]
    assert all(not spec.is_embeddings_supported for spec in chat)
    assert all(spec.requests_per_minute > 0 and spec.requests_per_day > 0 for spec in SEEDED_CATALOGUE)
    assert names.isdisjoint(RETIRED_MODEL_NAMES)


def test_retired_catalogue_models_are_the_old_defaults() -> None:
    assert RETIRED_MODEL_NAMES == frozenset({"gemini-2.0-flash", "llama-3.3-70b-versatile"})
