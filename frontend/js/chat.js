const app = document.getElementById("app");
const emptyState = document.getElementById("empty");
const messages = document.getElementById("messages");
const thread = document.getElementById("thread");
const composer = document.getElementById("composer");
const questionInput = document.getElementById("question");
const sendButton = document.getElementById("send");
const crumb = document.getElementById("crumb");
const recentList = document.getElementById("recent-list");
const recentEmpty = document.getElementById("recent-empty");
const searchInput = document.getElementById("search");

const recents = [];
const history = [];

function showThread() {
  emptyState.classList.add("hidden");
  messages.classList.remove("hidden");
}

function showEmpty() {
  emptyState.classList.remove("hidden");
  messages.classList.add("hidden");
  messages.replaceChildren();
  history.length = 0;
  crumb.textContent = "Policy chat / New question";
}

function scrollThread() {
  thread.scrollTop = thread.scrollHeight;
}

function addMessage(role, text, sources, isError) {
  const wrap = document.createElement("div");
  wrap.className = "message " + role + (isError ? " error" : "");

  const bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.textContent = text;
  wrap.appendChild(bubble);

  if (role === "assistant" && sources && sources.length) {
    const sourceRow = document.createElement("div");
    sourceRow.className = "sources";
    sources.forEach((source) => {
      const chip = document.createElement("span");
      chip.className = "chip";
      chip.textContent = source;
      sourceRow.appendChild(chip);
    });
    wrap.appendChild(sourceRow);
  }

  messages.appendChild(wrap);
  scrollThread();
  return wrap;
}

function renderRecents() {
  recentList.querySelectorAll(".side-item").forEach((item) => item.remove());
  recentEmpty.classList.toggle("hidden", recents.length > 0);

  recents.forEach((question) => {
    const button = document.createElement("button");
    button.className = "side-item";
    button.type = "button";
    button.dataset.question = question;
    button.textContent = question;
    button.addEventListener("click", () => ask(question));
    recentList.appendChild(button);
  });
}

function remember(question) {
  if (!recents.includes(question)) {
    recents.unshift(question);
  }
  renderRecents();
}

async function ask(question) {
  const cleaned = question.trim();
  if (!cleaned || sendButton.disabled) {
    return;
  }

  showThread();
  crumb.textContent = "Policy chat / " + cleaned;
  addMessage("user", cleaned);
  remember(cleaned);
  questionInput.value = "";
  sendButton.disabled = true;
  app.classList.remove("rail-open");

  const pending = addMessage("assistant", "Thinking...");

  try {
    const result = await sendQuestion(cleaned, history);
    pending.remove();
    addMessage("assistant", result.answer, result.refused ? [] : result.sources);
    history.push({ role: "user", content: cleaned });
    history.push({ role: "assistant", content: result.answer });
  } catch (error) {
    pending.remove();
    addMessage("assistant", "The policy service failed. Try again.", [], true);
  } finally {
    sendButton.disabled = false;
    questionInput.focus();
  }
}

function filterSidebar() {
  const query = searchInput.value.trim().toLowerCase();
  document.querySelectorAll(".side-item").forEach((item) => {
    const text = item.textContent.toLowerCase();
    item.classList.toggle("hidden", query !== "" && !text.includes(query));
  });
}

composer.addEventListener("submit", (event) => {
  event.preventDefault();
  ask(questionInput.value);
});

questionInput.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    ask(questionInput.value);
  }
});

document.getElementById("new-chat").addEventListener("click", () => {
  showEmpty();
  questionInput.focus();
});

document.getElementById("collapse-rail").addEventListener("click", () => {
  app.classList.add("rail-collapsed");
  app.classList.remove("rail-open");
});

document.getElementById("open-rail").addEventListener("click", () => {
  app.classList.remove("rail-collapsed");
  app.classList.add("rail-open");
});

document.querySelectorAll("#policy-list .side-item").forEach((item) => {
  item.addEventListener("click", () => ask(item.dataset.question));
});

searchInput.addEventListener("input", filterSidebar);
