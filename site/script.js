(function () {
  "use strict";

  var data = window.OSINT_CATALOGUE || { total: 0, categories: [] };
  var tools = [];
  data.categories.forEach(function (cat) {
    (cat.tools || []).forEach(function (tool) {
      tools.push({
        name: tool.name || "",
        url: tool.url || "#",
        desc: tool.desc || "",
        host: tool.host || "",
        category: cat.name,
        haystack: [tool.name, tool.desc, tool.host, tool.url, cat.name].join(" ").toLowerCase()
      });
    });
  });

  var form = document.getElementById("search-form");
  var searchInput = document.getElementById("search");
  var categorySelect = document.getElementById("category");
  var clearButton = document.getElementById("clear");
  var resultsEl = document.getElementById("results");
  var countEl = document.getElementById("result-count");
  var statsEl = document.getElementById("stats");
  var loadMoreBtn = document.getElementById("load-more");

  var PAGE_SIZE = 60;
  var state = { query: "", category: "", limit: PAGE_SIZE };
  var filtered = tools;

  statsEl.textContent = tools.length + " tools across " + data.categories.length + " categories";

  data.categories.forEach(function (cat) {
    var option = document.createElement("option");
    option.value = cat.name;
    option.textContent = cat.name + " (" + cat.tools.length + ")";
    categorySelect.appendChild(option);
  });

  function matches(tool) {
    if (state.category && tool.category !== state.category) {
      return false;
    }
    if (!state.query) {
      return true;
    }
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
    var fragment = document.createDocumentFragment();
    var shown = filtered.slice(0, state.limit);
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
      hint.textContent = "Try a broader keyword or choose All categories.";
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
  }

  function applyFilters(resetLimit) {
    state.query = searchInput.value.trim().toLowerCase();
    state.category = categorySelect.value;
    if (resetLimit) {
      state.limit = PAGE_SIZE;
    }
    filtered = tools.filter(matches);
    render();
  }

  form.addEventListener("submit", function (event) {
    event.preventDefault();
    applyFilters(true);
  });
  searchInput.addEventListener("input", function () {
    applyFilters(true);
  });
  categorySelect.addEventListener("change", function () {
    applyFilters(true);
  });
  clearButton.addEventListener("click", function () {
    searchInput.value = "";
    categorySelect.value = "";
    applyFilters(true);
    searchInput.focus();
  });
  loadMoreBtn.addEventListener("click", function () {
    state.limit += PAGE_SIZE;
    render();
  });
  document.addEventListener("keydown", function (event) {
    if (event.key === "/" && document.activeElement !== searchInput && !/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)) {
      event.preventDefault();
      searchInput.focus();
    }
  });

  applyFilters(true);
})();
