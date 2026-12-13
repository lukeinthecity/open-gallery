// The wall: works hung in sections on a surface you can drag and zoom.
//
// Positions are in "wall units". The view says where the wall's corner is on
// screen (x, y) and how many pixels one wall unit takes up (scale).

const wallElement = document.getElementById("wall");
const hang = document.getElementById("hang");

const PICTURE_HEIGHT = 300;
const WIDEST_PICTURE = 640;
const NARROWEST_SPACE = 170; // room for a caption under a narrow picture
const CAPTION_HEIGHT = 130;
const HEADING_HEIGHT = 70;
const HEADING_ROOM = 150; // headings grow upwards into the line above when far away
const HEADING_SIZE = 30;
const GAP = 60;
const SECTION_GAP = 150;
const MARGIN = 40; // pixels around the wall when all of it is shown
const CLOSEST = 8;
const CAPTIONS_FROM = 0.5; // captions are unreadable when smaller than this
const LARGE_IMAGES = 3; // how many full-size images to hold at once
const DRAG_STARTS = 5; // pixels; anything less is a click

const wall = {
  view: { x: 0, y: 0, scale: 1 },
  size: { width: 0, height: 0 },
  whole: true, // whether all of it is in view
  pictures: [], // {work, node, img, x, y, width, height}
  sections: [], // {title, heading, x, y, width, height}
  chosen: null, // the section last picked, until the view is moved by hand
  onSection: () => {}, // called with the title of the section in view
};

function pictureSize(work) {
  const ratio = work.image_width && work.image_height ? work.image_width / work.image_height : 1;
  const width = Math.min(PICTURE_HEIGHT * ratio, WIDEST_PICTURE);
  return { width, height: width / ratio };
}

// Hang sections in lines no wider than the limit. Short sections share a line.
function arrange(sections, limit) {
  const pictures = [];
  const places = [];
  const line = HEADING_HEIGHT + PICTURE_HEIGHT + CAPTION_HEIGHT;
  let x = 0;
  let y = 0;
  let widest = 0;

  for (const { title, works } of sections) {
    const sizes = works.map(pictureSize);
    const spaces = sizes.map((size) => Math.max(size.width, NARROWEST_SPACE));
    const whole = spaces.reduce((sum, space) => sum + space + GAP, -GAP);
    if (x > 0 && x + whole > limit) {
      x = 0;
      y += line;
    }
    const place = { title, x, y, width: 0, height: line };
    works.forEach((work, i) => {
      if (x > place.x && x + spaces[i] > limit) {
        place.x = 0;
        x = 0;
        y += line;
      }
      const top = y + HEADING_HEIGHT + (PICTURE_HEIGHT - sizes[i].height) / 2;
      pictures.push({ work, x, y: top, space: spaces[i], ...sizes[i] });
      x += spaces[i] + GAP;
      place.width = Math.max(place.width, x - GAP - place.x);
      widest = Math.max(widest, x - GAP);
    });
    place.height = y + line - place.y;
    place.headingX = place.height > line ? 0 : place.x;
    places.push(place);
    x += SECTION_GAP - GAP;
  }
  return { pictures, places, width: widest, height: y + line };
}

function fitScale({ width, height }) {
  return Math.min(
    (wallElement.clientWidth - 2 * MARGIN) / width,
    (wallElement.clientHeight - 2 * MARGIN) / height,
    1,
  );
}

// Try a range of widths and keep the one that fills the window best.
function bestArrangement(sections) {
  let best = null;
  for (let limit = 1000; limit <= 16000; limit *= 1.12) {
    const option = arrange(sections, limit);
    if (!best || fitScale(option) > fitScale(best)) best = option;
  }
  return best;
}

function pictureNode(picture) {
  const { work } = picture;
  const note = checkNote(work);
  const frame = el("span", { className: "frame" });
  frame.style.height = `${picture.height}px`;
  frame.style.width = `${picture.width}px`;
  const node = el(
    "button",
    { className: "work", type: "button" },
    frame,
    el(
      "span",
      { className: "caption" },
      el("strong", { textContent: work.title }),
      el("span", { textContent: makerText(work) }),
      note ? el("em", { textContent: note }) : null,
    ),
  );
  node.setAttribute("aria-label", `${work.title}, ${makerText(work)}`);
  node.style.left = `${picture.x}px`;
  node.style.top = `${picture.y}px`;
  node.style.width = `${picture.space}px`;
  node.addEventListener("click", () => openEntry(work));
  node.addEventListener("focus", () => {
    if (node.matches(":focus-visible")) bringIntoView(picture);
  });
  return Object.assign(picture, { node, frame, img: null, large: false });
}

