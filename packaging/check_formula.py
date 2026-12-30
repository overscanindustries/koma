"""Pin a local copy of the Homebrew template to the exact sdist, or verify a rendered formula."""
import argparse
import hashlib
from pathlib import Path

TEMPLATE = Path(__file__).parent / "homebrew/Formula/koma.rb"


def render(archive: Path) -> str:
    template = TEMPLATE.read_text(encoding="utf-8")
    source = f'url "https://files.pythonhosted.org/packages/source/k/koma-gr/{archive.name}"'
    if source not in template or template.count("SDIST_SHA256") != 1:
        raise ValueError("expected the versioned koma-gr source archive and one formula placeholder")
    return template.replace("SDIST_SHA256", hashlib.sha256(archive.read_bytes()).hexdigest())


def check(archive: Path, formula: Path):
    if formula.read_text(encoding="utf-8") != render(archive):
        raise ValueError("formula does not match the release template and source archive hash")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("formula", type=Path)
    parser.add_argument("--render", action="store_true", help="create a new formula before checking it")
    args = parser.parse_args()
    if args.render:
        result = render(args.archive)
        with args.formula.open("x", encoding="utf-8") as f:
            f.write(result)
    check(args.archive, args.formula)
