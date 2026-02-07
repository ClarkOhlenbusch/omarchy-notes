"""Template system for note generation"""

from pathlib import Path
from typing import Optional

import yaml
from loguru import logger
from pydantic import BaseModel, Field


class TemplateSection(BaseModel):
    """A section within a note template"""

    id: str
    title: str
    prompt: str
    required: bool = True
    format: str = "paragraph"  # paragraph, bullets, numbered


class NoteTemplate(BaseModel):
    """Note generation template"""

    name: str
    category: str
    description: str
    system_prompt: str
    sections: list[TemplateSection]
    output_format: str


class TemplateManager:
    """Manage note generation templates"""

    DEFAULT_TEMPLATES = {
        "general",
        "daily-standup",
        "customer-interview",
        "one-on-one",
        "brainstorming",
    }

    BUILTIN_TEMPLATES = {
        "general": {
            "name": "General Meeting",
            "category": "General",
            "description": "Fallback template for general meetings",
            "system_prompt": (
                "You are an expert meeting note-taker. Create concise, structured notes "
                "from the transcript. Capture key points, decisions, action items, and open questions."
            ),
            "sections": [
                {
                    "id": "summary",
                    "title": "Summary",
                    "prompt": "Provide a 2-3 sentence summary of the meeting.",
                    "required": True,
                    "format": "paragraph",
                },
                {
                    "id": "key_points",
                    "title": "Key Points",
                    "prompt": "List important facts, updates, or insights.",
                    "required": True,
                    "format": "bullets",
                },
                {
                    "id": "decisions",
                    "title": "Decisions Made",
                    "prompt": "List decisions or agreements reached.",
                    "required": False,
                    "format": "numbered",
                },
                {
                    "id": "action_items",
                    "title": "Action Items",
                    "prompt": "List tasks with owner and due date if mentioned.",
                    "required": True,
                    "format": "bullets",
                },
                {
                    "id": "open_questions",
                    "title": "Open Questions",
                    "prompt": "List unresolved questions that need follow-up.",
                    "required": False,
                    "format": "bullets",
                },
            ],
            "output_format": (
                "## Summary\n{summary}\n\n"
                "## Key Points\n{key_points}\n\n"
                "## Decisions Made\n{decisions}\n\n"
                "## Action Items\n{action_items}\n\n"
                "## Open Questions\n{open_questions}"
            ),
        }
    }

    def __init__(self, templates_dir: Optional[Path] = None):
        """
        Initialize template manager

        Args:
            templates_dir: Directory containing template YAML files
        """
        self.user_templates_dir = Path.home() / ".config" / "omarchy-notes" / "templates"
        self.system_templates_dir = Path("/usr/share/omarchy-notes/templates")
        self.repo_templates_dir = (
            Path(__file__).resolve().parents[4] / "config" / "templates"
        )
        self.templates_dir = Path(templates_dir) if templates_dir is not None else self.user_templates_dir

        self._templates: dict[str, NoteTemplate] = {}
        self._load_templates()

    def _iter_template_dirs(self) -> list[Path]:
        """Resolve template directories from lowest to highest precedence."""
        ordered = [self.repo_templates_dir, self.system_templates_dir, self.user_templates_dir]
        if self.templates_dir not in ordered:
            ordered.append(self.templates_dir)
        return ordered

    def _load_templates_from_dir(self, template_dir: Path) -> int:
        """Load templates from a single directory."""
        loaded = 0
        if not template_dir.exists():
            return loaded

        for template_file in template_dir.glob("*.yaml"):
            try:
                with open(template_file, "r") as f:
                    data = yaml.safe_load(f)
                    template = NoteTemplate(**data)
                    template_id = template_file.stem
                    self._templates[template_id] = template
                    loaded += 1
                    logger.debug(f"Loaded template: {template_id}")
            except Exception as e:
                logger.error(f"Failed to load template {template_file}: {e}")
        return loaded

    def _load_builtin_templates(self) -> None:
        """Load in-memory fallback templates."""
        for template_id, data in self.BUILTIN_TEMPLATES.items():
            try:
                self._templates[template_id] = NoteTemplate(**data)
            except Exception as e:
                logger.error(f"Failed to load builtin template {template_id}: {e}")

    def _load_templates(self) -> None:
        """Load templates from known locations with fallbacks."""
        loaded_count = 0
        for template_dir in self._iter_template_dirs():
            loaded_count += self._load_templates_from_dir(template_dir)

        if not self._templates:
            logger.warning(
                "No template files found; loading built-in fallback templates."
            )
            self._load_builtin_templates()
            loaded_count = len(self._templates)

        logger.info(
            f"Loaded {len(self._templates)} templates (from {loaded_count} files)"
        )

    def get_template(self, template_id: str) -> Optional[NoteTemplate]:
        """Get a template by ID"""
        return self._templates.get(template_id)

    def list_templates(self) -> dict[str, NoteTemplate]:
        """Get all available templates"""
        return self._templates.copy()

    def get_template_ids(self) -> list[str]:
        """Get list of available template IDs"""
        return list(self._templates.keys())

    def build_generation_prompt(
        self, template_id: str, transcript: str, user_memos: Optional[str] = None
    ) -> str:
        """
        Build a complete prompt for note generation

        Args:
            template_id: Template to use
            transcript: Meeting transcript text
            user_memos: Optional user notes taken during meeting

        Returns:
            Complete prompt for the LLM
        """
        template = self.get_template(template_id)
        if not template:
            raise ValueError(f"Template not found: {template_id}")

        # Build sections prompt
        sections_text = []
        for section in template.sections:
            sections_text.append(
                f"### {section.title}\n"
                f"{section.prompt}\n"
                f"Format: {section.format}\n"
            )

        # Build the full prompt
        prompt_parts = [
            "<|system|>",
            template.system_prompt.strip(),
            "",
            "Generate notes with the following sections:",
            "",
            "\n".join(sections_text),
            "<|user|>",
        ]

        if user_memos:
            prompt_parts.extend([
                "USER NOTES TAKEN DURING MEETING:",
                user_memos,
                "",
            ])

        prompt_parts.extend([
            "MEETING TRANSCRIPT:",
            transcript,
            "",
            "<|assistant|>",
            "I'll analyze this transcript and create structured notes.",
            "",
        ])

        return "\n".join(prompt_parts)

    def parse_generated_notes(self, template_id: str, generated_text: str) -> dict:
        """
        Parse generated text into structured sections

        Args:
            template_id: Template that was used
            generated_text: Raw LLM output

        Returns:
            Dictionary with section_id -> content mapping
        """
        template = self.get_template(template_id)
        if not template:
            return {"raw": generated_text}

        sections = {}
        lines = generated_text.split("\n")
        current_section = None
        current_content = []

        for line in lines:
            # Check if this line starts a new section
            section_found = False
            for section in template.sections:
                if line.strip().startswith(f"## {section.title}") or line.strip().startswith(f"### {section.title}"):
                    # Save previous section
                    if current_section:
                        sections[current_section] = "\n".join(current_content).strip()
                    current_section = section.id
                    current_content = []
                    section_found = True
                    break

            if not section_found and current_section is not None:
                current_content.append(line)

        # Save last section
        if current_section:
            sections[current_section] = "\n".join(current_content).strip()

        # If no sections were parsed, store as raw
        if not sections:
            sections["raw"] = generated_text

        return sections

    def format_notes_markdown(
        self, template_id: str, sections: dict, meeting_title: str = "Meeting Notes"
    ) -> str:
        """
        Format parsed sections into final markdown

        Args:
            template_id: Template that was used
            sections: Parsed sections from parse_generated_notes
            meeting_title: Title of the meeting

        Returns:
            Formatted markdown string
        """
        template = self.get_template(template_id)
        if not template:
            # Return raw if no template
            return sections.get("raw", "")

        # Build markdown output
        output = [f"# {meeting_title}", ""]

        for section in template.sections:
            content = sections.get(section.id, "")
            if not content and section.required:
                content = "_No content generated_"
            elif not content:
                continue

            output.append(f"## {section.title}")
            output.append("")
            output.append(content)
            output.append("")

        return "\n".join(output)


def get_default_template_manager() -> TemplateManager:
    """Get the default template manager instance"""
    return TemplateManager()
