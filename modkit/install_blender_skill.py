"""Install the bundled Blender skill for the current Codex user, without overwrites."""
import os
from pathlib import Path
import shutil


def main():
    source = Path(__file__).parent / "skills" / "blender-game-art"
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    dest = home / "skills" / source.name
    files = ("SKILL.md", "agents/openai.yaml", "scripts/audit.py")
    if dest.exists():
        if all((dest / p).is_file() and (dest / p).read_bytes() == (source / p).read_bytes()
               for p in files):
            print("Blender game art skill already installed")
            return
        raise SystemExit("Local skill differs. Review it before replacing.")
    dest.mkdir(parents=True, exist_ok=False)
    for name in files:
        (dest / name).parent.mkdir(exist_ok=True)
        shutil.copyfile(source / name, dest / name)
    print("Installed blender-game-art for Codex")


if __name__ == "__main__":
    main()
