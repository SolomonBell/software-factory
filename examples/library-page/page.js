// Asks the server for books and late copies, and shows them. Everything that comes from
// the server or from a person goes into the page as text, never as HTML.

const QUIET_TIME = 300; // Milliseconds. A shorter wait shows nothing, or it would flash.
const LONGEST_WAIT = 10_000;
const GONE =
  "The server doesn't answer. Look if its window is still open, and start it again if not.";

function count(number, one, many) {
  return `${number} ${number === 1 ? one : many}`;
}

function entry(title, ...lines) {
  const item = document.createElement("li");
  item.tabIndex = -1; // So that "Show more books" can move the focus here.
  for (const [place, text] of [title, ...lines].entries()) {
    const line = document.createElement("p");
    line.className = place ? "quiet" : "title";
    line.textContent = text;
    item.append(line);
  }
  return item;
}

// What a person typed. In an element of its own, it can't turn the text around it.
function typed(text) {
  const element = document.createElement("bdi");
  element.textContent = text;
  return element;
}

// One half of the page: a form, a sentence about the result, and a list. The name is the
// one of the half, of its address and of the list in the answer.
function makeHalf(name, { toEntry, summary }) {
  const half = document.getElementById(name);
  const form = half.querySelector("form");
  const field = form.querySelector("input");
  const status = half.querySelector("[role=status]");
  const list = half.querySelector("ul");
  const again = half.querySelector(".again");
  const more = half.querySelector(".more"); // Only the books have one.
  let newest; // Belongs to the newest request. Older ones may change nothing.
  let busy = false;
  let last; // What the newest request asked for.
  let next = null;

  function fail(sentence, canRepeat) {
    status.textContent = sentence;
    again.hidden = !canRepeat;
    if (last.after !== undefined) return; // The books that are there stay.
    list.replaceChildren();
    if (more) more.hidden = true;
  }

  function show(answer) {
    const entries = answer[name].map(toEntry);
    if (last.after === undefined) {
      list.replaceChildren(...entries);
    } else {
      // Before the button goes away. Whoever is somewhere else already stays there.
      const waiting = [more, document.body].includes(document.activeElement);
      list.append(...entries);
      if (waiting) entries[0]?.focus();
    }
    status.replaceChildren(...summary(answer, last.text, list.children.length));
    next = answer.next ?? null;
    if (more) more.hidden = next === null;
  }

  async function load(text, after) {
    newest?.abort();
    const mine = new AbortController();
    newest = mine;
    busy = true;
    last = { text, after };
    again.hidden = true;
    const slow = setTimeout(() => {
      if (mine === newest) status.textContent = "Loading…";
    }, QUIET_TIME);
    const tooSlow = setTimeout(() => mine.abort(), LONGEST_WAIT);
    const fields = new URLSearchParams({ [field.name]: text });
    if (after !== undefined) fields.set("after", after);
    let code, answer;
    try {
      const response = await fetch(`/api/${name}?${fields}`, { signal: mine.signal });
      code = response.status;
      answer = await response.json();
    } catch {
      answer = null; // No answer, too late, broken off, or not JSON.
    }
    clearTimeout(slow);
    clearTimeout(tooSlow);
    if (mine !== newest) return;
    busy = false;
    if (code === 200 && Array.isArray(answer?.[name])) show(answer);
    else if (typeof answer?.error === "string") fail(answer.error, code !== 400);
    else fail(GONE, true);
  }

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const text = field.value;
    load(text);
    // Loading the page again then shows the same.
    const fields = new URLSearchParams(location.search);
    fields.set(field.name, text);
    history.replaceState(null, "", `?${fields}`);
  });
  again.addEventListener("click", () => {
    field.focus(); // The button goes away, and the focus would be lost.
    load(last.text, last.after);
  });
  more?.addEventListener("click", () => {
    if (!busy) load(last.text, next);
  });

  field.value = new URLSearchParams(location.search).get(field.name) ?? field.defaultValue;
  if (!field.validity.valid) field.value = field.defaultValue; // Such as February 30.
  load(field.value);
}

makeHalf("books", {
  toEntry: (book) =>
    entry(
      book.title,
      book.authors.join(", ") || "Author unknown",
      count(book.copies, "copy", "copies"),
    ),
  summary: ({ found }, text, shown) =>
    found
      ? [`${found} found, ${shown} shown.`]
      : ["No book found for “", typed(text), "”. Try fewer letters."],
});

makeHalf("late", {
  toEntry: (copy) =>
    entry(
      copy.title,
      `${count(copy.days_late, "day", "days")} late`,
      `Copy ${copy.copy}, due ${copy.due}`,
    ),
  summary: ({ day, late }) => [
    late.length
      ? `${late.length} late at the end of ${day}.`
      : `No book was late at the end of ${day}.`,
  ],
});
