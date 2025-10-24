from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path


def extract_numeric_suffix(directory_name: str) -> int:
    match = re.search(r"(\d+)$", directory_name)
    return int(match.group(1)) if match else -1


def main() -> None:
    qsheme_dir = Path(__file__).resolve().parent
    post_processing_script = qsheme_dir / "post_processing.py"
    if not post_processing_script.exists():
        print(f"post_processing.py not found at {post_processing_script}")
        sys.exit(1)

    result_dir = qsheme_dir / "Result"
    result_dir.mkdir(parents=True, exist_ok=True)

    graph_dirs = [
        p for p in qsheme_dir.iterdir() if p.is_dir() and p.name.startswith("graph_")
    ]
    if not graph_dirs:
        print(f"No graph_* folders found in {qsheme_dir}")
        sys.exit(0)

    graph_dirs.sort(key=lambda p: extract_numeric_suffix(p.name))

    python_executable = sys.executable or "python3"

    for graph_dir in graph_dirs:
        index = extract_numeric_suffix(graph_dir.name)
        output_file = result_dir / f"result_{index}.csv"

        cmd = [
            python_executable,
            str(post_processing_script),
            "--graph-folder",
            graph_dir.name,
            "--output",
            str(output_file),
            "--speed",
            "ultrafast",
        ]

        print("\n=== Running:", " ".join(cmd))
        try:
            completed = subprocess.run(
                cmd,
                cwd=qsheme_dir,
                check=False,
            )
            if completed.returncode == 0:
                print(f"✔ Completed graph {graph_dir.name} → {output_file}")
            else:
                print(
                    f"✖ Failed for {graph_dir.name} with exit code {completed.returncode}"
                )
        except Exception as exc:
            print(f"✖ Exception while processing {graph_dir.name}: {exc}")

    print("\nAll done.")


if __name__ == "__main__":
    main()

