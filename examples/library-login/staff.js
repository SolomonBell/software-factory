// The sign-in and the returns. The server decides who may do what: this file only hides
// what wouldn't work anyway. Everything goes into the page as text, never as HTML.

const LONGEST_WAIT = 10_000; // Milliseconds.
const GONE =
  "The server doesn't answer. Look if its window is still open, and start it again if not.";

const part = document.getElementById("staff");
const status = part.querySelector("[role=status]");
const again = part.querySelector(".again");
const form = part.querySelector("form");
const inside = part.querySelector(".inside");
const list = part.querySelector("ul");
const lateForm = document.querySelector("#late form");
let busy = false; // One thing at a time, so that a double click returns a book once.

// The status 0 means that there was no proper answer.
async function ask(address, content) {
  const change = content && {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(content),
  };
  try {
    const signal = AbortSignal.timeout(LONGEST_WAIT);
    const response = await fetch(address, { ...change, signal });
    const answer = await response.json();
    return { code: response.status, answer, error: answer.error };
  } catch {
    return { code: 0, error: GONE };
  }
}

// Runs one task, and ignores clicks until it is done.
function alone(task) {
  return async (event) => {
    event?.preventDefault();
    if (busy) return;
    busy = true;
    try {
      await task(event);
    } finally {
      busy = false;
    }
  };
}

function say(sentence) {
  status.textContent = sentence;
  again.hidden = true;
}

// For a moment when the button that was pressed goes away, or when something went wrong
// further up than a person looks. The next Tab then goes on from here.
function sayHere(sentence) {
  say(sentence);
  status.focus();
}

function showForm() {
  list.replaceChildren();
  inside.hidden = true;
  form.hidden = false;
}

function ended() {
  showForm();
  sayHere("Your sign-in has ended. Please sign in again.");
}

function count(loans) {
  if (!loans.length) return "No book is on loan.";
  return loans.length === 1 ? "1 book is on loan." : `${loans.length} books are on loan.`;
}

function entry(loan) {
  const item = document.createElement("li");
  const text = document.createElement("div");
  const title = document.createElement("p");
  title.className = "title";
  title.textContent = loan.title;
  const copy = document.createElement("p");
  copy.className = "quiet";
  const due = document.createElement("time"); // An element, so that no line ends in it.
  due.textContent = loan.due;
  copy.append(`Copy ${loan.copy}, due `, due);
  text.append(title, copy);
  const button = document.createElement("button");
  button.type = "button";
  button.textContent = "Return";
  button.setAttribute("aria-label", `Return ${loan.title}, copy ${loan.copy}`);
  button.addEventListener("click", alone(() => giveBack(loan, item)));
  item.append(text, button);
  return item;
}

// Gives back if the list is there. The words come first in the status line.
async function loadLoans(words = "") {
  const { code, answer, error } = await ask("/api/loans");
  if (code === 401) {
    ended();
  } else if (code === 200) {
    list.replaceChildren(...answer.loans.map(entry));
    say(`${words} ${count(answer.loans)}`.trim());
  } else {
    sayHere(`${words} ${error}`.trim());
    again.hidden = false;
  }
  return code === 200;
}

async function showInside(name, words) {
  part.querySelector("bdi").textContent = name;
  form.hidden = true;
  inside.hidden = false;
  return loadLoans(words);
}

async function start() {
  const { code, answer, error } = await ask("/api/me");
  if (code !== 200) {
    say(error);
    again.hidden = false;
  } else if (answer.name === null) {
    showForm();
    say("Sign in to return a book.");
  } else {
    await showInside(answer.name);
  }
}

async function signIn() {
  const { name, password } = Object.fromEntries(new FormData(form));
  say("Checking…");
  const { code, answer, error } = await ask("/api/sign-in", { name, password });
  form.elements.password.value = "";
  if (code !== 200) {
    sayHere(error);
  } else if (await showInside(answer.name, "You are signed in.")) {
    status.focus();
  }
}

async function signOut() {
  const { code, error } = await ask("/api/sign-out", {});
  if (code !== 200) return sayHere(error);
  form.reset();
  showForm();
  sayHere("You are signed out.");
}

async function giveBack(loan, item) {
  const { code, error } = await ask("/api/return", { loan: loan.loan });
  if (code === 401) return ended();
  const gone = code === 200 || code === 404 || code === 409;
  if (!gone) return sayHere(error);
  const place = [...list.children].indexOf(item);
  // Before the button goes away. Whoever is somewhere else already stays there.
  const waiting =
    item.contains(document.activeElement) || document.activeElement === document.body;
  item.remove();
  const words = code === 200 ? `“${loan.title}”, copy ${loan.copy}, is returned.` : error;
  if ((await loadLoans(words)) && waiting) {
    const buttons = list.querySelectorAll("button");
    (buttons[place] ?? buttons[place - 1] ?? status).focus();
  }
  // Both lists should agree. A day that is only half typed stays as it is.
  if (lateForm.checkValidity()) lateForm.requestSubmit();
}

form.addEventListener("submit", alone(signIn));
part.querySelector(".out").addEventListener("click", alone(signOut));
again.addEventListener("click", alone(async () => {
  status.focus(); // The button goes away, and the focus would be lost.
  await start();
}));
alone(start)();
