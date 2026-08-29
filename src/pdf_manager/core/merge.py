"""Combining several PDFs into one, either end to end or interleaved."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from contextlib import ExitStack
from pathlib import Path

from pypdf import PdfWriter

from .documents import ensure_distinct, open_pdf, require_output_path, write_pdf
from .errors import InvalidInputError
from .progress import ProgressReporter, resolve

#: Maps an input path to the password needed to open it, for the rare merge that
#: mixes protected and unprotected files.
PasswordMap = Mapping[str, str]


def merge_pdfs(
    inputs: Sequence[str | Path],
    output: str | Path,
    *,
    interleave: bool = False,
    passwords: PasswordMap | None = None,
    reporter: ProgressReporter | None = None,
) -> Path:
    """Merge ``inputs`` into a single PDF at ``output``.

    With ``interleave`` the result takes page 1 from every input, then page 2
    from every input, and so on — the usual way to reassemble a duplex scan made
    as two single-sided passes. Inputs that run out of pages are simply skipped
    from that point on.

    Returns:
        The path actually written.
    """
    progress = resolve(reporter)
    passwords = passwords or {}

    if not inputs:
        raise InvalidInputError("Adicione ao menos um arquivo PDF para juntar.")
    if len(inputs) < 2 and interleave:
        raise InvalidInputError("Intercalar exige ao menos dois arquivos.")

    destination = require_output_path(output)
    ensure_distinct(destination, inputs)

    with ExitStack() as stack:
        # Every reader stays open until the writer has been flushed, because
        # pages are pulled from their source stream on demand.
        readers = []
        for position, path in enumerate(inputs):
            progress.report(f"Lendo {Path(path).name}", position, len(inputs))
            readers.append(stack.enter_context(open_pdf(path, passwords.get(str(path)))))

        writer = PdfWriter()
        if interleave:
            _interleave(writer, readers, progress)
        else:
            _concatenate(writer, readers, inputs, progress)

        progress.report("Gravando arquivo final", len(inputs), len(inputs))
        write_pdf(writer, destination)

    return destination


def _concatenate(writer: PdfWriter, readers, inputs: Sequence[str | Path], progress) -> None:
    for position, (reader, path) in enumerate(zip(readers, inputs, strict=True)):
        progress.report(f"Juntando {Path(path).name}", position, len(inputs))
        writer.append(fileobj=reader)


def _interleave(writer: PdfWriter, readers, progress) -> None:
    lengths = [len(reader.pages) for reader in readers]
    deepest = max(lengths)

    for page_number in range(deepest):
        progress.report(f"Intercalando página {page_number + 1}", page_number, deepest)
        for reader, length in zip(readers, lengths, strict=True):
            if page_number < length:
                writer.add_page(reader.pages[page_number])
