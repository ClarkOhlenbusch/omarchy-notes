"""Note generation using local LLMs"""

from .engine_v2 import NoteGeneratorV2, StreamingNoteGenerator, create_generator_from_config
from .templates import TemplateManager, NoteTemplate, TemplateSection
from .model_manager import ModelManager, RECOMMENDED_MODELS

__all__ = [
    # Legacy
    "NoteGenerator",
    # New v2 components
    "NoteGeneratorV2",
    "StreamingNoteGenerator",
    "create_generator_from_config",
    # Templates
    "TemplateManager",
    "NoteTemplate",
    "TemplateSection",
    # Model management
    "ModelManager",
    "RECOMMENDED_MODELS",
]


def __getattr__(name: str):
    """Lazy-load legacy generator to avoid optional import side effects."""
    if name == "NoteGenerator":
        from .engine import NoteGenerator

        return NoteGenerator
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