function hangWorks(sections) {
  stopMoving();
  const plan = sections.length ? bestArrangement(sections) : { pictures: [], places: [], width: 1, height: 1 };
  wall.size = { width: plan.width, height: plan.height };
  wall.sections = plan.places;
  wall.pictures = plan.pictures.map(pictureNode);

  // Headings stand before their works in the page, for screen readers and Tab.
  const nodes = [];
  let next = 0;
  sections.forEach(({ title, works }, i) => {
    const place = wall.sections[i];
    const heading = el("h2", { textContent: title });
    heading.style.left = `${place.headingX}px`;
    place.heading = heading;
    place.headingWidth = Math.max(place.width, NARROWEST_SPACE) + SECTION_GAP - 30;
    heading.style.top = `${place.y + HEADING_HEIGHT - 14 - HEADING_ROOM}px`;
    heading.style.height = `${HEADING_ROOM}px`;
    heading.style.width = `${place.headingWidth}px`;
    nodes.push(heading, ...wall.pictures.slice(next, next + works.length).map((picture) => picture.node));
    next += works.length;
  });
  hang.replaceChildren(...nodes);
  showWholeWall(false);
}

// --- Moving the view

function clampView({ x, y, scale }) {
  scale = Math.min(Math.max(scale, fitScale(wall.size)), CLOSEST);
  const keepInside = (offset, length, room) =>
    length + 2 * MARGIN <= room
      ? (room - length) / 2
      : Math.min(MARGIN, Math.max(room - length - MARGIN, offset));
  return {
    scale,
    x: keepInside(x, wall.size.width * scale, wallElement.clientWidth),
    y: keepInside(y, wall.size.height * scale, wallElement.clientHeight),
  };
}

function setView(view) {
  const { x, y, scale } = (wall.view = clampView(view));
  wall.whole = scale <= fitScale(wall.size) * 1.02;
  hang.style.transform = `translate(${x}px, ${y}px) scale(${scale})`;
  hang.style.setProperty("--pixel", `${1 / scale}px`);
  // Headings and captions keep a readable size on screen as the wall gets further away.
  const heading = Math.min(Math.max(HEADING_SIZE, 15 / scale), 110);
  hang.style.setProperty("--heading", `${heading}px`);
  hang.style.setProperty("--caption", `${Math.min(Math.max(13, 12 / scale), 20)}px`);
  // From far away, leave out headings with no room. The index still lists them.
  for (const place of wall.sections) {
    const fits = place.title.length * heading * 0.52 <= place.headingWidth;
    place.heading.style.visibility = fits || heading === HEADING_SIZE ? "" : "hidden";
  }
  hang.classList.toggle("far", scale < CAPTIONS_FROM);
  scheduleImages();
}

let animation = 0;

function stopMoving() {
  cancelAnimationFrame(animation);
}

function flyTo(target, animate = true) {
  stopMoving();
  wall.chosen = null; // showSection sets it again
  const end = clampView(target);
  if (!animate || matchMedia("(prefers-reduced-motion: reduce)").matches) return setView(end);

  // Hold the window's centre on a straight line across the wall as the scale changes.
  const start = { ...wall.view };
  const middle = [wallElement.clientWidth / 2, wallElement.clientHeight / 2];
  const centre = ({ x, y, scale }) => [(middle[0] - x) / scale, (middle[1] - y) / scale];
  const [from, to] = [centre(start), centre(end)];
  const began = performance.now();
  const step = (time) => {
    const progress = Math.min(Math.max((time - began) / 450, 0), 1);
    if (progress === 1) return setView(end);
    const eased = 1 - (1 - progress) ** 3;
    const scale = start.scale * (end.scale / start.scale) ** eased;
    const [cx, cy] = from.map((value, i) => value + (to[i] - value) * eased);
    setView({ scale, x: middle[0] - cx * scale, y: middle[1] - cy * scale });
    animation = requestAnimationFrame(step);
  };
  animation = requestAnimationFrame(step);
}

