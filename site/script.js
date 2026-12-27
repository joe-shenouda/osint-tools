(function () {
  "use strict";

  var data = window.OSINT_CATALOGUE || { total: 0, masters: [], categories: [] };
  var tools = [];
  data.categories.forEach(function (cat) {
    (cat.tools || []).forEach(function (tool) {
      tools.push({
        name: tool.name || "",
        url: tool.url || "#",
        desc: tool.desc || "",
        host: tool.host || "",
        category: cat.name,
        master: cat.master || "",
        haystack: [tool.name, tool.desc, tool.host, tool.url, cat.name, cat.master || ""].join(" ").toLowerCase()
      });
    });
  });

  // Master domains (the 13 numbered groups of the README Index).
  var masters = [];
  (data.masters || []).forEach(function (m) {
    if (m && m.name) masters.push({ name: m.name, count: m.count || 0 });
  });
  if (masters.length === 0) {
    var seenMasters = {};
    data.categories.forEach(function (cat) {
      if (cat.master && !seenMasters[cat.master]) {
        seenMasters[cat.master] = true;
        masters.push({ name: cat.master, count: 0 });
      }
    });
  }
  var masterCounts = {};
  data.categories.forEach(function (cat) {
    masterCounts[cat.master] = (masterCounts[cat.master] || 0) + cat.tools.length;
  });

  var form = document.getElementById("search-form");
  var searchInput = document.getElementById("search");
  var suggestionsEl = document.getElementById("suggestions");
  var domainSelect = document.getElementById("domain");
  var categorySelect = document.getElementById("category");
  var clearButton = document.getElementById("clear");
  var resultsEl = document.getElementById("results");
  var countEl = document.getElementById("result-count");
  var statsEl = document.getElementById("stats");
  var loadMoreBtn = document.getElementById("load-more");
  var alphaNav = document.getElementById("alpha-jump");
  var themeButton = document.getElementById("theme-toggle");
  var announceEl = document.getElementById("a11y-announce");

  function announce(msg) {
    if (!announceEl) return;
    announceEl.textContent = "";
    setTimeout(function () {
      announceEl.textContent = msg;
    }, 10);
  }

  var PAGE_SIZE = 60;
  var state = { query: "", domain: "", category: "", letter: "", limit: PAGE_SIZE };
  var filtered = tools;

  statsEl.textContent = tools.length + " tools across " + data.categories.length + " sections in " + masters.length + " domains";

  // ---------- theme toggle ----------
  function currentTheme() {
    return document.documentElement.dataset.theme === "light" ? "light" : "dark";
  }
  function applyTheme(theme, persist) {
    document.documentElement.dataset.theme = theme;
    if (persist) {
      try { localStorage.setItem("osint-theme", theme); } catch (e) { /* storage unavailable */ }
      announce("Switched to " + theme + " mode");
    }
    if (themeButton) {
      themeButton.textContent = theme === "light" ? "Dark mode" : "Light mode";
      themeButton.setAttribute("aria-pressed", theme === "light" ? "true" : "false");
    }
  }
  applyTheme(currentTheme(), false);
  if (themeButton) {
    themeButton.addEventListener("click", function () {
      applyTheme(currentTheme() === "light" ? "dark" : "light", true);
    });
  }

  // ---------- domain and category selects ----------
  masters.forEach(function (m) {
    var option = document.createElement("option");
    option.value = m.name;
    option.textContent = m.name + " (" + (masterCounts[m.name] || m.count || 0) + ")";
    domainSelect.appendChild(option);
  });

  function fillCategories(domain) {
    var previous = categorySelect.value;
    categorySelect.textContent = "";
    var all = document.createElement("option");
    all.value = "";
    all.textContent = "All categories";
    categorySelect.appendChild(all);
    var stillExists = false;
    data.categories.forEach(function (cat) {
      if (domain && cat.master !== domain) return;
      var option = document.createElement("option");
      option.value = cat.name;
      option.textContent = cat.name + " (" + cat.tools.length + ")";
      categorySelect.appendChild(option);
      if (cat.name === previous) stillExists = true;
    });
    categorySelect.value = stillExists ? previous : "";
  }
  fillCategories("");

  // ---------- A-Z jump ----------
  var letterCounts = {};
  tools.forEach(function (tool) {
    var ch = (tool.name.trim()[0] || "#").toUpperCase();
    if (!/[A-Z]/.test(ch)) ch = "#";
    letterCounts[ch] = (letterCounts[ch] || 0) + 1;
  });
  var letters = ["#"].concat("ABCDEFGHIJKLMNOPQRSTUVWXYZ".split(""));
  letters.forEach(function (ch) {
    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = "alpha-btn";
    btn.textContent = ch;
    btn.dataset.letter = ch;
    btn.setAttribute("aria-pressed", "false");
    var n = letterCounts[ch] || 0;
    btn.title = n + (n === 1 ? " tool" : " tools") + " starting with " + ch;
    if (n === 0) {
      btn.disabled = true;
    } else {
      btn.addEventListener("click", function () {
        state.letter = state.letter === ch ? "" : ch;
        applyFilters(true);
        announce(state.letter ? "Filtered by letter " + state.letter : "Letter filter cleared");
      });
    }
    alphaNav.appendChild(btn);
  });
  alphaNav.hidden = false;

  // ---------- search suggestions ----------
  var suggestionIndex = [];
  var seenNames = {};
  tools.forEach(function (tool) {
    var key = tool.name.toLowerCase();
    if (!seenNames[key]) {
      seenNames[key] = true;
      suggestionIndex.push({ name: tool.name, category: tool.category });
    }
  });

  function setActiveSuggestion(btn) {
    var opts = suggestionsEl.querySelectorAll('[role="option"]');
    opts.forEach(function (o) {
      o.setAttribute("aria-selected", o === btn ? "true" : "false");
    });
    searchInput.setAttribute("aria-activedescendant", btn ? btn.id : "");
  }

  function hideSuggestions() {
    suggestionsEl.hidden = true;
    suggestionsEl.textContent = "";
    searchInput.setAttribute("aria-expanded", "false");
    searchInput.setAttribute("aria-activedescendant", "");
  }

  function applySuggestion(name) {
    searchInput.value = name;
    hideSuggestions();
    applyFilters(true);
    searchInput.focus();
  }

  function renderSuggestions() {
    var q = searchInput.value.trim().toLowerCase();
    if (!q) {
      hideSuggestions();
      return;
    }
    var matches = [];
    for (var i = 0; i < suggestionIndex.length && matches.length < 8; i++) {
      var item = suggestionIndex[i];
      if (item.name.toLowerCase().indexOf(q) !== -1 || item.category.toLowerCase().indexOf(q) !== -1) {
        if (item.name.toLowerCase() !== q) matches.push(item);
      }
    }
    suggestionsEl.textContent = "";
    if (matches.length === 0) {
      hideSuggestions();
      return;
    }
    matches.forEach(function (item, idx) {
      var btn = document.createElement("button");
      btn.type = "button";
      btn.id = "suggestion-" + idx;
      btn.className = "suggestion";
      btn.setAttribute("role", "option");
      btn.setAttribute("aria-selected", "false");
      var name = document.createElement("span");
      name.className = "suggestion-name";
      name.textContent = item.name;
      var cat = document.createElement("span");
      cat.className = "suggestion-cat";
      cat.textContent = item.category;
      btn.appendChild(name);
      btn.appendChild(cat);
      btn.addEventListener("focus", function () {
        setActiveSuggestion(btn);
      });
      btn.addEventListener("mousedown", function (event) {
        event.preventDefault();
        applySuggestion(item.name);
      });
      btn.addEventListener("keydown", function (event) {
        if (event.key === "ArrowDown") {
          event.preventDefault();
          if (btn.nextElementSibling) btn.nextElementSibling.focus();
        } else if (event.key === "ArrowUp") {
          event.preventDefault();
          if (btn.previousElementSibling) btn.previousElementSibling.focus();
          else {
            setActiveSuggestion(null);
            searchInput.focus();
          }
        } else if (event.key === "Home") {
          event.preventDefault();
          if (suggestionsEl.firstElementChild) suggestionsEl.firstElementChild.focus();
        } else if (event.key === "End") {
          event.preventDefault();
          if (suggestionsEl.lastElementChild) suggestionsEl.lastElementChild.focus();
        } else if (event.key === "Escape") {
          hideSuggestions();
          searchInput.focus();
        } else if (event.key === "Enter") {
          event.preventDefault();
          applySuggestion(item.name);
        }
      });
      suggestionsEl.appendChild(btn);
    });
    suggestionsEl.hidden = false;
    searchInput.setAttribute("aria-expanded", "true");
    searchInput.setAttribute("aria-activedescendant", "");
  }

  // ---------- filtering and rendering ----------
  function matches(tool) {
    if (state.domain && tool.master !== state.domain) return false;
    if (state.category && tool.category !== state.category) return false;
    if (state.letter) {
      var ch = (tool.name.trim()[0] || "#").toUpperCase();
      if (!/[A-Z]/.test(ch)) ch = "#";
      if (ch !== state.letter) return false;
    }
    if (!state.query) return true;
    var terms = state.query.split(/\s+/).filter(Boolean);
    return terms.every(function (term) {
      return tool.haystack.indexOf(term) !== -1;
    });
  }

  function createCard(tool) {
    var card = document.createElement("article");
    card.className = "card";
    var title = document.createElement("h2");
    title.className = "card-title";
    var link = document.createElement("a");
    link.href = tool.url;
    link.textContent = tool.name;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    title.appendChild(link);
    card.appendChild(title);
    if (tool.desc) {
      var desc = document.createElement("p");
      desc.className = "card-desc";
      desc.textContent = tool.desc;
      card.appendChild(desc);
    }
    var meta = document.createElement("p");
    meta.className = "card-meta";
    var badge = document.createElement("span");
    badge.className = "badge";
    badge.textContent = tool.category;
    if (tool.master) badge.title = tool.master;
    meta.appendChild(badge);
    if (tool.host) {
      var host = document.createElement("span");
      host.className = "host";
      host.textContent = tool.host;
      meta.appendChild(host);
    }
    card.appendChild(meta);
    return card;
  }

  function render() {
    var shown = filtered.slice(0, state.limit);
    var fragment = document.createDocumentFragment();
    shown.forEach(function (tool) {
      fragment.appendChild(createCard(tool));
    });
    resultsEl.textContent = "";
    if (filtered.length === 0) {
      var empty = document.createElement("div");
      empty.className = "empty";
      var heading = document.createElement("p");
      heading.className = "empty-title";
      heading.textContent = "No tools match your search.";
      var hint = document.createElement("p");
      hint.textContent = "Try a broader keyword, another letter, another domain or All categories.";
      empty.appendChild(heading);
      empty.appendChild(hint);
      resultsEl.appendChild(empty);
      countEl.textContent = "No tools found";
    } else {
      resultsEl.appendChild(fragment);
      countEl.textContent = "Showing " + shown.length + " of " + filtered.length + " tools";
    }
    loadMoreBtn.hidden = state.limit >= filtered.length;
    loadMoreBtn.textContent = "Load more (" + Math.max(0, filtered.length - state.limit) + " remaining)";
    var buttons = alphaNav.querySelectorAll(".alpha-btn");
    buttons.forEach(function (b) {
      b.setAttribute("aria-pressed", b.dataset.letter === state.letter ? "true" : "false");
    });
  }

  function applyFilters(resetLimit) {
    state.query = searchInput.value.trim().toLowerCase();
    state.domain = domainSelect.value;
    state.category = categorySelect.value;
    if (resetLimit) state.limit = PAGE_SIZE;
    filtered = tools.filter(matches);
    render();
  }

  form.addEventListener("submit", function (event) {
    event.preventDefault();
    hideSuggestions();
    applyFilters(true);
  });
  searchInput.addEventListener("input", function () {
    renderSuggestions();
    applyFilters(true);
  });
  searchInput.addEventListener("keydown", function (event) {
    if (event.key === "ArrowDown" && !suggestionsEl.hidden && suggestionsEl.firstElementChild) {
      event.preventDefault();
      suggestionsEl.firstElementChild.focus();
    } else if (event.key === "Escape") {
      if (!suggestionsEl.hidden) {
        hideSuggestions();
      } else {
        searchInput.value = "";
        applyFilters(true);
      }
    }
  });
  searchInput.addEventListener("blur", function () {
    setTimeout(hideSuggestions, 120);
  });
  domainSelect.addEventListener("change", function () {
    fillCategories(domainSelect.value);
    applyFilters(true);
  });
  categorySelect.addEventListener("change", function () {
    applyFilters(true);
  });
  clearButton.addEventListener("click", function () {
    searchInput.value = "";
    domainSelect.value = "";
    fillCategories("");
    categorySelect.value = "";
    state.letter = "";
    hideSuggestions();
    applyFilters(true);
    searchInput.focus();
  });
  loadMoreBtn.addEventListener("click", function () {
    var previousCount = Math.min(state.limit, filtered.length);
    state.limit += PAGE_SIZE;
    render();
    var links = resultsEl.querySelectorAll(".card-title a");
    var target = links[previousCount] || resultsEl;
    if (target && typeof target.focus === "function") target.focus();
    var loaded = Math.min(state.limit, filtered.length) - previousCount;
    if (loaded > 0) announce("Loaded " + loaded + " more tools");
  });
  document.addEventListener("keydown", function (event) {
    var active = document.activeElement;
    var typing = active && (active.tagName === "INPUT" || active.tagName === "TEXTAREA" || active.tagName === "SELECT" || active.isContentEditable);
    if (event.key === "/" && !typing) {
      event.preventDefault();
      searchInput.focus();
      return;
    }
    if (event.key === "Escape" && !typing) {
      searchInput.value = "";
      domainSelect.value = "";
      fillCategories("");
      categorySelect.value = "";
      state.letter = "";
      applyFilters(true);
      return;
    }
    if (event.key.toLowerCase() === "t" && !typing && !event.ctrlKey && !event.metaKey && !event.altKey) {
      applyTheme(currentTheme() === "light" ? "dark" : "light", true);
      return;
    }
    if ((event.key === "ArrowDown" || event.key === "ArrowUp") && !typing) {
      var links = Array.prototype.slice.call(resultsEl.querySelectorAll(".card-title a"));
      if (links.length === 0) return;
      var idx = links.indexOf(active);
      var next;
      if (event.key === "ArrowDown") next = idx === -1 ? 0 : Math.min(links.length - 1, idx + 1);
      else next = idx === -1 ? links.length - 1 : Math.max(0, idx - 1);
      if (next !== idx || active !== links[next]) {
        event.preventDefault();
        links[next].focus();
      }
    }
  });

  applyFilters(true);
})();
