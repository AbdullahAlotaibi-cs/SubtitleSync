"""Local-only preferences and packaged asset paths."""
from __future__ import annotations
from dataclasses import dataclass, asdict
import json
import math
import os
from pathlib import Path
import sys
from .preference import snap_offset

MODES=('Fast (speech starts)','Detailed (word timing)')
MODELS=('tiny','base','small','medium')
LANGUAGE_NAMES=('Auto detect','English','Arabic','Japanese','Korean','French','Spanish','German','Hindi','Chinese')

@dataclass(frozen=True)
class AppSettings:
    mode:str=MODES[0]
    model:str='base'
    language:str='Auto detect'
    global_offset:float=0.0
    search_advance:float=1.25
    search_delay:float=3.0
    appearance:float=0.0


def app_data_dir()->Path:
    if sys.platform=='win32':return Path(os.environ.get('LOCALAPPDATA') or Path.home())/'SubtitleSync'
    return Path(os.environ.get('XDG_CONFIG_HOME') or Path.home()/'.config')/'SubtitleSync'


def asset_path(filename:str)->Path:
    root=Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parents[1]))
    return root/'assets'/filename


def _number(value,default,low,high):
    try:
        result=float(value)
        return min(high,max(low,result)) if math.isfinite(result) else default
    except (ValueError,TypeError,OverflowError):return default


def clean(data)->AppSettings:
    if not isinstance(data,dict):return AppSettings()
    default=AppSettings()
    return AppSettings(mode=data.get('mode') if data.get('mode') in MODES else default.mode,
        model=data.get('model') if data.get('model') in MODELS else default.model,
        language=data.get('language') if data.get('language') in LANGUAGE_NAMES else default.language,
        global_offset=_number(data.get('global_offset'),default.global_offset,-3600,3600),
        search_advance=_number(data.get('search_advance'),default.search_advance,0,15),
        search_delay=_number(data.get('search_delay'),default.search_delay,0,15),
        appearance=snap_offset(_number(data.get('appearance'),default.appearance,-2,2)))


def load_settings(path:Path|None=None)->AppSettings:
    path=path or app_data_dir()/'settings.json'
    try:return clean(json.loads(path.read_text(encoding='utf-8')))
    except (OSError,ValueError):return AppSettings()


def save_settings(settings:AppSettings,path:Path|None=None)->None:
    path=path or app_data_dir()/'settings.json';path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_suffix('.tmp')
    # Only non-personal configuration is stored; no input file/paths or dialogue.
    temp.write_text(json.dumps(asdict(settings),indent=2)+'\n',encoding='utf-8')
    os.replace(temp,path)


def validate_form(values:dict[str,str],appearance:float)->AppSettings:
    """Validate settings editor values strictly; invalid input is never silently clamped."""
    mode,model,language=(values.get(k) for k in ('mode','model','language'))
    if mode not in MODES or model not in MODELS or language not in LANGUAGE_NAMES:
        raise ValueError('Choose a valid analysis mode, speech model and language.')
    def numeric(key,title,low,high):
        try:value=float(values.get(key,''))
        except (TypeError,ValueError):raise ValueError(f'{title} must be a number.') from None
        if not math.isfinite(value) or not low<=value<=high:
            raise ValueError(f'{title} must be between {low:g} and {high:g} seconds.')
        return value
    return AppSettings(mode,model,language,numeric('offset','Manual offset',-3600,3600),
                       numeric('advance','Max search advance',0,15),numeric('delay','Max search delay',0,15),
                       snap_offset(appearance))


def analysis_signature(settings:dict[str,str])->tuple[str,...]:
    """Fast mode ignores the detailed-only model and language preferences."""
    if settings['mode'].startswith('Fast'):return ('fast',)
    return ('detailed',settings['model'],settings['language'])
