import sys
from pathlib import Path

from factbot.ui import App


def data_dir() -> Path:
    base = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent
    d = base / "data"
    d.mkdir(exist_ok=True)
    return d


if __name__ == "__main__":
    App(data_dir()).mainloop()
