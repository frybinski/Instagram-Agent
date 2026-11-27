from fastapi import UploadFile

from postloop.domain.imaging import MAX_BYTES
from postloop.ports.types import SourceFile, SourceRef


class UploadSource:
    """MediaSource for the files of the current request, read one at a time."""

    def __init__(self, files: list[UploadFile]) -> None:
        self.files = {str(i): f for i, f in enumerate(files)}

    def fetch(self, ref: SourceRef) -> SourceFile:
        f = self.files[ref.ref]  # KeyError if unknown, as the port demands
        # One byte over the limit is enough for normalize() to say "too large".
        return SourceFile(f.file.read(MAX_BYTES + 1), f.filename or "", "upload")
