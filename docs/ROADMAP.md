# What's next

Open Gallery 0.3.0 is the newest version. Its installer is on the [Releases page](https://github.com/lukeinthecity/open-gallery/releases).

## To do for 0.4.0

1. **Zoom in an entry.** When you open a work from the wall, its image should be zoomable, as the wall is. For 144 of the 348 works, the app asks the museum's server for an image no more than 1,600 pixels wide. Those servers can supply larger ones where the original is larger, which would give more to zoom into.
2. **Move between entries.** Click the left or right side of the image, or press the left or right arrow key, to go to the work before or after. The order is that of the wall, so it changes with Period, Place, Maker and Museum.

How they work together:

- **Zoomed in,** dragging moves around the image. Clicks and the arrow keys go to another work only when the whole image is in view.
- **With a search,** you move only through the works it found, as on the wall.
- **At the first and last work,** you stop. It doesn't go round again.
- **After opening a related work,** left and right carry on from that work's place on the wall. **Back** still returns to where you were.

## Done in 0.3.0

- **Check for a newer version**, a button in Settings. It asks GitHub for the number of the newest version and says whether you have it. It doesn't download or install anything, because the installer isn't signed and the app couldn't tell a real one from a fake.
- **More from the museums already here.** The Metropolitan Museum of Art's works are now chosen from those that Wikipedia writes about, with no department taking more than its share: 53 more, from eleven departments. The Rijksmuseum has 75 of its Top 100, up from 45.
- **The Walters Art Museum, Baltimore.** Its images are CC0, marked on each work's page. Its own descriptions are under the GNU Free Documentation License and are not used: Wikipedia supplies them, as for the National Gallery of Art.
- **The National Museum of Asian Art**, the Smithsonian's, chosen to fill a gap: 30 works from Japan, China, India, Korea, Indonesia, Thailand and Iraq. Its images and its texts are CC0, marked on each record. The Smithsonian's API needs a key, so the app reads its data files.
- **A script for the manual's pictures**, `make_pictures.py`.
- **A test of the rule for what gets in**, applied to every work in the collection: an image marked CC0, public domain or Public Domain Mark, and a description under an open licence.
- **Updating tested.** 0.3.0 was installed over 0.2.0, which brought in the new collection. It was then installed over itself with images saved, and the saved images were kept.

The collection has 348 works from nine museums, and the wall is less lopsided than it was. France, the Low Countries and Italy had 131 of 215 works and now have 174 of 348. Japan went from 2 works to 18, China from 7 to 17, India from 5 to 12 and Korea from 1 to 7.

## To decide

- **The Minneapolis Institute of Art.** It has far more Asian and African art than any museum here, and its records mark many images as public domain. But its terms also say that images are for limited non-commercial and educational use. It stays out unless the museum makes clear which applies.

## Done in 0.2.0

- Three more museums: the J. Paul Getty Museum, the Rijksmuseum and the National Gallery of Art, Washington. The collection grew from 116 works to 215. The manual has the [list of sources](MANUAL.md#sources).
- **Settings**, to keep copies of the images on the computer so that the gallery works without the internet: on or off, normal or large images, progress, space used, and deleting them. It is off until switched on. Saving stops within a moment of being switched off, and copies that an updated collection no longer uses are removed.
- The app's own local server (`gallery/pages.py`), which answers only to this computer.
- A security check of that switch, as it lets the installed app download files. It led to these changes:
  - The page can call a fixed set of the app's functions and reach nothing else. None of them takes an address or a file name.
  - The window shows no page but the app's own, even if a file or link is dropped on it.
  - Every step of a redirect must be secure, not only the last.
  - Only files that the app made are ever deleted.
  - Saving leaves 500 MB of the disk free, and gives up on a server that sends too slowly.
  - One bad address or odd reply fails by itself and no longer stops the rest.
- Help, About and the manual updated for all of this.

## Not tested yet

- Windows 10, and computers without Microsoft Edge WebView2
- An update that changes the collection while images are saved. Its two halves were tested apart: 0.2.0 to 0.3.0 with no images saved, and 0.3.0 over itself with images saved.
- Keeping images while two windows of the app are open at once

## Known limits

- Checking the National Gallery of Art's works downloads its data files each time, about 220 MB.
- Choosing the Metropolitan Museum of Art's works takes about eight minutes. Its server turns away a program that asks quickly.
- Checking the Walters Art Museum's works reads each work's page on its website, as only the page says whether a picture is open. If the page is redesigned, the checks fail until `gallery/walters.py` is brought up to date. They can't pass by mistake.
- Africa, the Islamic world and the Americas are still thin. The museums here have few such works that either they or Wikipedia describe under an open licence.
- The Rijksmuseum gives some places and makers' notes in Dutch only, such as "Neurenberg".
