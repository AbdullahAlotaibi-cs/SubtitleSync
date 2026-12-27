from __future__ import annotations
from pathlib import Path
from datetime import datetime
import traceback
from .app_settings import app_data_dir


def record_error(exc,val,tb)->Path:
    root=app_data_dir();root.mkdir(parents=True,exist_ok=True);p=root/'errors.log'
    with p.open('a',encoding='utf-8') as file:
        file.write(f'\n{datetime.now().isoformat()}\n'+''.join(traceback.format_exception(exc,val,tb)))
    return p


def friendly_error(error:str)->tuple[str,str]:
    """Concise, actionable user-facing guidance without hiding the actual error."""
    lower=error.lower()
    if 'metadata_errors' in lower:return 'Audio library compatibility issue','Run setup.bat again if testing the source version, or reinstall the latest release.'
    if 'encoding' in lower or 'unicode' in lower:return 'Subtitle encoding not supported','Save a UTF-8 copy of the subtitle in a text editor and try that copy.'
    if 'no speech' in lower or 'no eligible spoken dialogue' in lower:return 'No usable dialogue was detected','Check the video’s audio track and that the subtitle contains spoken dialogue. Try Detailed mode if Fast mode misses speech.'
    if 'audio stream' in lower or 'no decodable audio' in lower or 'invalid data' in lower:return 'Could not read the video audio','Check that the file plays normally and contains a supported audio track.'
    if any(x in lower for x in ('connection','download','huggingface','http error','localentrynotfound','offline mode')):return 'Model or download unavailable','Detailed mode needs internet on first model use. Check your connection or switch to Fast mode.'
    if 'permission' in lower or 'access is denied' in lower:return 'File access denied','Make sure the input is readable, or export to a folder you can write to.'
    if 'malformed' in lower or 'invalid timestamp' in lower or 'invalid timing' in lower:return 'Subtitle file could not be read','Check that the SRT or ASS file opens normally and its timestamps are valid.'
    return 'SubtitleSync could not finish','Check the selected files and settings, then try again.'
