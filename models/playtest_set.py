"""
PlaytestSet — MODEL

Encapsulates a paired set of playtesting data: one file from human testers and
one from an agentic (AI) tester.

Phase 3 change: the model now holds plain bytes and a file name instead of a
Streamlit ``UploadedFile``.  Phase 2 imported Streamlit here, which made the
model layer depend on the UI framework.  ``from_filelike`` keeps the UI path
working: anything with ``.read()`` and ``.name`` (an UploadedFile, an open
file) is converted at the controller boundary.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path


class PlaytestSet:
    """
    Parameters
    ----------
    human_bytes, agent_bytes : bytes
        Raw file contents.
    human_name, agent_name : str
        Original file names; the extension selects the dataset adapter.
    game_name : str
    test_date : str, optional  ISO-8601 date; defaults to today.
    """

    def __init__(
        self,
        *,
        human_bytes: bytes,
        human_name: str,
        agent_bytes: bytes,
        agent_name: str,
        game_name: str,
        test_date: str = "",
    ):
        if not human_bytes:
            raise ValueError("PlaytestSet: human dataset is empty or missing")
        if not agent_bytes:
            raise ValueError("PlaytestSet: agent dataset is empty or missing")
        if not game_name:
            raise ValueError("PlaytestSet: game_name is required")

        self.human_bytes = human_bytes
        self.agent_bytes = agent_bytes
        self.human_file_name = human_name
        self.agent_file_name = agent_name
        self.game_name = game_name
        self.test_date = test_date or date.today().isoformat()

    # ── Constructors ──────────────────────────────────────────────────────────

    @classmethod
    def from_paths(cls, human: Path | str, agent: Path | str, **kw) -> "PlaytestSet":
        human, agent = Path(human), Path(agent)
        return cls(
            human_bytes=human.read_bytes(), human_name=human.name,
            agent_bytes=agent.read_bytes(), agent_name=agent.name, **kw,
        )

    @classmethod
    def from_filelike(cls, human, agent, **kw) -> "PlaytestSet":
        """Accepts objects exposing .read() and .name (e.g. Streamlit UploadedFile)."""
        def _read(f) -> bytes:
            data = f.read()
            if hasattr(f, "seek"):
                f.seek(0)
            return data
        return cls(
            human_bytes=_read(human), human_name=getattr(human, "name", "human.txt"),
            agent_bytes=_read(agent), agent_name=getattr(agent, "name", "agent.txt"), **kw,
        )

    # ── Accessors ─────────────────────────────────────────────────────────────

    def extract_contents(self) -> dict[str, str]:
        """Raw UTF-8 text of both files (used by the full-context baseline)."""
        return {
            "human_content": self.human_bytes.decode("utf-8", errors="replace"),
            "agent_content": self.agent_bytes.decode("utf-8", errors="replace"),
        }

    def to_metadata(self) -> dict:
        """Plain dict summary safe to display or log — no file bytes."""
        return {
            "game_name":       self.game_name,
            "test_date":       self.test_date,
            "human_file_name": self.human_file_name,
            "agent_file_name": self.agent_file_name,
        }