function showWholeWall(animate = true) {
  flyTo({ x: 0, y: 0, scale: 0 }, animate);
}

function showArea({ x, y, width, height }, closest = 1) {
  const room = [wallElement.clientWidth - 2 * MARGIN, wallElement.clientHeight - 2 * MARGIN];
  // A long section is shown from its beginning, close enough to read.
  const scale = Math.min(Math.max(Math.min(room[0] / width, room[1] / height), 0.62), closest);
  const start = (offset, length, space) =>
    length * scale < space ? MARGIN + (space - length * scale) / 2 - offset * scale : MARGIN - offset * scale;
  flyTo({ scale, x: start(x, width, room[0]), y: start(y, height, room[1]) });
}

function showSection(title) {
  const place = wall.sections.find((candidate) => candidate.title === title);
  if (!place) return;
  showArea(place);
  wall.chosen = title;
  wall.onSection(title);
}

function zoomBy(factor, px = wallElement.clientWidth / 2, py = wallElement.clientHeight / 2, animate = false) {
  const { x, y, scale } = wall.view;
  const next = Math.min(Math.max(scale * factor, fitScale(wall.size)), CLOSEST);
  const ratio = next / scale;
  flyTo({ scale: next, x: px - (px - x) * ratio, y: py - (py - y) * ratio }, animate);
}

function bringIntoView(picture) {
  const { x, y, scale } = wall.view;
  const left = picture.x * scale + x;
  const top = picture.y * scale + y;
  const inside =
    left >= 0 &&
    top >= 0 &&
    left + picture.space * scale <= wallElement.clientWidth &&
    top + (picture.height + CAPTION_HEIGHT) * scale <= wallElement.clientHeight;
  if (inside && scale >= CAPTIONS_FROM) return;
  showArea({ x: picture.x, y: picture.y, width: picture.space, height: picture.height + CAPTION_HEIGHT }, Math.max(scale, 0.8));
}

// --- Images: loaded as they come into view, and sharper ones close up

let imageTimer = 0;

function scheduleImages() {
  clearTimeout(imageTimer);
  imageTimer = setTimeout(updateImages, 120);
}

function updateImages() {
  const { x, y, scale } = wall.view;
  const [width, height] = [wallElement.clientWidth, wallElement.clientHeight];
  const close = [];
  for (const picture of wall.pictures) {
    const left = picture.x * scale + x;
    const top = picture.y * scale + y;
    const right = left + picture.width * scale;
    const bottom = top + picture.height * scale;
    const visible = right > -width * 0.25 && left < width * 1.25 && bottom > -height * 0.25 && top < height * 1.25;
    if (visible && !picture.img) {
      picture.img = museumImage(picture.work, picture.work.image_url);
      picture.img.alt = ""; // the button already carries the title
      picture.frame.append(picture.img);
    }
    const pixels = picture.width * scale * devicePixelRatio;
    if (visible && picture.work.image_large_url && pixels > (picture.work.image_width || 600) * 1.05) {
      close.push({ picture, distance: Math.hypot((left + right - width) / 2, (top + bottom - height) / 2) });
    }
  }
  close.sort((a, b) => a.distance - b.distance);
  const sharpen = new Set(close.slice(0, LARGE_IMAGES).map(({ picture }) => picture));
  for (const picture of wall.pictures) {
    if (sharpen.has(picture) && !picture.large) {
      picture.large = true;
      loadLarge(picture);
    } else if (!sharpen.has(picture) && picture.large) {
      picture.large = false;
      if (picture.img) picture.img.src = imageAddress(picture.work, picture.work.image_url);
    }
  }
  reportSection();
}

// Swap the sharp image in only once it has arrived, so the picture never goes blank.
function loadLarge(picture) {
  const large = new Image();
  large.src = imageAddress(picture.work, picture.work.image_large_url);
  large.decode().then(
    () => {
      if (picture.large && picture.img) picture.img.src = large.src;
    },
    () => {}, // the normal image stays
  );
}

