# What's next

Open Gallery 0.2.0 is in progress. The newest installer is on the [Releases page](https://github.com/lukeinthecity/open-gallery/releases).

## Done for 0.2.0

- The J. Paul Getty Museum, with 24 works
- The code to keep copies of images on the computer (`gallery/images.py`). Nothing uses it to save images yet.
- The app's own local server (`gallery/pages.py`), which answers only to this computer

## Still to do for 0.2.0

1. **Rijksmuseum.** Its [data services](https://data.rijksmuseum.nl/) need no key. Images are marked Public Domain Mark or CC0 in each record. Only some works have an English description, and none of the 13 sampled had ownership history.
2. **National Gallery of Art, Washington.** Its [open data](https://github.com/NationalGalleryOfArt/opendata) is a set of CC0 files. `published_images.csv` says which images are open. It has ownership history but no descriptions, so those would come from Wikipedia, which covers few of its works.
3. **A Settings button** to keep images on the computer: on or off, normal or large images, progress, space used, and deleting them. Off by default. Saving must stop promptly when switched off, and unused copies must be removed after a collection update.
4. **A security check** of that switch, as it lets the installed app download files.
5. **Help and About** updated for it, then the release.

## To decide

- **The Walters Art Museum, Baltimore.** Its images are CC0, but its website puts its longer descriptions under the GNU Free Documentation License. Using them means including that licence with the app.

## Not tested yet

- Windows 10, and computers without Microsoft Edge WebView2
- Updating from 0.1.0 to a newer version
