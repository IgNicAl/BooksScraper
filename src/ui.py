"""Terminal UI for the scraper pipeline (Rich progress bars + summary)."""

from __future__ import annotations

import os
import sys
from typing import Protocol

from rich.console import Console
from rich.progress import (
    BarColumn,
    Progress,
    SpinnerColumn,
    TaskID,
    TextColumn,
    TimeElapsedColumn,
)


def is_rich_enabled() -> bool:
    """True when Rich progress bars should be used (default pipeline UI)."""
    if os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("SCRAPER_PLAIN_UI", "").lower() in ("1", "true", "yes"):
        return False
    return True


class PipelineUIProtocol(Protocol):
    def note_ok(self, message: str) -> None: ...

    def note_warning(self, message: str) -> None: ...

    def start_catalogue(self) -> None: ...

    def update_catalogue(self, page: int, books_count: int) -> None: ...

    def finish_catalogue(self, pages: int, books_count: int) -> None: ...

    def start_details(self, total: int) -> None: ...

    def advance_details(self) -> None: ...

    def finish_details(self) -> None: ...

    def start_ai(self, total: int) -> None: ...

    def advance_ai(self, *, cached: bool = False) -> None: ...

    def finish_ai(self) -> None: ...

    def finish_export(self, paths: list[str]) -> None: ...

    def print_summary(
        self, books_count: int, elapsed: float, rate: float
    ) -> None: ...

    def milestone(self, message: str) -> None: ...


class SilentPipelineUI:
    """No UI output — used with --logs (logging only)."""

    def note_ok(self, message: str) -> None:
        pass

    def note_warning(self, message: str) -> None:
        pass

    def start_catalogue(self) -> None:
        pass

    def update_catalogue(self, page: int, books_count: int) -> None:
        pass

    def finish_catalogue(self, pages: int, books_count: int) -> None:
        pass

    def start_details(self, total: int) -> None:
        pass

    def advance_details(self) -> None:
        pass

    def finish_details(self) -> None:
        pass

    def start_ai(self, total: int) -> None:
        pass

    def advance_ai(self, *, cached: bool = False) -> None:
        pass

    def finish_ai(self) -> None:
        pass

    def finish_export(self, paths: list[str]) -> None:
        pass

    def print_summary(
        self, books_count: int, elapsed: float, rate: float
    ) -> None:
        pass

    def milestone(self, message: str) -> None:
        pass


class NullPipelineUI:
    """Compact milestone UI for tests without Rich rendering."""

    def note_ok(self, message: str) -> None:
        print(message, file=sys.stderr)

    def note_warning(self, message: str) -> None:
        print(f"⚠ {message}", file=sys.stderr)

    def start_catalogue(self) -> None:
        self.milestone("Catálogo: iniciando…")

    def update_catalogue(self, page: int, books_count: int) -> None:
        pass

    def finish_catalogue(self, pages: int, books_count: int) -> None:
        self.milestone(f"Catálogo: {pages} páginas, {books_count} livros")

    def start_details(self, total: int) -> None:
        self.milestone(f"Detalhes: 0/{total}")

    def advance_details(self) -> None:
        pass

    def finish_details(self) -> None:
        self.milestone("Detalhes: concluído")

    def start_ai(self, total: int) -> None:
        self.milestone(f"IA: 0/{total}")

    def advance_ai(self, *, cached: bool = False) -> None:
        pass

    def finish_ai(self) -> None:
        self.milestone("IA: concluído")

    def finish_export(self, paths: list[str]) -> None:
        names = ", ".join(paths)
        self.milestone(f"Exportação: {names}")

    def print_summary(
        self, books_count: int, elapsed: float, rate: float
    ) -> None:
        print(
            f"Concluído · {books_count} livros · {elapsed:.1f}s · "
            f"{rate:.2f} livros/s",
            file=sys.stderr,
        )

    def milestone(self, message: str) -> None:
        print(message, file=sys.stderr)


class PipelineUI:
    """Rich progress bars for interactive terminals."""

    def __init__(self, *, force_terminal: bool = False) -> None:
        self._console = Console(stderr=True, force_terminal=force_terminal)
        self._progress: Progress | None = None
        self._catalogue_task: TaskID | None = None
        self._details_task: TaskID | None = None
        self._ai_task: TaskID | None = None
        self._ai_cached = 0
        self._ai_total = 0

    def _ensure_progress(self) -> Progress:
        if self._progress is None:
            self._progress = Progress(
                SpinnerColumn(),
                TextColumn("[bold]{task.description}"),
                BarColumn(bar_width=28),
                TextColumn("{task.completed}/{task.total}"),
                TextColumn("{task.fields[extra]}"),
                TimeElapsedColumn(),
                console=self._console,
                transient=False,
            )
            self._progress.start()
        return self._progress

    def note_ok(self, message: str) -> None:
        self._console.print(f"[green]✓[/green] {message}")

    def note_warning(self, message: str) -> None:
        self._console.print(f"[yellow]⚠[/yellow] {message}")

    def start_catalogue(self) -> None:
        progress = self._ensure_progress()
        self._catalogue_task = progress.add_task(
            "Catálogo",
            total=None,
            extra="",
        )

    def update_catalogue(self, page: int, books_count: int) -> None:
        if self._progress is None or self._catalogue_task is None:
            return
        self._progress.update(
            self._catalogue_task,
            completed=page,
            extra=f"{books_count} livros",
        )

    def finish_catalogue(self, pages: int, books_count: int) -> None:
        if self._progress is None or self._catalogue_task is None:
            return
        self._progress.update(
            self._catalogue_task,
            total=pages,
            completed=pages,
            extra=f"{books_count} livros",
        )

    def start_details(self, total: int) -> None:
        progress = self._ensure_progress()
        self._details_task = progress.add_task(
            "Detalhes",
            total=total,
            extra="",
        )

    def advance_details(self) -> None:
        if self._progress is None or self._details_task is None:
            return
        self._progress.advance(self._details_task)

    def finish_details(self) -> None:
        pass

    def start_ai(self, total: int) -> None:
        self._ai_total = total
        self._ai_cached = 0
        progress = self._ensure_progress()
        self._ai_task = progress.add_task(
            "IA",
            total=total,
            extra="",
        )

    def advance_ai(self, *, cached: bool = False) -> None:
        if cached:
            self._ai_cached += 1
        if self._progress is None or self._ai_task is None:
            return
        extra = ""
        if self._ai_cached:
            extra = f"({self._ai_cached} em cache)"
        self._progress.advance(self._ai_task)
        self._progress.update(self._ai_task, extra=extra)

    def finish_ai(self) -> None:
        pass

    def finish_export(self, paths: list[str]) -> None:
        if self._progress is not None:
            self._progress.stop()
            self._progress = None
        names = ", ".join(paths)
        self._console.print(f"[green]✓[/green] Exportação   {names}")

    def print_summary(
        self, books_count: int, elapsed: float, rate: float
    ) -> None:
        self._console.print()
        self._console.print(
            f"[bold]Concluído[/bold] · {books_count} livros · "
            f"{elapsed:.1f}s · {rate:.2f} livros/s"
        )

    def milestone(self, message: str) -> None:
        self._console.print(message)


def create_pipeline_ui(*, logs: bool = False) -> PipelineUIProtocol:
    if logs:
        return SilentPipelineUI()
    if is_rich_enabled():
        force = not sys.stderr.isatty()
        return PipelineUI(force_terminal=force)
    return NullPipelineUI()