function reportSection() {
  if (wall.chosen) return wall.onSection(wall.chosen);
  const { x, y, scale } = wall.view;
  const point = [(wallElement.clientWidth / 2 - x) / scale, (wallElement.clientHeight / 2 - y) / scale];
  const here = wall.sections.find(
    (place) =>
      point[0] >= place.x - GAP && point[0] <= place.x + place.width + GAP && point[1] >= place.y && point[1] < place.y + place.height,
  );
  wall.onSection(wall.whole && wall.sections.length > 1 ? null : (here?.title ?? null));
}

// --- Mouse, touch and keyboard

const pointers = new Map();
let drag = null;

wallElement.addEventListener("pointerdown", (event) => {
  if (event.button !== 0 || event.target.closest("#zoom")) return;
  stopMoving();
  pointers.set(event.pointerId, [event.clientX, event.clientY]);
  drag = { moved: pointers.size > 1 };
});

window.addEventListener("pointermove", (event) => {
  const before = pointers.get(event.pointerId);
  if (!before) return;
  const now = [event.clientX, event.clientY];
  const other = [...pointers].find(([id]) => id !== event.pointerId)?.[1];
  if (!drag.moved && Math.hypot(now[0] - before[0], now[1] - before[1]) < DRAG_STARTS) return;
  if (!drag.moved) {
    drag.moved = true;
    wall.chosen = null;
    wallElement.classList.add("dragging");
  }
  pointers.set(event.pointerId, now);
  const { x, y, scale } = wall.view;
  setView({ scale, x: x + (now[0] - before[0]) / pointers.size, y: y + (now[1] - before[1]) / pointers.size });
  if (other) {
    const spread = (point) => Math.hypot(point[0] - other[0], point[1] - other[1]);
    const box = wallElement.getBoundingClientRect();
    zoomBy(
      spread(now) / Math.max(spread(before), 1),
      (now[0] + other[0]) / 2 - box.left,
      (now[1] + other[1]) / 2 - box.top,
    );
  }
});

for (const type of ["pointerup", "pointercancel"]) {
  window.addEventListener(type, (event) => {
    if (pointers.delete(event.pointerId) && !pointers.size) wallElement.classList.remove("dragging");
  });
}

// Letting go of a drag over a picture must not open it.
wallElement.addEventListener(
  "click",
  (event) => {
    if (drag?.moved && event.detail) {
      event.stopPropagation();
      event.preventDefault();
    }
    drag = null;
  },
  true,
);

wallElement.addEventListener(
  "wheel",
  (event) => {
    event.preventDefault();
    const box = wallElement.getBoundingClientRect();
    const pixels = event.deltaMode === 1 ? event.deltaY * 33 : event.deltaY;
    const speed = event.ctrlKey ? 0.01 : 0.0018; // a touchpad pinch arrives as small ctrl+wheel steps
    zoomBy(Math.exp(-pixels * speed), event.clientX - box.left, event.clientY - box.top);
  },
  { passive: false },
);

window.addEventListener("keydown", (event) => {
  if (document.querySelector("dialog[open]") || event.target.matches("input") || event.ctrlKey || event.altKey || event.metaKey) return;
  const { x, y, scale } = wall.view;
  const step = 160;
  const moves = { ArrowLeft: [step, 0], ArrowRight: [-step, 0], ArrowUp: [0, step], ArrowDown: [0, -step] };
  if (moves[event.key]) {
    flyTo({ scale, x: x + moves[event.key][0], y: y + moves[event.key][1] }, false);
  } else if (event.key === "+" || event.key === "=") {
    zoomBy(1.4, undefined, undefined, true);
  } else if (event.key === "-") {
    zoomBy(1 / 1.4, undefined, undefined, true);
  } else if (event.key === "0") {
    showWholeWall();
  } else {
    return;
  }
  event.preventDefault();
});

document.getElementById("zoom-in").addEventListener("click", () => zoomBy(1.6, undefined, undefined, true));
document.getElementById("zoom-out").addEventListener("click", () => zoomBy(1 / 1.6, undefined, undefined, true));
document.getElementById("zoom-all").addEventListener("click", () => showWholeWall());
