# Open Gallery user manual

Version 0.3.0, updated 14 December 2026. The version is that of the app it describes. If the [Releases page](https://github.com/lukeinthecity/open-gallery/releases) still offers an older one, use the manual that was installed with it.

- [Install, update and remove](#install-update-and-remove)
- [The wall](#the-wall)
- [Find works](#find-works)
- [Read an entry](#read-an-entry)
- [Keep images on your computer](#keep-images-on-your-computer)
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

**To update,** close the app, then download and run the newer installer. You don't need to remove the old version, and your settings and saved images are kept. New works and corrections to entries also arrive this way: the app doesn't update its collection by itself.

**To find out whether there is a newer version,** choose **Settings** at the bottom left, then **Check for a newer version**. The app asks GitHub, where Open Gallery is published, for the number of the newest version and tells you whether you have it. It doesn't download or install anything.

**To remove,** open Windows **Settings**, then **Apps**, then **Installed apps**. Find Open Gallery and choose **Uninstall**. This also deletes the app's copy of the collection, your settings and any images it has saved.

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

![A search for monet, showing 8 of 348 works](images/search.png)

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

## Keep images on your computer

Images normally load from the museums and Wikimedia Commons as you look at them. The app can keep copies on your computer instead. They then appear sooner, and the gallery works without the internet.

1. Choose **Settings** at the bottom left.
2. Select **Keep copies of the images on this computer**.
3. Choose which images to keep:

| Choice | What is kept | Space needed |
| --- | --- | --- |
| Normal images | The images shown on the wall | About 42 MB |
| Large images too | Also the sharper images shown close up and in entries | About 520 MB in all |

![Settings, with normal images chosen and 21 of 348 images saved](images/settings.png)

The app saves the images in the background and shows how far it has got. On a fast connection it takes about five minutes for normal images, and about eight more for large ones. You can carry on using the gallery or close Settings meanwhile. If you close the app before it has finished, it carries on the next time you open the app.

- **To stop saving,** clear **Keep copies of the images on this computer**. The copies already saved are kept, and the app still uses them.
- **To get the space back,** choose **Delete the saved images**. This also stops the saving.
- **If some images could not be saved,** check your internet connection, then choose **Try again**. The app also tries again each time it opens.

Saving is off until you switch it on. The copies are kept in the app's own folder, `%LOCALAPPDATA%\Open Gallery\images`. The app stops saving before the disk has less than 500 MB free. After you update the app, it removes copies that the new collection doesn't use and saves any that are missing.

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

**"Image unavailable", or empty frames.** Images come from the museums and Wikimedia Commons, so you need an internet connection unless you have [kept copies of them](#keep-images-on-your-computer). Check your connection, then close the app and open it again. If only one image is missing, its source may be unavailable for now. The text of every entry works without the internet.

**"The app couldn't check" in Settings.** GitHub couldn't be reached or was busy when you chose **Check for a newer version**. Check your internet connection and try again later, or look at the [Releases page](https://github.com/lukeinthecity/open-gallery/releases) yourself.

**"Saving stopped" in Settings.** The app couldn't write the images to your computer. The message says why. The usual reason is that the disk is nearly full. Free some space, then choose **Try again**.

**"Nothing matches".** The search needs every word you typed. Try fewer or different words.

**The installer says Microsoft Edge WebView2 was not found.** The app needs it to show its window. It comes with Windows 11. You can get it free from [Microsoft](https://developer.microsoft.com/microsoft-edge/webview2).

**Something else, or a mistake in an entry.** Report it on the [Issues page](https://github.com/lukeinthecity/open-gallery/issues). For an entry, give its title and museum number.

## Sources

This is the definitive list of where everything in the collection comes from. The collection has 348 works. A test in the project compares the numbers below with the collection, so the list can't fall behind it.

### Museums

Each work's title, maker, date, materials and credit line come from the museum that holds it.

| Museum | Works | Open data service |
| --- | --- | --- |
| [The Metropolitan Museum of Art](https://www.metmuseum.org/) | 77 | [Collection API](https://metmuseum.github.io/) |
| [Rijksmuseum](https://www.rijksmuseum.nl/en) | 75 | [Data services](https://data.rijksmuseum.nl/) |
| [The Cleveland Museum of Art](https://www.clevelandart.org/) | 59 | [Open Access API](https://openaccess-api.clevelandart.org/) |
| [National Gallery of Art](https://www.nga.gov/) | 30 | [Open data](https://github.com/NationalGalleryOfArt/opendata) |
| [National Museum of Asian Art](https://asia.si.edu/) | 30 | [Smithsonian Open Access](https://www.si.edu/openaccess) |
| [J. Paul Getty Museum](https://www.getty.edu/museum/) | 24 | [Museum collection data](https://data.getty.edu/museum/collection/docs/) |
| [The Walters Art Museum](https://thewalters.org/) | 20 | [Open data](https://github.com/WaltersArtMuseum/api-thewalters-org) |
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
| The Metropolitan Museum of Art | 77 | The museum | [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |
| Rijksmuseum | 75 | The museum | [Public Domain Mark](https://creativecommons.org/publicdomain/mark/1.0/) |
| The Cleveland Museum of Art | 59 | The museum | [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |
| National Gallery of Art | 30 | The museum | [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |
| National Museum of Asian Art | 30 | The museum | [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |
| J. Paul Getty Museum | 24 | The museum | [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |
| The Walters Art Museum | 20 | The museum | [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |
| Art Institute of Chicago | 16 | Wikimedia Commons | Public domain |
| Art Institute of Chicago | 2 | Wikimedia Commons | [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |
| Wellcome Collection | 15 | The museum | [Public Domain Mark](https://creativecommons.org/publicdomain/mark/1.0/) |

The J. Paul Getty Museum, the National Gallery of Art and the Walters Art Museum ask for a credit when you reuse their images. Each entry gives the wording under **Usage and rights**.

### Descriptions

| Works held by | Works | Text from | Licence |
| --- | --- | --- | --- |
| The Metropolitan Museum of Art | 77 | Wikipedia | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| Rijksmuseum | 75 | The museum | [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |
| The Cleveland Museum of Art | 59 | The museum | [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |
| National Gallery of Art | 30 | Wikipedia | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| National Museum of Asian Art | 30 | The museum | [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |
| J. Paul Getty Museum | 24 | The museum | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| The Walters Art Museum | 20 | Wikipedia | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| Art Institute of Chicago | 14 | The museum | [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |
| Art Institute of Chicago | 4 | The museum | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| Wellcome Collection | 15 | The museum | Not stated |

- **Wikipedia texts** are excerpts, and long ones are shortened. Each entry links to the exact version quoted, whose history lists its authors. If you reuse these texts, the licence asks you to credit them and share changes under the same terms.
- **Wellcome's records** don't state a licence for their descriptions. Its websites say their content is [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) except where otherwise noted.
- **Getty's texts** are © J. Paul Getty Trust.
- **The Rijksmuseum's texts** are the labels it shows beside the works.
- **The National Museum of Asian Art's texts** are the opening paragraphs of its labels.
- **The National Gallery of Art's** open data has no descriptions, so all of its works here have one from Wikipedia.
- **The Walters Art Museum's** own descriptions are under the GNU Free Documentation License, which has conditions. They are not used, so all of its works here have a description from Wikipedia.
- **Formatting** has been removed from the museums' texts.

### Ownership history

| Works held by | Works | History from |
| --- | --- | --- |
| The Metropolitan Museum of Art | 25 | Wikidata |
| The Metropolitan Museum of Art | 52 | None given |
| Rijksmuseum | 42 | The museum |
| Rijksmuseum | 13 | Wikidata |
| Rijksmuseum | 20 | None given |
| The Cleveland Museum of Art | 58 | The museum |
| The Cleveland Museum of Art | 1 | None given |
| National Gallery of Art | 29 | The museum |
| National Gallery of Art | 1 | None given |
| National Museum of Asian Art | 30 | The museum |
| J. Paul Getty Museum | 23 | The museum |
| J. Paul Getty Museum | 1 | None given |
| The Walters Art Museum | 20 | The museum |
| Art Institute of Chicago | 18 | The museum |
| Wellcome Collection | 15 | None given |

[Wikidata's facts](https://www.wikidata.org/wiki/Wikidata:Licensing) are CC0. Its ownership history may be incomplete or out of order, and the entries say so.

## Changes to this manual

| Version | Date | Changes |
| --- | --- | --- |
| 0.3.0 | 14 December 2026 | Added Check for a newer version to Settings. Added the National Museum of Asian Art and the Walters Art Museum to the sources, and more works from the Metropolitan Museum of Art and the Rijksmuseum. |
| 0.2.0 | 13 December 2026 | Added the J. Paul Getty Museum, the Rijksmuseum and the National Gallery of Art to the sources. Added Settings, for keeping images on your computer. |
| 0.1.0 | 13 December 2026 | First version |
