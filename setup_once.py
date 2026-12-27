"""Install source-run dependencies only when missing or requirements changed."""
from __future__ import annotations
from hashlib import sha256
from pathlib import Path
import importlib
import json
import subprocess
import sys

ROOT=Path(__file__).resolve().parent


def fingerprint(requirements:Path)->str:
    return sha256(requirements.read_bytes()+sys.version.encode()).hexdigest()


def installed_ok()->bool:
    try:
        for name in ('faster_whisper','tkinterdnd2','av','onnxruntime'):
            importlib.import_module(name)
        import av
        return int(av.__version__.split('.')[0])<19
    except Exception:return False


def marker_matches(marker:Path,digest:str)->bool:
    try:return json.loads(marker.read_text(encoding='utf-8')).get('requirements')==digest
    except (OSError,ValueError,AttributeError):return False


def main():
    requirements=ROOT/'requirements.txt';marker=Path(sys.prefix)/'.subtitlesync-setup.json';digest=fingerprint(requirements)
    if marker_matches(marker,digest) and installed_ok():
        print('SubtitleSync is already installed. No downloads needed.');return
    print('Installing SubtitleSync dependencies (first setup or update)...')
    subprocess.run([sys.executable,'-m','pip','install','-r',str(requirements)],check=True)
    # Install happens in a subprocess; verify in a fresh interpreter so the old
    # modules cannot stay cached when an incompatible dependency was replaced.
    subprocess.run([sys.executable,'-c','import faster_whisper, tkinterdnd2, av, onnxruntime; assert int(av.__version__.split(".")[0]) < 19'],check=True)
    marker.write_text(json.dumps({'requirements':digest}),encoding='utf-8')
    print('Setup complete. Future launches do not reinstall dependencies.')

if __name__=='__main__':main()
