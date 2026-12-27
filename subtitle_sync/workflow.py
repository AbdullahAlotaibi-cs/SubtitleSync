from __future__ import annotations
from pathlib import Path
from .srt import Cue
from .subtitles import SubtitleDocument,SUBTITLE_EXTENSIONS

VIDEO_EXTENSIONS = frozenset({'.mkv','.mp4','.avi','.mov','.webm','.m4v','.ts','.mpeg','.mpg','.wmv','.flv'})


def classify_files(paths: list[str]) -> tuple[str | None, str | None, list[str]]:
    movie = None
    subtitle = None
    ignored = []
    for raw in paths:
        path = Path(raw).expanduser()
        if not path.is_file():
            ignored.append(raw); continue
        ext = path.suffix.lower()
        if ext in VIDEO_EXTENSIONS and movie is None:
            movie = str(path.resolve())
        elif ext in SUBTITLE_EXTENSIONS and subtitle is None:
            subtitle = str(path.resolve())
        else:
            ignored.append(raw)
    return movie,subtitle,ignored


def export_new_subtitle(movie: str, source_subtitle: str, cues: list[Cue], document: SubtitleDocument | None=None) -> Path:
    """Create a same-format sibling subtitle without overwriting any existing file."""
    source=Path(source_subtitle);stem=Path(movie).stem
    extension=source.suffix.lower()
    if document is None:
        if extension!='.srt':raise ValueError('ASS export requires its original document.')
        document=SubtitleDocument('.srt',cues)
    if extension!=document.extension:raise ValueError('Subtitle format mismatch.')
    content=document.to_bytes(cues)
    for attempt in range(1,10000):
        suffix = '.synced' if attempt == 1 else f'.synced-{attempt}'
        target=source.parent/(stem+suffix+extension)
        try:
            with target.open('xb') as f:
                f.write(content)
            return target
        except FileExistsError:
            continue
    raise OSError('Could not find a unique output filename. Use Save as instead.')


def update_exported_subtitle(source_subtitle: str, output: Path, document: SubtitleDocument,
                             cues: list[Cue], expected_digest: str) -> bool:
    """Safely update only an export created in this session.

    Return False if the file changed or disappeared; callers can create a fresh
    numbered export rather than overwrite someone else's edits.
    """
    import hashlib
    import os
    import tempfile
    output=Path(output)
    if output.resolve()==Path(source_subtitle).resolve() or output.is_symlink() or output.suffix.lower()!=document.extension:
        return False
    try:
        if hashlib.sha256(output.read_bytes()).hexdigest()!=expected_digest:return False
    except (FileNotFoundError,PermissionError):return False
    content=document.to_bytes(cues)
    temp=None
    try:
        with tempfile.NamedTemporaryFile(prefix='.subtitlesync-',suffix='.tmp',dir=output.parent,delete=False) as handle:
            temp=Path(handle.name);handle.write(content)
        # Recheck immediately before replacement to avoid clobbering outside edits.
        if output.is_symlink() or not output.is_file() or hashlib.sha256(output.read_bytes()).hexdigest()!=expected_digest:return False
        os.replace(temp,output)
        return True
    except (FileNotFoundError,PermissionError):
        return False
    finally:
        if temp and temp.exists():temp.unlink()
