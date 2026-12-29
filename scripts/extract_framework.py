"""Extract the Media28 framework for the offline TB-9707F rebuild."""
import argparse
from pathlib import Path

from linker_images import open_image


def extract(system: Path, output: Path) -> None:
    fs = open_image(system)
    try:
        node = fs.root
        for name in ("system", "framework", "oplus-framework.jar"):
            node = fs.directory(node)[name]
        data = fs.read(node)
    finally:
        fs.data.close()
    with output.open("xb") as stream:
        stream.write(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("system", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    extract(args.system, args.output)
