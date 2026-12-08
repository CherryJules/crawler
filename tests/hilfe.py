from pathlib import Path

ORDNER = Path(__file__).parent / "fixtures"


def fixture(name: str) -> str:
    return (ORDNER / name).read_bytes().decode("utf-8", "replace")
