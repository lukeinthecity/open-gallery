// The page for one work, with links onward to related works and wall sections.

const entry = document.getElementById("entry");
const visited = []; // entries opened from one another, for Back

// Where a section's facts come from, and how they compared when last checked.
const CHECK_WORDING = {
  same: "Matches the live record: ",
  changed: "Updated to match the live record: ",
  absent: "Nothing given in the live record: ",
  unchecked: "Could not be re-checked: ",
};

function day(timestamp) {
  return new Date(timestamp).toLocaleDateString();
}

function section(heading, ...content) {
  return el("section", {}, el("h3", { textContent: heading }), ...content);
}

function checked(work, name) {
  const field = work.check?.fields[name];
  if (!field) return null;
  return el(
    "p",
    { className: "source" },
    CHECK_WORDING[field.status],
    link(field.source, field.url),
    `, ${day(work.check.checked_at)}`,
  );
}

function checkSummary(work) {
  if (!work.check) return paragraph("Not checked since it was imported.", "flag");
  const date = day(work.check.checked_at);
  if (work.check.error) return paragraph(`Check failed on ${date}. ${work.check.error}`, "flag");
  if (work.check.image) return paragraph(`Image problem on ${date}: ${work.check.image}.`, "flag");
  return paragraph(`Image loaded when checked, ${date}`, "source");
}

function rightsComparison(work) {
  return (work.check?.rights ?? []).map((note) =>
    paragraph(note.text, note.agrees === false ? "flag" : "source"),
  );
}

function provenance(work) {
  if (!work.provenance.length) {
    return [
      el(
        "p",
        { className: "missing" },
        "Not included in the museum's open data. ",
        link("The museum's page", work.page_url),
        " may say more.",
      ),
    ];
  }
  const items = work.provenance.map((item) =>
    el(
      "li",
      {},
      item.date ? el("span", { className: "date", textContent: item.date }) : null,
      el("span", { textContent: item.text }),
      ...item.notes.map((note) => el("small", { textContent: note })),
    ),
  );
  // Number only the museums' own lists: Wikidata's owners are in no sure order.
  const ordered = items.length > 1 && !work.provenance_source.startsWith("Wikidata");
  return [el(ordered ? "ol" : "ul", {}, ...items), paragraph(`Source: ${work.provenance_source}`, "source")];
}

function blurbCredit(work) {
  const source = work.blurb_url ? link(work.blurb_source, work.blurb_url) : work.blurb_source;
  const license = work.blurb_license_url ? link(work.blurb_license, work.blurb_license_url) : null;
  return el("p", { className: "source" }, "Text: ", source, license ? ", " : null, license);
}

// Other records of this work, which would otherwise be duplicate entries.
function alsoHeld(work) {
  if (!work.also.length) return null;
  return section(
    "Other records of this work",
    ...work.also.map((other) =>
      el(
        "p",
        {},
        link(`${other.museum}, ${other.accession_number}`, other.page_url),
        ` (${other.reason}). ${other.rights}. ${other.credit_line ?? ""}`,
      ),
    ),
  );
}

function related(work) {
  const items = work.related.filter((item) => gallery.byKey.has(item.key));
  if (!items.length) return null;
  return section(
    "Related works",
    el(
      "div",
      { className: "related" },
      ...items.map((item) => {
        const other = gallery.byKey.get(item.key);
        const card = el(
          "button",
          { type: "button" },
          el("span", { className: "thumb" }, museumImage(other, other.image_url)),
          el("strong", { textContent: other.title }),
          el("span", { textContent: item.reason }),
        );
        card.addEventListener("click", () => {
          visited.push(work);
          showEntry(other);
        });
        return card;
      }),
    ),
  );
}

// Buttons that leave the entry for its place on the wall.
function wallLinks(work) {
  const labels = [
    ["period", work.period],
    ["place", work.place],
    ["maker", work.maker],
  ];
  return el(
    "p",
    { className: "wall-links" },
    ...labels.map(([by, name]) =>
      button(name, () => {
        entry.close();
        gallery.goTo(by, name);
      }),
    ),
  );
}

function openEntry(work) {
  visited.length = 0;
  showEntry(work);
}

function showEntry(work) {
  const rights = work.rights_url ? link(work.rights, work.rights_url) : work.rights;
  const facts = [work.date_text, work.medium].filter(Boolean).join(" · ");
  const makers = work.attribution.length ? work.attribution : [makerText(work)];
  const back = visited.length
    ? button(`Back to ${visited.at(-1).title}`, () => showEntry(visited.pop()), "back")
    : null;

  entry.replaceChildren(
    el("div", { className: "picture" }, museumImage(work, work.image_large_url || work.image_url)),
    el(
      "div",
      { className: "info", tabIndex: -1 },
      el("div", { className: "entry-bar" }, back, button("Close", () => entry.close(), "close")),
      el("h2", { id: "entry-title", textContent: work.title }),
      facts ? paragraph(facts, "facts") : null,
      wallLinks(work),
      checked(work, "details"),
      section("Attribution", ...makers.map((name) => paragraph(name)), checked(work, "attribution")),
      section(
        work.blurb_about === "maker" ? "About the maker" : "About this work",
        paragraph(work.blurb, "blurb"),
        blurbCredit(work),
        checked(work, "blurb"),
      ),
      related(work),
      section("Provenance", ...provenance(work), checked(work, "provenance")),
      section(
        "Credit line",
        paragraph(work.credit_line || "Not included in the museum's open data."),
        checked(work, "credit_line"),
      ),
      section(
        "Usage and rights",
        el("p", {}, rights),
        work.rights_note ? paragraph(work.rights_note) : null,
        checked(work, "rights"),
        ...rightsComparison(work),
      ),
      alsoHeld(work),
      section(
        "Source",
        paragraph(`${work.museum}, ${work.accession_number}`),
        work.image_source ? paragraph(`Image shown here: ${work.image_source}`) : null,
        el("p", {}, link("View on the museum's website", work.page_url)),
        ...work.wiki_links.map((item) => el("p", {}, link(item.label, item.url))),
        checkSummary(work),
      ),
    ),
  );
  if (!entry.open) entry.showModal();
  entry.querySelector(".info").focus(); // so the arrow keys scroll the text
}

// A click on the dialog itself, not its contents, is a click on the backdrop.
entry.addEventListener("click", (event) => {
  if (event.target === entry) entry.close();
});
