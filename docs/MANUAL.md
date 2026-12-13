# Open Gallery user manual

Version 0.2.0, updated 13 December 2026. The version is that of the app it describes. If the [Releases page](https://github.com/lukeinthecity/open-gallery/releases) still offers an older one, use the manual that was installed with it.

- [Install, update and remove](#install-update-and-remove)
- [The wall](#the-wall)
- [Find works](#find-works)
- [Read an entry](#read-an-entry)
- [What the notes mean](#what-the-notes-mean)
- [Keyboard](#keyboard)
- [If something goes wrong](#if-something-goes-wrong)
- [Sources](#sources)
- [Changes to this manual](#changes-to-this-manual)

The app has a shorter version of this guide: choose **Help** at the bottom left. This manual is installed with the app as a PDF: look for **Open Gallery Manual** in the Start menu. The [newest version](https://github.com/lukeinthecity/open-gallery/blob/main/docs/MANUAL.md) is online.

## Install, update and remove

You need 64-bit Windows 10 or 11 and an internet connection. The app has been tested on Windows 11 only.

**To install:**

1. Download `OpenGallery-Setup-<version>.exe` from the [Releases page](https://github.com/lukeinthecity/open-gallery/releases).
2. Run it. It installs for your user account, so it doesn't need an administrator password.
3. Open **Open Gallery** from the Start menu.

The installer isn't digitally signed, so Windows may show "Windows protected your PC". To continue, choose **More info**, then **Run anyway**.

**To update,** close the app, then download and run the newer installer. You don't need to remove the old version. New works and corrections to entries also arrive this way: the app doesn't update its collection by itself.

**To remove,** open Windows **Settings**, then **Apps**, then **Installed apps**. Find Open Gallery and choose **Uninstall**. This also deletes the app's copy of the collection.

## The wall

![The whole wall, with works in rows under headings from Before 500 BCE to Date not recorded](images/wall.png)

The app opens with every work in view.

- **Move:** drag the wall.
- **Zoom:** turn the mouse wheel, pinch on a touchpad or touchscreen, or use **+** and **−** at the bottom right. Pictures get sharper as you get closer, where the source offers a larger image.
- **See everything again:** choose **Whole wall** at the bottom right.

Captions appear when you are close enough to read them.

![A closer view of the works from 1850 to 1899, with captions](images/section.png)

## Find works

**Arrange the wall** with the buttons at the top:

| Button | Groups works by |
| --- | --- |
| Period | When they were made |
| Place | Where they were made or, if the museum doesn't say, their maker's nationality |
| Maker | Who made them, filed by last name |
| Museum | The museum that holds them |

The app makes the period and place groups from the museums' dates and wording. Works without the information are in a group at the end, such as "Date not recorded".

**Go to a group** by choosing it in the list on the left. The number beside it is how many works it has.

**Search** by typing in the box at the top. The wall then shows only the works that contain all your words. The search looks in titles, makers, places, dates, materials, descriptions, museums and museum numbers. Accents and capital letters don't matter. Clear the box to bring every work back.

![A search for monet, showing 6 of 140 works](images/search.png)

## Read an entry

Click a picture to open its entry.

![The entry for Twilight in the Wilderness by Frederic Edwin Church](images/entry.png)

The buttons under the title take you to the work's period, place or maker on the wall. Below them are:

| Section | What it tells you |
| --- | --- |
| Attribution | Who made the work, in the museum's words |
| About this work, or About the maker | A short description, and who wrote it |
| Related works | Up to six others, each with the reason it is there. **Back** returns to the entry you came from. |
| Provenance | Who has owned the work. If the museum's open data doesn't say, the entry tells you so. |
| Credit line | How the museum asks for the work's origin to be given |
| Usage and rights | Whether you may reuse the image, and what Wikidata and Wikimedia Commons say about it |
| Other records of this work | Shown only if more than one museum record describes the same work |
| Source | The museum, its number for the work, and links to its page and the wikis |

Links open in your web browser.

![The end of the same entry, with its credit line, rights and source links](images/entry-rights.png)

To return to the wall, choose **Close** or click outside the entry.

## What the notes mean

Most sections end with a note on how they were checked. It names the source and the date.

| Note | Meaning |
| --- | --- |
| Matches the live record | The section agreed with its source on that date. |
| Updated to match the live record | The source had changed, so the entry was changed too. |
| Nothing given in the live record | The source has no information for this section. |
| Could not be re-checked | The source couldn't be reached, so the earlier information was kept. |

A picture on the wall may also have a note in its caption:

| Note | Meaning |
| --- | --- |
| See rights note | The sources differ about rights. Read **Usage and rights** in the entry. |
| Check failed | The record or its image couldn't be checked. The entry says why. |
| Not checked | The entry hasn't been checked since it was added. |

A match can't prove that the source is right. Copyright also differs between countries, so check the museum's page before you rely on an entry.

## Keyboard

| Key | What it does |
| --- | --- |
| Arrow keys | Move the wall, or scroll an open entry |
| + and − | Zoom in and out |
| 0 | Show the whole wall |
| Tab | Go to the next button or work |
| Enter | Open the selected work |
| Esc | Close an entry, Help or About |

## If something goes wrong

**"Image unavailable", or empty frames.** Images come from the museums and Wikimedia Commons, so you need an internet connection. Check it, then close the app and open it again. If only one image is missing, its source may be unavailable for now. The text of every entry works without the internet.

**"Nothing matches".** The search needs every word you typed. Try fewer or different words.

**The installer says Microsoft Edge WebView2 was not found.** The app needs it to show its window. It comes with Windows 11. You can get it free from [Microsoft](https://developer.microsoft.com/microsoft-edge/webview2).

**Something else, or a mistake in an entry.** Report it on the [Issues page](https://github.com/lukeinthecity/open-gallery/issues). For an entry, give its title and museum number.

## Sources

This is the definitive list of where everything in the collection comes from. The collection has 140 works. A test in the project compares the numbers below with the collection, so the list can't fall behind it.

### Museums

Each work's title, maker, date, materials and credit line come from the museum that holds it.

| Museum | Works | Open data service |
| --- | --- | --- |
| [The Cleveland Museum of Art](https://www.clevelandart.org/) | 59 | [Open Access API](https://openaccess-api.clevelandart.org/) |
| [J. Paul Getty Museum](https://www.getty.edu/museum/) | 24 | [Museum collection data](https://data.getty.edu/museum/collection/docs/) |
| [The Metropolitan Museum of Art](https://www.metmuseum.org/) | 24 | [Collection API](https://metmuseum.github.io/) |
| [Art Institute of Chicago](https://www.artic.edu/) | 18 | [Public API](https://api.artic.edu/docs/) |
| [Wellcome Collection](https://wellcomecollection.org/) | 15 | [Catalogue API](https://developers.wellcomecollection.org/docs/catalogue) |

### Wikis

These fill gaps that the museums' open data leaves, and are compared with the museums on rights. They are written by volunteers.

| Wiki | Used for |
| --- | --- |
| [Wikidata](https://www.wikidata.org/) | Matching works, comparing rights, and ownership history for some works |
| [Wikipedia](https://www.wikipedia.org/) | Descriptions for some works, and links to articles |
| [Wikimedia Commons](https://commons.wikimedia.org/) | Images for some works, comparing rights, and links to images |

### Images

| Works held by | Works | Image from | Marked as |
| --- | --- | --- | --- |
| The Cleveland Museum of Art | 59 | The museum | [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |
| J. Paul Getty Museum | 24 | The museum | [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |
| The Metropolitan Museum of Art | 24 | The museum | [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |
| Art Institute of Chicago | 16 | Wikimedia Commons | Public domain |
| Art Institute of Chicago | 2 | Wikimedia Commons | [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |
| Wellcome Collection | 15 | The museum | [Public Domain Mark](https://creativecommons.org/publicdomain/mark/1.0/) |

### Descriptions

| Works held by | Works | Text from | Licence |
| --- | --- | --- | --- |
| The Cleveland Museum of Art | 59 | The museum | [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |
| J. Paul Getty Museum | 24 | The museum | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| The Metropolitan Museum of Art | 24 | Wikipedia | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| Art Institute of Chicago | 14 | The museum | [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |
| Art Institute of Chicago | 4 | The museum | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| Wellcome Collection | 15 | The museum | Not stated |

- **Wikipedia texts** are excerpts, and long ones are shortened. Each entry links to the exact version quoted, whose history lists its authors. If you reuse these texts, the licence asks you to credit them and share changes under the same terms.
- **Wellcome's records** don't state a licence for their descriptions. Its websites say their content is [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) except where otherwise noted.
- **Getty's texts** are © J. Paul Getty Trust.
- **Formatting** has been removed from the museums' texts.

### Ownership history

| Works held by | Works | History from |
| --- | --- | --- |
| The Cleveland Museum of Art | 58 | The museum |
| The Cleveland Museum of Art | 1 | None given |
| J. Paul Getty Museum | 23 | The museum |
| J. Paul Getty Museum | 1 | None given |
| The Metropolitan Museum of Art | 14 | Wikidata |
| The Metropolitan Museum of Art | 10 | None given |
| Art Institute of Chicago | 18 | The museum |
| Wellcome Collection | 15 | None given |

[Wikidata's facts](https://www.wikidata.org/wiki/Wikidata:Licensing) are CC0. Its ownership history may be incomplete or out of order, and the entries say so.

## Changes to this manual

| Version | Date | Changes |
| --- | --- | --- |
| 0.2.0 | 13 December 2026 | Added the J. Paul Getty Museum to the sources |
| 0.1.0 | 13 December 2026 | First version |
