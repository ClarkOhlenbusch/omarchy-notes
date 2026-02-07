"""Note generation engine using llama.cpp"""

import os
from pathlib import Path
from typing import Optional

from loguru import logger

# Conditional import for llama-cpp-python (optional dependency for Phase 1)
try:
    from llama_cpp import Llama

    LLAMA_AVAILABLE = True
except ImportError:
    LLAMA_AVAILABLE = False
    logger.warning("llama-cpp-python not installed, note generation disabled")


class NoteGenerator:
    """Generate notes using llama.cpp"""

    def __init__(
        self,
        model_path: str,
        n_ctx: int = 4096,
        n_threads: int = 4,
        n_gpu_layers: int = 0,
        temperature: float = 0.7,
        max_tokens: int = 500,
    ):
        if not LLAMA_AVAILABLE:
            raise RuntimeError("llama-cpp-python not installed")

        self.model_path = Path(model_path).expanduser()
        self.n_ctx = n_ctx
        self.n_threads = n_threads
        self.n_gpu_layers = n_gpu_layers
        self.temperature = temperature
        self.max_tokens = max_tokens

        if not self.model_path.exists():
            logger.warning(f"Model not found: {self.model_path}")
            logger.info("Note generation will be unavailable until model is downloaded")
            self.model = None
        else:
            logger.info(f"Loading LLM model: {self.model_path}")
            self.model = Llama(
                model_path=str(self.model_path),
                n_ctx=n_ctx,
                n_threads=n_threads,
                n_gpu_layers=n_gpu_layers,
                verbose=False,
            )
            logger.info("LLM model loaded")

    def generate(self, prompt: str, max_tokens: Optional[int] = None) -> str:
        """Generate text from prompt"""
        if not self.model:
            raise RuntimeError("Model not loaded")

        max_tokens = max_tokens or self.max_tokens

        try:
            response = self.model(
                prompt,
                max_tokens=max_tokens,
                temperature=self.temperature,
                stop=["</s>", "\n\n\n"],
                echo=False,
            )

            return response["choices"][0]["text"].strip()

        except Exception as e:
            logger.error(f"Generation error: {e}")
            raise

    def generate_summary(self, transcript_text: str) -> str:
        """Generate a summary from transcript"""
        prompt = f"""<s>[INST] You are a helpful assistant that creates concise meeting summaries.

Given the following transcript, create a brief summary (3-5 sentences) of the main topics discussed:

Transcript:
{transcript_text}

Summary: [/INST]"""

        return self.generate(prompt)

    def generate_action_items(self, transcript_text: str) -> str:
        """Extract action items from transcript"""
        prompt = f"""<s>[INST] You are a helpful assistant that extracts action items from meetings.

Given the following transcript, list all action items, tasks, and commitments mentioned:

Transcript:
{transcript_text}

Action Items:
- [/INST]"""

        return self.generate(prompt)

    def generate_key_points(self, transcript_text: str) -> str:
        """Extract key points from transcript"""
        prompt = f"""<s>[INST] You are a helpful assistant that identifies key points from meetings.

Given the following transcript, list the most important points and decisions:

Transcript:
{transcript_text}

Key Points:
- [/INST]"""

        return self.generate(prompt)

    def is_available(self) -> bool:
        """Check if generator is ready to use"""
        return self.model is not None

    def close(self) -> None:
        """Clean up resources"""
        if self.model:
            del self.model
            self.model = None
