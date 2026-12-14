# Open Gallery

A Windows desktop app that hangs openly shared art and historical images from museums on one large wall. You can pan and zoom around it, then open any work to read about it. It is inspired by the encyclopedia programs that came on a disc, where one entry led you to the next.

![The whole wall, with works in rows under headings by period](docs/images/wall.png)

The works come from museums that share their collections openly. The [user manual](docs/MANUAL.md) explains how to use the app and has the [definitive list of sources](docs/MANUAL.md#sources).

Each entry gives the maker, ownership history, rights and a short description, with links to the sources. Where the open data has no ownership history, the entry says so.

![The entry for Twilight in the Wilderness by Frederic Edwin Church](docs/images/entry.png)

Version 0.3.0 is in progress: see [what's next](docs/ROADMAP.md).

## Install

You need 64-bit Windows 10 or 11 and an internet connection. It has been tested on Windows 11 only.

1. Download `OpenGallery-Setup-<version>.exe` from the [Releases page](../../releases).
2. Run it. It installs for your user account and doesn't need an administrator password.

The installer isn't digitally signed, so Windows may show "Windows protected your PC". To continue, choose **More info**, then **Run anyway**.

Images load from the museums and Wikimedia Commons as you look at them. The app comes without them. If you choose **Keep copies of the images on this computer** in Settings, it saves them so that the gallery also works without the internet.

## What gets in

Only images marked CC0, public domain or Public Domain Mark by their source are included. Works with conditions, such as non-commercial use only, are left out. So are works that Wikidata lists as copyrighted, even if the museum says otherwise.

## How entries are checked

- Each record is fetched again from the museum and compared with the saved one.
- Each image is requested to confirm that it loads.
- Rights are compared with Wikidata and Wikimedia Commons, where they cover the work. Differences are shown in the entry.
- Works are matched to Wikidata by museum number or the museum's own link, never by title alone.
- Records of the same work are merged into one entry.

A match means the entry agreed with its source on the date shown. It can't prove that the source is right. Copyright also differs between countries, so check the museum's page before you rely on an entry.

## Run it from the code

You need Windows and Python 3.14. In PowerShell, from this folder:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

Other commands, each run with `.\.venv\Scripts\python.exe`:

| Command | What it does |
| --- | --- |
| `import_works.py` | Fetches works from the museums. Add `--source met` or `--limit 20` to narrow it. |
| `verify_works.py` | Checks every saved work against its sources. Takes several minutes. |
| `find_duplicates.py` | Looks for records of the same work. The import also runs this. |
| `make_pictures.py` | Retakes the pictures in `docs/images` from the app itself. Needs the internet. |
| `-m unittest` | Runs the tests. |

No API keys are needed. The scripts make requests slowly to respect the servers' limits.

## Build the installer

1. Install the build packages: `.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt`
2. Install [Inno Setup](https://jrsoftware.org/isdl.php) 6 or 7.
3. Set the version in `gallery/__init__.py` and at the top of `docs/MANUAL.md`, and add a line to the manual's list of changes. If the app's look or the collection has changed, run `make_pictures.py` and compare what it prints with the manual's captions.
4. Run `.\.venv\Scripts\python.exe build.py`. The installer and the manual as a PDF are left in `dist`. `make_manual.py` makes only the PDF, using Microsoft Edge.

The build stops if a test fails or if any entry hasn't passed its check.

## Licence and credits

The code is under the [MIT licence](LICENSE). The images, descriptions and museum data are not covered by it: see the [list of sources](docs/MANUAL.md#sources). [CREDITS.md](CREDITS.md) lists the software used.

The code was written with Claude Code, an AI coding tool made by Anthropic, under a person's direction. It may contain mistakes. The descriptions of works come from the museums and Wikipedia.

Open Gallery is independent. It is not affiliated with or endorsed by the museums, Wikimedia or Anthropic.
