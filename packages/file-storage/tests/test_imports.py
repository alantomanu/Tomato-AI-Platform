"""Tests for package imports and architecture rules."""

import inspect
from pathlib import Path


def test_package_can_be_imported() -> None:
    """Test that the file_storage package can be imported."""
    import file_storage

    assert file_storage is not None


def test_interfaces_can_be_imported() -> None:
    """Test that interfaces can be imported from package root."""
    from file_storage import FileDownloader, FileStorageService, FileUploader

    assert FileStorageService is not None
    assert FileUploader is not None
    assert FileDownloader is not None


def test_models_can_be_imported() -> None:
    """Test that models can be imported from package root."""
    from file_storage import (
        DownloadResult,
        FileMetadata,
        FileReference,
        UploadRequest,
        UploadResult,
    )

    assert FileReference is not None
    assert FileMetadata is not None
    assert UploadRequest is not None
    assert UploadResult is not None
    assert DownloadResult is not None


def test_all_exports_are_defined() -> None:
    """Test that __all__ contains all expected exports."""
    import file_storage

    expected_exports = {
        "FileStorageService",
        "FileUploader",
        "FileDownloader",
        "FileReference",
        "FileMetadata",
        "UploadRequest",
        "UploadResult",
        "DownloadResult",
    }

    assert set(file_storage.__all__) == expected_exports


def test_no_provider_specific_imports() -> None:
    """Test that package does not import provider-specific libraries."""
    package_dir = Path(__file__).parent.parent / "src" / "file_storage"

    # List of forbidden imports that indicate provider coupling
    forbidden_imports = [
        "boto3",  # AWS S3
        "botocore",  # AWS SDK
        "azure.storage",  # Azure Blob Storage
        "google.cloud.storage",  # GCS
        "open",  # File system operations
        "pathlib",  # File system operations
        "os.path",  # File system operations
    ]

    # Check all Python files in the package
    for py_file in package_dir.rglob("*.py"):
        with open(py_file, encoding="utf-8") as f:
            content = f.read()

            for forbidden in forbidden_imports:
                # Allow pathlib in type hints but not for actual operations
                if forbidden == "pathlib":
                    # Check for actual usage, not just typing imports
                    if "from pathlib import Path" in content and "Path(" in content:
                        raise AssertionError(
                            f"{py_file} contains forbidden import/usage: {forbidden}"
                        )
                elif forbidden in content:
                    raise AssertionError(
                        f"{py_file} contains forbidden import: {forbidden}"
                    )


def test_interfaces_are_abstract() -> None:
    """Test that all interfaces are abstract."""
    from file_storage import FileDownloader, FileStorageService, FileUploader

    # Check that interfaces have abstract methods
    assert len(FileStorageService.__abstractmethods__) > 0
    assert len(FileUploader.__abstractmethods__) > 0
    assert len(FileDownloader.__abstractmethods__) > 0


def test_models_are_frozen() -> None:
    """Test that all models are frozen dataclasses."""
    from dataclasses import fields

    from file_storage import (
        DownloadResult,
        FileMetadata,
        FileReference,
        UploadRequest,
        UploadResult,
    )

    models = [
        FileReference,
        FileMetadata,
        UploadRequest,
        UploadResult,
        DownloadResult,
    ]

    for model in models:
        # Check that it has dataclass fields
        assert len(fields(model)) > 0

        # Check that it's frozen (immutable)
        assert model.__dataclass_fields__["file_name" if hasattr(model, "__annotations__") and "file_name" in model.__annotations__ else list(model.__dataclass_fields__.keys())[0]].metadata.get("frozen", False) or getattr(model, "__dataclass_params__").frozen


def test_all_interfaces_use_async() -> None:
    """Test that all interface methods are async."""
    from file_storage import FileDownloader, FileStorageService, FileUploader

    interfaces = [FileStorageService, FileUploader, FileDownloader]

    for interface in interfaces:
        for name, method in inspect.getmembers(interface, predicate=inspect.isfunction):
            # Skip private methods and __init__
            if name.startswith("_"):
                continue

            # Check that method is async (coroutine)
            if inspect.iscoroutinefunction(method):
                continue

            # If it's an abstractmethod, it should be async
            if hasattr(method, "__isabstractmethod__") and method.__isabstractmethod__:
                raise AssertionError(
                    f"{interface.__name__}.{name} is abstract but not async"
                )
