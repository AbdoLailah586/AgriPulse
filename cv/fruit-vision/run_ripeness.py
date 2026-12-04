"""One command: download -> organize -> prepare -> train -> evaluate -> export -> benchmark."""
import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATASET = "leftin/fruit-ripeness-unripe-ripe-and-rotten"


def run(*args: str) -> None:
    print("\n>>>", " ".join(args), flush=True)
    if subprocess.run([sys.executable, *args], cwd=ROOT).returncode:
        raise SystemExit(f"Step failed: {' '.join(args)}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", help="already downloaded dataset folder (skips the download)")
    parser.add_argument("--config", default="configs/ripeness.yaml")
    args = parser.parse_args()

    import yaml
    data_dir = ROOT / yaml.safe_load((ROOT / args.config).read_text())["data_dir"]
    if data_dir.exists():
        print(f"Using existing data in {data_dir} (delete it to rebuild)")
    else:
        source = args.source
        if not source:
            import kagglehub
            source = kagglehub.dataset_download(DATASET)
        run("scripts/organize_ripeness.py", source, "--out", str(data_dir))
    for step in ("prepare", "train", "evaluate", "export", "benchmark"):
        run("-m", "fruitvision.cli", step, "--config", args.config)
    print("\nDONE. Model and reports are in the output_dir of the config.")


if __name__ == "__main__":
    main()
