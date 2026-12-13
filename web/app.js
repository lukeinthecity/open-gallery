// Loads the collection and decides what hangs on the wall: how it is arranged,
// and which works match the search.

const indexElement = document.getElementById("index");
const searchInput = document.getElementById("search");
const message = document.getElementById("message");
const count = document.getElementById("count");

// Groups for works that lack the information always come last.
const UNKNOWN = ["Date not recorded", "Place not recorded", "Maker not named"];
const NOTES = {
  maker: "Filed by last name.",
  place: "Where each work was made or, if the museum doesn't say, its maker's nationality.",
};

const gallery = {
  works: [],
  byKey: new Map(),
  by: "period",
  goTo(by, name) {
    searchInput.value = "";
    setArrangement(by);
    showSection(name);
  },
};

function plain(text) {
  return text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
}

function searchText(work) {
  const parts = [
    work.title,
    makerText(work),
    work.maker,
    work.culture,
    work.place,
    work.period,
    work.date_text,
    work.medium,
    work.blurb,
    ...museumNames(work),
    work.accession_number,
  ];
  return plain(parts.filter(Boolean).join(" "));
}

function matching() {
  const terms = plain(searchInput.value).split(/\s+/).filter(Boolean);
  return gallery.works.filter((work) => terms.every((term) => work.searchText.includes(term)));
}

function middleYear(work) {
  return work.year_from === null ? Infinity : (work.year_from + (work.year_to ?? work.year_from)) / 2;
}

function byYear(a, b) {
  const [first, second] = [middleYear(a), middleYear(b)];
  return first === second ? a.title.localeCompare(b.title) : first - second;
}

// "Claude Monet" is filed under M, and "Lucas Cranach the Elder" under C.
function filingName(name) {
  const words = name.split(/ (?:the|of) /)[0].split(" ");
  return plain(`${words.at(-1)} ${name}`);
}

function bySection(a, b) {
  const unknown = UNKNOWN.includes(a.title) - UNKNOWN.includes(b.title);
  if (unknown) return unknown;
  if (gallery.by === "period") return byYear(a.works[0], b.works[0]);
  if (gallery.by === "maker") return filingName(a.title).localeCompare(filingName(b.title));
  return a.title.localeCompare(b.title);
}

function update() {
  const works = matching().sort(byYear);
  const groups = new Map();
  for (const work of works) {
    const title = work[gallery.by];
    if (!groups.has(title)) groups.set(title, []);
    groups.get(title).push(work);
  }
  const sections = [...groups].map(([title, members]) => ({ title, works: members })).sort(bySection);

  indexElement.replaceChildren(
    ...(NOTES[gallery.by] ? [paragraph(NOTES[gallery.by])] : []),
    ...sections.map((section) => {
      const item = button("", () => showSection(section.title));
      item.dataset.title = section.title;
      item.append(el("span", { textContent: section.title }), el("small", { textContent: section.works.length }));
      return item;
    }),
  );
  indexElement.scrollTop = 0;
  hangWorks(sections);

  const total = gallery.works.length;
  count.textContent = works.length === total ? `${total} works` : `${works.length} of ${total} works`;
  message.hidden = works.length > 0;
  message.textContent = total
    ? `Nothing matches “${searchInput.value.trim()}”. Try fewer or different words.`
    : "No works yet. Run import_works.py to add some.";
}

function setArrangement(by) {
  gallery.by = by;
  for (const option of document.querySelectorAll("#arrange button")) {
    option.setAttribute("aria-pressed", option.dataset.by === by);
  }
  update();
}

// Mark the section in the middle of the window in the index.
wall.onSection = (title) => {
  for (const item of indexElement.querySelectorAll("button")) {
    if (item.dataset.title !== title) {
      item.removeAttribute("aria-current");
    } else if (!item.hasAttribute("aria-current")) {
      item.setAttribute("aria-current", "true");
      item.scrollIntoView({ block: "nearest" });
    }
  }
};

document.getElementById("arrange").addEventListener("click", (event) => {
  const { by } = event.target.dataset;
  if (by) setArrangement(by);
});

for (const name of ["about", "help", "settings"]) {
  const notice = document.getElementById(name);
  document.getElementById(`open-${name}`).addEventListener("click", () => {
    notice.showModal();
    notice.querySelector(".info").focus(); // so the arrow keys scroll the text
  });
  document.getElementById(`close-${name}`).addEventListener("click", () => notice.close());
  notice.addEventListener("click", (event) => {
    if (event.target === notice) notice.close();
  });
}

// The version, and when the collection was last checked as a whole.
function describeCollection(version) {
  const checks = gallery.works.map((work) => work.check?.checked_at);
  const oldest = checks.every(Boolean) && checks.length ? checks.sort()[0] : null;
  document.getElementById("about-facts").textContent = [
    `Version ${version}`,
    `${gallery.works.length} works`,
    oldest ? `every entry checked on or after ${day(oldest)}` : "some entries not checked yet",
  ].join(" · ");
}

// A file or link dropped on the window would otherwise open in place of the gallery.
for (const type of ["dragover", "drop"]) {
  window.addEventListener(type, (event) => event.preventDefault());
}

let searchTimer = 0;
searchInput.addEventListener("input", () => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(update, 180);
});

// A resized window may suit a different arrangement of lines, but only rehang
// when the whole wall is in view: otherwise it would move what is being looked at.
let resizeTimer = 0;
new ResizeObserver(() => {
  if (!gallery.works.length) return;
  clearTimeout(resizeTimer);
  const whole = wall.whole;
  resizeTimer = setTimeout(() => (whole ? update() : setView(wall.view)), 150);
}).observe(wallElement);

// Note which images have a copy on this computer (see imageAddress in dom.js).
async function useSavedImages() {
  const saved = await window.pywebview.api.saved_images();
  for (const work of gallery.works) {
    work.saved_image_url = saved[work.image_url] ?? null;
    work.saved_image_large_url = saved[work.image_large_url] ?? null;
  }
}

async function start() {
  try {
    gallery.works = await window.pywebview.api.list_works();
    for (const work of gallery.works) {
      work.searchText = searchText(work);
      gallery.byKey.set(work.key, work);
    }
    await useSavedImages();
    update();
    describeCollection(await window.pywebview.api.version());
  } catch (error) {
    console.error(error);
    message.hidden = false;
    message.textContent = "The works could not be loaded from the database.";
  }
}

if (window.pywebview?.api?.list_works) {
  start();
} else {
  window.addEventListener("pywebviewready", start, { once: true });
}
