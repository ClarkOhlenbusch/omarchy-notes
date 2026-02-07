"""Note generation engine v2 with template support and 128K context models"""

import json
import os
from pathlib import Path
from typing import Optional

from loguru import logger

# Conditional imports
llama_available = False
try:
    from llama_cpp import Llama

    llama_available = True
except ImportError:
    pass

from omarchy_notes.generation.model_manager import ModelManager
from omarchy_notes.generation.templates import TemplateManager


class NoteGeneratorV2:
    """
    Enhanced note generator with:
    - Template-based generation
    - 128K context window support
    - Structured output parsing
    - Multiple model backends
    """

    def __init__(
        self,
        model_path: str,
        n_ctx: int = 131072,  # 128K context
        n_threads: int = 4,
        n_gpu_layers: int = 0,
        temperature: float = 0.3,  # Lower for structured output
        max_tokens: int = 2000,
        templates_dir: Optional[Path] = None,
    ):
        """
        Initialize the note generator

        Args:
            model_path: Path to GGUF model file
            n_ctx: Context window size (default 128K)
            n_threads: Number of CPU threads
            n_gpu_layers: Number of layers to offload to GPU
            temperature: Generation temperature (lower = more focused)
            max_tokens: Maximum tokens to generate
            templates_dir: Directory containing templates
        """
        if not llama_available:
            raise RuntimeError("llama-cpp-python not installed")

        self.model_path = Path(model_path).expanduser()
        self.n_ctx = n_ctx
        self.n_threads = n_threads
        self.n_gpu_layers = n_gpu_layers
        self.temperature = temperature
        self.max_tokens = max_tokens

        self.template_manager = TemplateManager(templates_dir)
        self.model: Optional[Llama] = None

        # Load model if available
        if self.model_path.exists():
            self._load_model()
        else:
            logger.warning(f"Model not found: {self.model_path}")
            logger.info("Note generation will be unavailable until model is downloaded")

    def _load_model(self) -> None:
        """Load the LLM model"""
        logger.info(f"Loading LLM model: {self.model_path}")
        logger.info(f"Context window: {self.n_ctx:,} tokens")
        logger.info(f"Using {self.n_threads} threads")

        self.model = Llama(
            model_path=str(self.model_path),
            n_ctx=self.n_ctx,
            n_threads=self.n_threads,
            n_gpu_layers=self.n_gpu_layers,
            verbose=False,
        )
        logger.info("LLM model loaded successfully")

    def _count_tokens(self, text: str) -> int:
        """Count tokens in text using the model's tokenizer"""
        if not self.model:
            # Rough estimate: ~4 chars per token
            return len(text) // 4
        return len(self.model.tokenize(text.encode()))

    def _truncate_transcript(self, transcript: str, max_tokens: int) -> str:
        """
        Truncate transcript to fit within token budget
        Keeps the most recent content
        """
        current_tokens = self._count_tokens(transcript)

        if current_tokens <= max_tokens:
            return transcript

        # Truncate from the beginning (keep recent content)
        chars_to_keep = max_tokens * 4  # Rough estimate
        truncated = transcript[-chars_to_keep:]

        # Try to find a sentence boundary
        for boundary in [". ", "\n\n", "\n"]:
            idx = truncated.find(boundary)
            if idx > 0 and idx < len(truncated) * 0.1:
                truncated = truncated[idx + len(boundary):]
                break

        logger.warning(
            f"Transcript truncated from {current_tokens} to ~{max_tokens} tokens"
        )
        return f"...[truncated]\n\n{truncated}"

    def generate_notes(
        self,
        transcript: str,
        template_id: str = "general",
        user_memos: Optional[str] = None,
        meeting_title: str = "Meeting Notes",
    ) -> dict:
        """
        Generate structured notes from transcript

        Args:
            transcript: Meeting transcript text
            template_id: Template to use for generation
            user_memos: Optional notes taken by user during meeting
            meeting_title: Title of the meeting

        Returns:
            Dictionary with:
                - markdown: Formatted markdown notes
                - sections: Structured sections dict
                - template_id: Template used
                - metadata: Generation metadata
        """
        if not self.model:
            raise RuntimeError("Model not loaded")

        template = self.template_manager.get_template(template_id)
        if not template:
            fallback_id = None
            if self.template_manager.get_template("general"):
                fallback_id = "general"
            else:
                ids = self.template_manager.get_template_ids()
                fallback_id = ids[0] if ids else None

            if not fallback_id:
                raise ValueError(
                    f"Template not found: {template_id} and no fallback templates available"
                )

            logger.warning(
                f"Template not found: {template_id}. Falling back to: {fallback_id}"
            )
            template_id = fallback_id
            template = self.template_manager.get_template(template_id)

        # Calculate token budget
        # Reserve tokens for: system prompt, user memos, output, and margin
        system_prompt = self.template_manager.build_generation_prompt(
            template_id, "", user_memos
        )
        system_tokens = self._count_tokens(system_prompt)
        output_budget = self.max_tokens
        margin = 500  # Safety margin

        available_for_transcript = self.n_ctx - system_tokens - output_budget - margin

        if available_for_transcript < 1000:
            logger.warning(
                f"Very limited context available ({available_for_transcript} tokens). "
                "Consider using a smaller template or increasing n_ctx."
            )
            available_for_transcript = 1000

        # Truncate transcript if needed
        truncated_transcript = self._truncate_transcript(
            transcript, available_for_transcript
        )

        # Build full prompt
        prompt = self.template_manager.build_generation_prompt(
            template_id, truncated_transcript, user_memos
        )

        logger.info(f"Generating notes using template: {template_id}")
        logger.debug(f"Prompt tokens: {self._count_tokens(prompt)}")

        try:
            # Generate
            response = self.model(
                prompt,
                max_tokens=self.max_tokens,
                temperature=self.temperature,
                stop=["<|user|>", "<|system|>", "</s>"],
                echo=False,
            )

            generated_text = response["choices"][0]["text"].strip()

            # Parse sections
            sections = self.template_manager.parse_generated_notes(
                template_id, generated_text
            )

            # Format final markdown
            markdown = self.template_manager.format_notes_markdown(
                template_id, sections, meeting_title
            )

            metadata = {
                "template": template_id,
                "model": str(self.model_path.name),
                "tokens_input": self._count_tokens(prompt),
                "tokens_output": self._count_tokens(generated_text),
                "temperature": self.temperature,
                "transcript_truncated": truncated_transcript != transcript,
            }

            return {
                "markdown": markdown,
                "sections": sections,
                "template_id": template_id,
                "metadata": metadata,
            }

        except Exception as e:
            logger.error(f"Note generation failed: {e}")
            raise

    def generate_summary(self, transcript: str) -> str:
        """Quick summary generation (legacy compatibility)"""
        result = self.generate_notes(transcript, template_id="general")
        return result["sections"].get("summary", result["markdown"])

    def generate_action_items(self, transcript: str) -> str:
        """Extract action items (legacy compatibility)"""
        result = self.generate_notes(transcript, template_id="general")
        return result["sections"].get("action_items", "")

    def is_available(self) -> bool:
        """Check if generator is ready to use"""
        return self.model is not None

    def close(self) -> None:
        """Clean up resources"""
        if self.model:
            del self.model
            self.model = None
            logger.info("Model unloaded")


