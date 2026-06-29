from pathlib import Path
import sys, os, json

if getattr(sys, 'frozen', False):
    BASE_PATH = Path(sys.executable).parent
else:
    BASE_PATH = Path(__file__).resolve().parent

DEFAULTS = {
    "setting.json":          {"max_watch_duration": 3600, "break_duration": 3600},
    "times_remain.json":     {"break_until": "2000-01-01T00:00:00", "relax_time": 0},
    "daily_watch_time.json": {"date": "2000-01-01", "total_time": 0,
                              "educational": 0, "entertainment": 0, "musical": 0},
    "watch_data.json":       [],
    "analyze_cache.json":    {},
}

def ensure_data_files():
    for name in DEFAULTS:
        _ensure(name)


def _ensure(name):
    path = BASE_PATH / name
    if not path.exists():
        with path.open("w", encoding="utf-8") as f:
            json.dump(DEFAULTS.get(name, {}), f, indent=4, ensure_ascii=False)


def read_json(name):
    _ensure(name)
    try:
        with (BASE_PATH / name).open("r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, ValueError):
        default = DEFAULTS.get(name, {})
        write_json(name, default)
        return default


def write_json(name, data):
    path = BASE_PATH / name
    tmp = path.with_suffix(path.suffix + ".tmp")
    try:
        with tmp.open("w", encoding="utf-8") as f:
            json.dump(data, f, indent=4, ensure_ascii=False)
        os.replace(tmp, path)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise
