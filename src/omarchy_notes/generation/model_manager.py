"""Model manager for downloading and managing local LLMs"""

import os
import urllib.request
from pathlib import Path
from typing import Optional, Callable

from loguru import logger


# Recommended models with 128K context window
RECOMMENDED_MODELS = {
    "lfm2-2.6b-transcript": {
        "name": "LFM2 2.6B Transcript",
        "description": "LiquidAI model specialized for on-device meeting summarization",
        "size_gb": 1.6,
        "context_window": 32768,
        "recommended_quant": "Q4_K_M",
        "hf_repo": "LiquidAI/LFM2-2.6B-Transcript-GGUF",
        "filename_template": "LFM2-2.6B-Transcript-{quant}.gguf",
        "recommended": True,
    },
    "granite-4.0-tiny": {
        "name": "Granite 4.0 Tiny Preview",
        "description": "IBM multilingual long-context instruct model with meeting summarization support",
        "size_gb": 4.2,
        "context_window": 131072,
        "recommended_quant": "Q4_K_M",
        "hf_repo": "ibm-granite/granite-4.0-tiny-preview-GGUF",
        "filename_template": "granite-4.0-tiny-preview-{quant}.gguf",
        "recommended": False,
    },
    "gemma-3-4b": {
        "name": "Gemma 3 4B Instruct",
        "description": "Google's Gemma 3 4B - best quality for note generation",
        "size_gb": 3.3,
        "context_window": 131072,
        "recommended_quant": "Q4_K_M",
        "hf_repo": "bartowski/gemma-3-4b-it-GGUF",
        "filename_template": "gemma-3-4b-it-{quant}.gguf",
        "recommended": True,
    },
    "llama-3.2-3b": {
        "name": "Llama 3.2 3B Instruct",
        "description": "Meta's Llama 3.2 3B - fastest inference",
        "size_gb": 2.0,
        "context_window": 131072,
        "recommended_quant": "Q4_K_M",
        "hf_repo": "bartowski/Llama-3.2-3B-Instruct-GGUF",
        "filename_template": "Llama-3.2-3B-Instruct-{quant}.gguf",
        "recommended": True,
    },
    "phi-4-mini": {
        "name": "Phi-4 Mini Instruct",
        "description": "Microsoft's Phi-4 Mini - excellent reasoning",
        "size_gb": 2.5,
        "context_window": 131072,
        "recommended_quant": "Q4_K_M",
        "hf_repo": "bartowski/Phi-4-mini-instruct-GGUF",
        "filename_template": "Phi-4-mini-instruct-{quant}.gguf",
        "recommended": False,
    },
    "qwen-2.5-7b": {
        "name": "Qwen 2.5 7B Instruct",
        "description": "Alibaba's Qwen 2.5 7B - higher quality, larger model",
        "size_gb": 4.5,
        "context_window": 131072,
        "recommended_quant": "Q4_K_M",
        "hf_repo": "bartowski/Qwen2.5-7B-Instruct-GGUF",
        "filename_template": "Qwen2.5-7B-Instruct-{quant}.gguf",
        "recommended": False,
    },
    "qwen-2.5-3b": {
        "name": "Qwen 2.5 3B Instruct",
        "description": "Alibaba's Qwen 2.5 3B - balanced option",
        "size_gb": 2.0,
        "context_window": 131072,
        "recommended_quant": "Q4_K_M",
        "hf_repo": "bartowski/Qwen2.5-3B-Instruct-GGUF",
        "filename_template": "Qwen2.5-3B-Instruct-{quant}.gguf",
        "recommended": True,
    },
}

# Hugging Face download base URL
HF_BASE_URL = "https://huggingface.co/{repo}/resolve/main/{filename}"