class StreamingNoteGenerator:
    """
    Generator that produces incremental notes during a meeting
    """

    def __init__(self, generator: NoteGeneratorV2):
        self.generator = generator
        self.transcript_buffer: list[str] = []
        self.last_generation_time: float = 0
        self.accumulated_notes: dict = {}

    def add_transcript(self, text: str) -> None:
        """Add transcript segment to buffer"""
        self.transcript_buffer.append(text)

    def should_generate(self, min_interval_seconds: int = 180) -> bool:
        """Check if enough time/content has passed to generate"""
        import time

        elapsed = time.time() - self.last_generation_time
        return elapsed >= min_interval_seconds and len(self.transcript_buffer) > 0

    def generate_incremental(self) -> Optional[dict]:
        """Generate notes from accumulated transcript"""
        if not self.transcript_buffer:
            return None

        transcript = "\n".join(self.transcript_buffer)

        try:
            result = self.generator.generate_notes(transcript)
            self.accumulated_notes = result
            self.last_generation_time = time.time()
            return result
        except Exception as e:
            logger.error(f"Incremental generation failed: {e}")
            return None

    def get_current_notes(self) -> dict:
        """Get the most recent notes"""
        return self.accumulated_notes

    def finalize(self) -> dict:
        """Generate final notes from complete transcript"""
        if not self.transcript_buffer:
            return {}

        transcript = "\n".join(self.transcript_buffer)
        return self.generator.generate_notes(transcript)


def create_generator_from_config(config: dict) -> NoteGeneratorV2:
    """
    Create a NoteGeneratorV2 from configuration dictionary

    Args:
        config: Configuration dict with generation settings

    Returns:
        Configured NoteGeneratorV2 instance
    """
    gen_config = config.get("generation", {})

    model_path = gen_config.get("model_path", "")
    if model_path.startswith("~/"):
        model_path = os.path.expanduser(model_path)

    return NoteGeneratorV2(
        model_path=model_path,
        n_ctx=gen_config.get("n_ctx", 131072),
        n_threads=gen_config.get("n_threads", 4),
        n_gpu_layers=gen_config.get("n_gpu_layers", 0),
        temperature=gen_config.get("temperature", 0.3),
        max_tokens=gen_config.get("max_tokens", 2000),
    )
