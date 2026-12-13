// Helpers for building the page. Museum text is always added as text, never as HTML.

function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children.filter((child) => child !== null));
  return node;
}

function paragraph(text, className = "") {
  return el("p", { textContent: text, className });
}

function link(text, href) {
  return el("a", { textContent: text, href, target: "_blank", rel: "noopener" });
}

function button(text, onClick, className = "") {
  const node = el("button", { type: "button", textContent: text, className });
  node.addEventListener("click", onClick);
  return node;
}

function makerText(work) {
  return work.attribution.join("; ") || work.culture || "Maker not named by the museum";
}

function museumNames(work) {
  return [...new Set([work, ...work.also].map((record) => record.museum))];
}

// The copy of an image saved on this computer, if there is one, or else its own address.
function imageAddress(work, url) {
  return (url === work.image_large_url ? work.saved_image_large_url : work.saved_image_url) || url;
}

// Images load from this computer if saved, or else straight from the museum's server
// or Wikimedia Commons. If the large one fails, the normal one is tried before giving up.
function museumImage(work, url) {
  const addresses = [url, work.image_url].flatMap((each) => [imageAddress(work, each), each]);
  const untried = [...new Set(addresses)];
  const img = el("img", { alt: work.title, decoding: "async", draggable: false });
  img.addEventListener("error", () => {
    if (untried.length) {
      img.src = untried.shift();
    } else {
      img.replaceWith(el("span", { className: "no-image", textContent: "Image unavailable" }));
    }
  });
  img.src = untried.shift();
  return img;
}

// A short warning for the wall, or null if the last check found nothing to say.
function checkNote(work) {
  if (!work.check) return "Not checked";
  if (work.check.error || work.check.image) return "Check failed";
  return work.check.rights.some((note) => note.agrees === false) ? "See rights note" : null;
}
