"""Builds pluginmaster.json from the latest release of every plugin in plugins.txt.

One plugin that cannot be read stops everything: the published list stays as it was, never cut short.
"""
import json
import pathlib
import sys
import urllib.request

OWNER = "https://github.com/lumi-xiv"
ROOT = pathlib.Path(__file__).resolve().parent.parent


def fetch(name):
    with urllib.request.urlopen(f"{OWNER}/{name}/releases/latest/download/pluginmaster.json", timeout=60) as answer:
        return json.loads(answer.read().decode("utf-8-sig"))


def check(name, entries):
    if not isinstance(entries, list) or not entries:
        raise ValueError("its list is empty or not a list")
    for entry in entries:
        for field in ("InternalName", "AssemblyVersion"):
            if not isinstance(entry.get(field), str) or not entry[field]:
                raise ValueError(f"{field} is missing")
        for field in ("DownloadLinkInstall", "DownloadLinkUpdate"):
            if not str(entry.get(field)).startswith(f"{OWNER}/{name}/releases/download/"):
                raise ValueError(f"{field} does not point to its own releases")


def main():
    lines = (ROOT / "plugins.txt").read_text(encoding="utf-8").splitlines()
    names = [line.strip() for line in lines if line.strip() and not line.startswith("#")]
    if not names:
        sys.exit("plugins.txt is empty")

    plugins = []
    for name in names:
        try:
            entries = fetch(name)
            check(name, entries)
        except (OSError, ValueError, AttributeError) as error:
            sys.exit(f"{name}: {error}")
        plugins += entries

    internal = [plugin["InternalName"] for plugin in plugins]
    if len(set(internal)) != len(internal):
        sys.exit("two plugins have the same InternalName")

    text = json.dumps(plugins, indent=2, ensure_ascii=False) + "\n"
    (ROOT / "pluginmaster.json").write_text(text, encoding="utf-8", newline="\n")
    for plugin in plugins:
        print(plugin["InternalName"], plugin["AssemblyVersion"])


if __name__ == "__main__":
    main()
