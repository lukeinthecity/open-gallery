# What's next

Open Gallery 0.3.0 is in progress. The newest installer, 0.2.0, is on the [Releases page](https://github.com/lukeinthecity/open-gallery/releases).

## Done for 0.3.0

- **Check for a newer version**, a button in Settings. It asks GitHub for the number of the newest version and says whether you have it. It doesn't download or install anything, because the installer isn't signed and the app couldn't tell a real one from a fake.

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

## To decide

- **The Walters Art Museum, Baltimore.** Its images are CC0, but its website puts its longer descriptions under the GNU Free Documentation License. Using them means including that licence with the app.

## Not tested yet

- Windows 10, and computers without Microsoft Edge WebView2
- Updating from one version to the next. Installing 0.3.0 over 0.2.0 will test it: settings and saved images should be kept.
- Keeping images while two windows of the app are open at once

## Known limits

- Checking the National Gallery of Art's works downloads its data files each time, about 220 MB.
- The Rijksmuseum gives some places and makers' notes in Dutch only, such as "Neurenberg".
