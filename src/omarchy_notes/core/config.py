"""Configuration management with YAML and defaults"""

import os
from pathlib import Path
import shutil
from typing import Optional

import yaml
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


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

    # Engine selection
    engine: str = Field(default="moonshine", description="Transcription engine: moonshine or faster_whisper")
    
    # Moonshine settings
    moonshine_model: str = Field(
        default="UsefulSensors/moonshine-tiny",
        description="Moonshine model ID from HuggingFace",
    )
    
    # Legacy faster-whisper settings (kept for compatibility)
    model: str = Field(default="small.en", description="faster-whisper model size (legacy)")
    compute_type: str = Field(default="int8", description="Computation type for quantization (legacy)")
    vad_enabled: bool = Field(default=False, description="Enable voice activity detection (legacy)")
    vad_threshold: float = Field(default=0.5, description="VAD probability threshold (legacy)")
    
    # Common settings
    device: str = Field(default="cpu", description="Device to run on (cpu/cuda)")
    max_workers: int = Field(
        default=2,
        description="Number of transcription worker threads",
    )
    max_pending_tasks: int = Field(
        default=3,
        description="Max in-flight transcription tasks before coalescing backlog",
    )
    chunk_duration: float = Field(
        default=3.0,
        description="Rolling context window duration in seconds",
    )
    overlap_duration: float = Field(
        default=1.0,
        description="Extra retained history in seconds for rolling buffering",
    )
    emit_interval: float = Field(
        default=1.2,
        description="How often to emit transcription chunks in seconds",
    )
    min_chunk_duration: float = Field(
        default=1.0,
        description="Minimum buffered audio before first chunk emit in seconds",
    )


class GenerationConfig(BaseSettings):
    """Note generation configuration"""

    model_config = SettingsConfigDict(extra="ignore")

    # Model settings
    model_path: str = Field(
        default="~/.local/share/omarchy-notes/models/LFM2-2.6B-Transcript-Q4_K_M.gguf",
        description="Path to GGUF model file",
    )
    preferred_model_id: Optional[str] = Field(
        default=None,
        description="Preferred downloadable model identifier",
    )
    n_ctx: int = Field(
        default=32768,  # 32K default (safer for most systems), can be set to 131072
        description="Context window size (32768 for 32K, 131072 for 128K)",
    )
    n_threads: int = Field(default=4, description="Number of CPU threads")
    n_gpu_layers: int = Field(default=0, description="Number of layers to offload to GPU")
    temperature: float = Field(
        default=0.3,  # Lower for more structured output
        description="Generation temperature (0.1-0.5 recommended for notes)",
    )
    max_tokens: int = Field(default=2000, description="Maximum tokens to generate")

    # Auto-generation settings
    auto_generate: bool = Field(default=True, description="Auto-generate notes during recording")
    time_interval: int = Field(default=180, description="Time-based generation interval (seconds)")
    silence_duration: int = Field(
        default=30, description="Silence duration to trigger generation (seconds)"
    )

    # Template settings
    default_template: str = Field(default="general", description="Default note template to use")
    templates_dir: str = Field(
        default="~/.config/omarchy-notes/templates",
        description="Directory containing note templates",
    )

    # Output settings
    output_format: str = Field(default="markdown", description="Output format (markdown/structured)")
    include_source_refs: bool = Field(
        default=False, description="Include references to transcript timestamps"
    )

    # Legacy compatibility
    use_v2_engine: bool = Field(default=True, description="Use the v2 template-based engine")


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
        # Create templates directory with defaults if not exists
        templates_dir = self.get_config_dir() / "templates"
        templates_dir.mkdir(parents=True, exist_ok=True)
        if any(templates_dir.glob("*.yaml")):
            return

        candidate_sources = [
            Path("/usr/share/omarchy-notes/templates"),
            Path(__file__).resolve().parents[4] / "config" / "templates",
        ]
        for source_dir in candidate_sources:
            if not source_dir.exists():
                continue
            for template_file in source_dir.glob("*.yaml"):
                target = templates_dir / template_file.name
                if not target.exists():
                    try:
                        shutil.copy2(template_file, target)
                    except Exception:
                        continue
            # Stop after first source that provided templates.
            if any(templates_dir.glob("*.yaml")):
                break


# Global config instance
_config: Optional[Config] = None


def get_config(config_path: Optional[Path] = None, force_reload: bool = False) -> Config:
    """Get the global configuration instance."""
    global _config
    if _config is None or force_reload or config_path is not None:
        _config = Config.load(config_path=config_path)
        _config.ensure_directories()
    return _config