class ModelManager:
    """Manage local LLM models"""

    def __init__(self, models_dir: Optional[Path] = None):
        """
        Initialize model manager

        Args:
            models_dir: Directory to store downloaded models
        """
        if models_dir is None:
            self.models_dir = (
                Path.home() / ".local" / "share" / "omarchy-notes" / "models"
            )
        else:
            self.models_dir = Path(models_dir)

        self.models_dir.mkdir(parents=True, exist_ok=True)

    def list_available_models(self) -> dict:
        """List all recommended models with metadata"""
        return RECOMMENDED_MODELS.copy()

    def list_downloaded_models(self) -> list[dict]:
        """List models that have been downloaded"""
        downloaded = []

        for model_id, info in RECOMMENDED_MODELS.items():
            model_path = self.get_model_path(model_id)
            if model_path and model_path.exists():
                size_mb = model_path.stat().st_size / (1024 * 1024)
                downloaded.append(
                    {
                        "id": model_id,
                        "name": info["name"],
                        "path": str(model_path),
                        "size_mb": round(size_mb, 1),
                    }
                )

        return downloaded

    def get_model_path(self, model_id: str, quant: Optional[str] = None) -> Optional[Path]:
        """
        Get the path where a model should be stored

        Args:
            model_id: Model identifier
            quant: Quantization type (default: model's recommended)

        Returns:
            Path to model file or None if model not found
        """
        if model_id not in RECOMMENDED_MODELS:
            return None

        info = RECOMMENDED_MODELS[model_id]
        quant = quant or info["recommended_quant"]
        filename = info["filename_template"].format(quant=quant)

        return self.models_dir / filename

    def is_model_downloaded(self, model_id: str, quant: Optional[str] = None) -> bool:
        """Check if a model is already downloaded"""
        path = self.get_model_path(model_id, quant)
        return path is not None and path.exists()

    def download_model(
        self,
        model_id: str,
        quant: Optional[str] = None,
        progress_callback: Optional[Callable] = None,
    ) -> Path:
        """
        Download a model from Hugging Face

        Args:
            model_id: Model identifier from RECOMMENDED_MODELS
            quant: Quantization type (default: model's recommended)
            progress_callback: Optional callback(bytes_downloaded, total_bytes)

        Returns:
            Path to downloaded model

        Raises:
            ValueError: If model_id is invalid
            RuntimeError: If download fails
        """
        if model_id not in RECOMMENDED_MODELS:
            available = ", ".join(RECOMMENDED_MODELS.keys())
            raise ValueError(f"Unknown model: {model_id}. Available: {available}")

        info = RECOMMENDED_MODELS[model_id]
        quant = quant or info["recommended_quant"]
        filename = info["filename_template"].format(quant=quant)

        output_path = self.models_dir / filename

        # Check if already downloaded
        if output_path.exists():
            logger.info(f"Model already downloaded: {output_path}")
            return output_path

        # Build download URL
        download_url = HF_BASE_URL.format(repo=info["hf_repo"], filename=filename)

        logger.info(f"Downloading {info['name']} ({quant})...")
        logger.info(f"URL: {download_url}")
        logger.info(f"Size: ~{info['size_gb']} GB")
        logger.info(f"Destination: {output_path}")

        try:
            # Download with progress
            downloaded = 0
            last_log = 0
            chunk_size = 8192 * 1024  # 8MB chunks

            def report_progress(block_num, block_size, total_size):
                nonlocal downloaded, last_log
                downloaded = block_num * block_size
                if progress_callback and total_size > 0:
                    progress_callback(min(downloaded, total_size), total_size)
                # Log progress every 100MB
                if downloaded - last_log >= 100 * 1024 * 1024:
                    if total_size > 0:
                        pct = (min(downloaded, total_size) / total_size) * 100
                        logger.info(f"Downloaded: {pct:.1f}%")
                    else:
                        logger.info(f"Downloaded: {downloaded / (1024*1024):.1f} MB")
                    last_log = downloaded

            urllib.request.urlretrieve(download_url, output_path, reporthook=report_progress)

            logger.info(f"Download complete: {output_path}")
            return output_path

        except Exception as e:
            # Clean up partial download
            if output_path.exists():
                output_path.unlink()
            raise RuntimeError(f"Failed to download model: {e}")

    def delete_model(self, model_id: str, quant: Optional[str] = None) -> bool:
        """
        Delete a downloaded model

        Args:
            model_id: Model identifier
            quant: Quantization type

        Returns:
            True if deleted, False if not found
        """
        path = self.get_model_path(model_id, quant)
        if path and path.exists():
            path.unlink()
            logger.info(f"Deleted model: {path}")
            return True
        return False

    def get_model_info(self, model_id: str) -> Optional[dict]:
        """Get information about a model"""
        return RECOMMENDED_MODELS.get(model_id)

    def recommend_model(self) -> str:
        """Get the recommended model ID for the user's system"""
        # Check available RAM to recommend appropriately
        try:
            import psutil

            ram_gb = psutil.virtual_memory().total / (1024**3)

            # Meeting-focused default: use the transcript-specialized model when possible.
            if ram_gb >= 24:
                return "granite-4.0-tiny"  # Better multilingual and long-context quality
            if ram_gb >= 8:
                return "lfm2-2.6b-transcript"  # Specialized for meeting summarization
            return "lfm2-2.6b-transcript"  # Small and specialized
        except ImportError:
            # Default to specialized option if psutil not available
            return "lfm2-2.6b-transcript"


def get_default_model_manager() -> ModelManager:
    """Get the default model manager instance"""
    return ModelManager()
