"""Opening PDFs safely and writing them without ever truncating existing files.

Two rules are enforced here for every operation in the package:

* **Handles are closed.** Readers are handed out only through a context manager,
  because pypdf reads pages lazily and a reader outliving its file keeps the
  descriptor open (and, on Windows, the file locked).
* **Writes are atomic.** Output goes to a temporary file beside the destination
  and is moved into place only once it is complete, so an error or a crash
  halfway through can never leave a half-written PDF where a good one used to be.
"""

from __future__ import annotations

import os
import tempfile
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import BinaryIO

from pypdf import PdfReader, PdfWriter
from pypdf.errors import FileNotDecryptedError

from .errors import EncryptedPdfError, InvalidInputError, SamePathError


def require_existing_file(path: str | Path, *, description: str = "arquivo") -> Path:
    """Return ``path`` as a :class:`Path`, or explain precisely why it is unusable."""
    if not str(path).strip():
        raise InvalidInputError(f"Selecione o {description}.")

    resolved = Path(path).expanduser()
    if not resolved.exists():
        raise InvalidInputError(f"O {description} '{resolved.name}' não foi encontrado.")
    if not resolved.is_file():
        raise InvalidInputError(f"'{resolved.name}' não é um arquivo.")
    return resolved


def require_directory(path: str | Path, *, description: str = "pasta de saída") -> Path:
    """Return ``path`` as an existing directory, creating it if it is missing."""
    if not str(path).strip():
        raise InvalidInputError(f"Selecione a {description}.")

    resolved = Path(path).expanduser()
    if resolved.exists() and not resolved.is_dir():
        raise InvalidInputError(f"'{resolved.name}' não é uma pasta.")

    try:
        resolved.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise InvalidInputError(f"Não foi possível usar a {description}: {exc}") from exc
    return resolved


def require_output_path(path: str | Path, *, suffix: str = ".pdf") -> Path:
    """Return a writable output path, ensuring its parent exists and its extension."""
    if not str(path).strip():
        raise InvalidInputError("Informe o arquivo de saída.")

    resolved = Path(path).expanduser()
    if resolved.suffix.lower() != suffix.lower():
        resolved = resolved.with_suffix(suffix)

    require_directory(resolved.parent, description="pasta do arquivo de saída")
    return resolved


def ensure_distinct(output: str | Path, inputs: Iterable[str | Path]) -> None:
    """Refuse to write over a file that is also feeding the operation.

    Reading is lazy, so using one path as both source and destination is how an
    original gets destroyed. Rather than guess, we stop and let the user pick a
    different destination.
    """
    target = Path(output).expanduser().resolve()
    for candidate in inputs:
        if not str(candidate).strip():
            continue
        if Path(candidate).expanduser().resolve() == target:
            raise SamePathError(target)


@contextmanager
def open_pdf(path: str | Path, password: str | None = None) -> Iterator[PdfReader]:
    """Open a PDF for reading, decrypting it when a password is supplied.

    The reader is only valid inside the ``with`` block; pypdf reads pages on
    demand, so the underlying file must stay open for as long as it is used.

    Raises:
        InvalidInputError: the file is missing or is not a readable PDF.
        EncryptedPdfError: the file needs a password, or the one given is wrong.
    """
    resolved = require_existing_file(path, description="arquivo PDF")

    handle: BinaryIO = resolved.open("rb")
    try:
        try:
            reader = PdfReader(handle)
        except Exception as exc:  # pypdf raises several unrelated types here
            raise InvalidInputError(
                f"Não foi possível ler '{resolved.name}'. O arquivo pode estar "
                f"corrompido ou não ser um PDF."
            ) from exc

        if reader.is_encrypted:
            if not password:
                raise EncryptedPdfError(resolved)
            # decrypt() returns a falsy PasswordType when neither the user nor
            # the owner password matched.
            if not reader.decrypt(password):
                raise EncryptedPdfError(resolved, wrong_password=True)

        try:
            len(reader.pages)
        except FileNotDecryptedError as exc:
            raise EncryptedPdfError(resolved) from exc

        yield reader
    finally:
        handle.close()


def page_count(path: str | Path, password: str | None = None) -> int:
    """Return the number of pages, closing the file before returning."""
    with open_pdf(path, password) as reader:
        return len(reader.pages)


def atomic_write(destination: Path, write: Callable[[BinaryIO], None]) -> None:
    """Run ``write`` against a temporary file, then move it over ``destination``.

    The temporary file is created in the destination's own directory so the final
    move stays on one filesystem and is therefore atomic.
    """
    destination = Path(destination)
    handle, temp_name = tempfile.mkstemp(
        dir=destination.parent, prefix=f".{destination.stem}-", suffix=".tmp"
    )
    temp_path = Path(temp_name)

    try:
        with os.fdopen(handle, "wb") as stream:
            write(stream)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_path, destination)
    except BaseException:
        temp_path.unlink(missing_ok=True)
        raise


def write_pdf(writer: PdfWriter, destination: Path) -> None:
    """Write ``writer`` to ``destination`` atomically."""
    atomic_write(destination, writer.write)
