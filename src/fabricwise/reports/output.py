"""Atomic local UTF-8 output with race-safe no-clobber publication."""
import os
import tempfile
from collections.abc import Iterable
from pathlib import Path


def write_output(path: str | Path, content: str, *, overwrite: bool = False, protected: Iterable[str | Path] = ()) -> None:
    path = Path(path)
    if path.is_symlink() or path.is_dir():
        raise OSError("Destination must be a regular file, not a symlink or directory")
    for source in protected:
        source = Path(source)
        if path.resolve() == source.resolve() or (path.exists() and source.exists() and path.samefile(source)):
            raise OSError("Destination aliases an input file")
    if path.exists() and not overwrite:
        raise FileExistsError("Destination already exists")
    if path.exists() and not path.is_file():
        raise OSError("Destination must be a regular file")
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n", dir=path.parent,
                                         prefix=".fabricwise-", delete=False) as stream:
            temp = Path(stream.name)
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        if overwrite:
            os.replace(temp, path)
        else:
            os.link(temp, path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
