"""Configuration management with YAML and defaults"""

import os
from pathlib import Path
from typing import Optional

import yaml
from pydantic import Field
from pydantic_settings import BaseSettings


class AudioConfig(BaseSettings):
    """Audio capture configuration"""

    sample_rate: int = Field(default=48000, description="Audio sample rate in Hz")
    channels: int = Field(default=1, description="Number of audio channels (mono)")
    chunk_size: int = Field(default=4096, description="Audio buffer chunk size")
    system_volume: float = Field(default=0.6, description="System audio volume (0.0-1.0)")
    mic_volume: float = Field(default=0.8, description="Microphone volume (0.0-1.0)")
    system_device_name: Optional[str] = Field(
        default=None, description="System audio monitor device name"
    )
    mic_device_name: Optional[str] = Field(default=None, description="Microphone device name")


class TranscriptionConfig(BaseSettings):
    """Transcription engine configuration"""

    model: str = Field(default="medium.en", description="faster-whisper model size")
    device: str = Field(default="cpu", description="Device to run on (cpu/cuda)")
    compute_type: str = Field(default="int8", description="Computation type for quantization")
    chunk_duration: int = Field(default=10, description="Audio chunk duration in seconds")
    overlap_duration: int = Field(default=2, description="Overlap between chunks in seconds")
    vad_enabled: bool = Field(default=True, description="Enable voice activity detection")
    vad_threshold: float = Field(default=0.5, description="VAD probability threshold")


class GenerationConfig(BaseSettings):
    """Note generation configuration"""

    model_path: str = Field(
        default="~/.local/share/omarchy-notes/models/llama/mistral-7b-instruct.Q4_K_M.gguf",
        description="Path to llama.cpp model file",
    )
    n_ctx: int = Field(default=4096, description="Context window size")
    n_threads: int = Field(default=4, description="Number of CPU threads")
    n_gpu_layers: int = Field(default=0, description="Number of layers to offload to GPU")
    temperature: float = Field(default=0.7, description="Generation temperature")
    max_tokens: int = Field(default=500, description="Maximum tokens to generate")
    auto_generate: bool = Field(default=True, description="Auto-generate notes during recording")
    time_interval: int = Field(default=300, description="Time-based generation interval (seconds)")
    silence_duration: int = Field(
        default=60, description="Silence duration to trigger generation (seconds)"
    )


class GUIConfig(BaseSettings):
    """GUI configuration"""

    theme: str = Field(default="auto", description="Theme (auto/light/dark)")
    auto_scroll: bool = Field(default=True, description="Auto-scroll transcript view")
    window_width: int = Field(default=1200, description="Default window width")
    window_height: int = Field(default=800, description="Default window height")


class ApplicationConfig(BaseSettings):
    """Application-level configuration"""

    data_dir: str = Field(
        default="~/.local/share/omarchy-notes", description="Data directory path"
    )
    config_dir: str = Field(
        default="~/.config/omarchy-notes", description="Config directory path"
    )
    log_level: str = Field(default="INFO", description="Logging level")


class Config(BaseSettings):
    """Main configuration class"""

    application: ApplicationConfig = Field(default_factory=ApplicationConfig)
    audio: AudioConfig = Field(default_factory=AudioConfig)
    transcription: TranscriptionConfig = Field(default_factory=TranscriptionConfig)
    generation: GenerationConfig = Field(default_factory=GenerationConfig)
    gui: GUIConfig = Field(default_factory=GUIConfig)

    @classmethod
    def load(cls, config_path: Optional[Path] = None) -> "Config":
        """Load configuration from YAML file with defaults"""
        if config_path is None:
            config_path = Path.home() / ".config" / "omarchy-notes" / "config.yaml"

        if config_path.exists():
            with open(config_path, "r") as f:
                config_data = yaml.safe_load(f) or {}
            return cls(**config_data)

        return cls()

    def save(self, config_path: Optional[Path] = None) -> None:
        """Save configuration to YAML file"""
        if config_path is None:
            config_path = Path.home() / ".config" / "omarchy-notes" / "config.yaml"

        config_path.parent.mkdir(parents=True, exist_ok=True)

        config_dict = {
            "application": self.application.model_dump(),
            "audio": self.audio.model_dump(),
            "transcription": self.transcription.model_dump(),
            "generation": self.generation.model_dump(),
            "gui": self.gui.model_dump(),
        }

        with open(config_path, "w") as f:
            yaml.dump(config_dict, f, default_flow_style=False, sort_keys=False)

    def get_data_dir(self) -> Path:
        """Get expanded data directory path"""
        return Path(self.application.data_dir).expanduser()

    def get_config_dir(self) -> Path:
        """Get expanded config directory path"""
        return Path(self.application.config_dir).expanduser()

    def ensure_directories(self) -> None:
        """Ensure all required directories exist"""
        self.get_data_dir().mkdir(parents=True, exist_ok=True)
        self.get_config_dir().mkdir(parents=True, exist_ok=True)
        (self.get_data_dir() / "models" / "whisper").mkdir(parents=True, exist_ok=True)
        (self.get_data_dir() / "models" / "llama").mkdir(parents=True, exist_ok=True)


# Global config instance
_config: Optional[Config] = None


def get_config() -> Config:
    """Get the global configuration instance"""
    global _config
    if _config is None:
        _config = Config.load()
        _config.ensure_directories()
    return _config
