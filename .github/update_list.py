"""Builds pluginmaster.json from the latest release of every plugin in plugins.txt.

One plugin that cannot be read stops everything: the published list stays as it was, never cut short.
The download counts are the exception: when GitHub does not give them, the previous ones are kept.
"""
import json
import os
import pathlib
import sys
import urllib.request

OWNER = "https://github.com/lumi-xiv"
API = "https://api.github.com/repos/lumi-xiv"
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


def fetch_releases(name):
    headers = {"Accept": "application/vnd.github+json"}
    if os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    releases = []
    page = 1
    while True:
        request = urllib.request.Request(f"{API}/{name}/releases?per_page=100&page={page}", headers=headers)
        with urllib.request.urlopen(request, timeout=60) as answer:
            batch = json.loads(answer.read())
        releases += batch
        if len(batch) < 100:
            return releases
        page += 1


def count_downloads(releases, file_name):
    """Every download of the plugin's zip, all versions together: updates count too, not only first installs."""
    return sum(asset["download_count"] for release in releases for asset in release["assets"] if asset["name"] == file_name)


def previous_counts():
    try:
        published = json.loads((ROOT / "pluginmaster.json").read_text(encoding="utf-8"))
        return {plugin["InternalName"]: plugin.get("DownloadCount", 0) for plugin in published}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}


def add_counts(name, entries, previous):
    try:
        releases = fetch_releases(name)
        counts = [count_downloads(releases, entry["DownloadLinkInstall"].rsplit("/", 1)[-1]) for entry in entries]
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"::warning::{name}: download count not read, the previous one is kept ({error})")
        counts = [previous.get(entry["InternalName"], 0) for entry in entries]
    for entry, count in zip(entries, counts):
        entry["DownloadCount"] = count


def main():
    lines = (ROOT / "plugins.txt").read_text(encoding="utf-8").splitlines()
    names = [line.strip() for line in lines if line.strip() and not line.startswith("#")]
    if not names:
        sys.exit("plugins.txt is empty")

    previous = previous_counts()
    plugins = []
    for name in names:
        try:
            entries = fetch(name)
            check(name, entries)
        except (OSError, ValueError, AttributeError) as error:
            sys.exit(f"{name}: {error}")
        add_counts(name, entries, previous)
        plugins += entries

    internal = [plugin["InternalName"] for plugin in plugins]
    if len(set(internal)) != len(internal):
        sys.exit("two plugins have the same InternalName")

    text = json.dumps(plugins, indent=2, ensure_ascii=False) + "\n"
    (ROOT / "pluginmaster.json").write_text(text, encoding="utf-8", newline="\n")
    for plugin in plugins:
        print(plugin["InternalName"], plugin["AssemblyVersion"], plugin["DownloadCount"], "downloads")


if __name__ == "__main__":
    main()
