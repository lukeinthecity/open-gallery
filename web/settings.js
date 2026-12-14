// Settings: whether copies of the images are kept on this computer, and a check for a newer version.
// The app does the saving (gallery/keeper.py); this shows the choices and how far it has got.

const settingsNotice = document.getElementById("settings");
const keepImages = document.getElementById("keep-images");
const imageSizes = [...document.querySelectorAll("#image-sizes input")];
const imageStatus = document.getElementById("image-status");
const imageCount = document.getElementById("image-count");
const imageProgress = document.getElementById("image-progress");
const retryImages = document.getElementById("retry-images");
const deleteImages = document.getElementById("delete-images");

const IMAGE_STATES = {
  off: "Saving is off. The copies already saved are still used.",
  saving: "Saving images. You can carry on using the gallery.",
  complete: "Every image is saved. The gallery now works without the internet.",
  incomplete:
    "Some images could not be saved. Check your internet connection, then choose Try again. They are also tried again each time you open the app.",
};

let statusTimer = 0;
let latestRequest = 0;

// Sizes as Windows gives them.
function megabytes(bytes) {
  const size = bytes / 1024 ** 2;
  if (size >= 1000) return `${(size / 1024).toFixed(1)} GB`;
  return size >= 100 ? `${Math.round(size)} MB` : `${size.toFixed(1)} MB`;
}

function showImageSettings(status) {
  keepImages.checked = status.keep;
  for (const option of imageSizes) {
    option.checked = (option.value === "large") === status.large;
    option.disabled = !status.keep;
  }
  let text = IMAGE_STATES[status.state];
  if (status.state === "stopped") text = `Saving stopped: ${status.problem}. Choose Try again once that is put right.`;
  if (status.state === "off" && !status.saved) text = "No images are kept on this computer.";
  // Screen readers announce this when it changes, so leave it alone when it hasn't.
  if (imageStatus.textContent !== text) imageStatus.textContent = text;
  imageCount.textContent = status.bytes
    ? `${status.saved} of ${status.wanted} images saved, using ${megabytes(status.bytes)}.`
    : "";
  imageProgress.hidden = status.state !== "saving";
  imageProgress.max = status.wanted;
  imageProgress.value = status.saved;
  retryImages.hidden = !["incomplete", "stopped"].includes(status.state);
  deleteImages.hidden = !status.bytes;

  clearTimeout(statusTimer);
  if (settingsNotice.open && status.state === "saving") {
    statusTimer = setTimeout(() => askAboutImages("image_settings"), 1000);
  }
}

// Ask the app for something and show where things then stand. Only the answer to the
// latest request counts, so a slow one can't undo a newer choice on screen.
async function askAboutImages(request, ...values) {
  const mine = ++latestRequest;
  try {
    const status = await window.pywebview.api[request](...values);
    if (mine === latestRequest) showImageSettings(status);
  } catch (error) {
    console.error(error);
    if (mine === latestRequest) imageStatus.textContent = "That didn't work. Close Settings, then try again.";
  }
}

function chooseImages() {
  askAboutImages("keep_images", keepImages.checked, imageSizes.find((option) => option.value === "large").checked);
}

keepImages.addEventListener("change", chooseImages);
for (const option of imageSizes) option.addEventListener("change", chooseImages);
retryImages.addEventListener("click", chooseImages);
deleteImages.addEventListener("click", async () => {
  await askAboutImages("delete_images");
  useSavedImages();
});
document.getElementById("open-settings").addEventListener("click", () => askAboutImages("image_settings"));

// Whether there is a newer version. The app only asks and says: the user fetches it from the Releases page.
const checkUpdate = document.getElementById("check-update");
const updateStatus = document.getElementById("update-status");

function showUpdate(found) {
  const page = link("the Releases page", found.page);
  if (found.problem) {
    updateStatus.replaceChildren(`The app couldn't check: ${found.problem}. Try again later, or look on `, page, ".");
  } else if (found.newer) {
    updateStatus.replaceChildren(
      `Version ${found.newest} is available. You have ${found.current}. Get it from `,
      page,
      ", then close Open Gallery and run the installer.",
    );
  } else {
    updateStatus.textContent = `You have the newest version, ${found.current}.`;
  }
}

checkUpdate.addEventListener("click", async () => {
  checkUpdate.disabled = true;
  updateStatus.textContent = "Asking GitHub…";
  try {
    showUpdate(await window.pywebview.api.check_for_update());
  } catch (error) {
    console.error(error);
    updateStatus.textContent = "That didn't work. Close Settings, then try again.";
  }
  checkUpdate.disabled = false;
});
settingsNotice.addEventListener("close", () => {
  clearTimeout(statusTimer);
  updateStatus.textContent = ""; // an old answer would be stale the next time
  useSavedImages(); // any saved meanwhile
});
