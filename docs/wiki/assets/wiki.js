(function () {
  function getCollection(category) {
    return (window.DOCS_DATA && window.DOCS_DATA[category]) || [];
  }

  function getDoc(category, id) {
    return getCollection(category).find((item) => item.id === id) || null;
  }

  function escapeHtml(text) {
    return String(text)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  function badge(status) {
    return `<span class="status-badge">${escapeHtml(status || "unknown")}</span>`;
  }

  function renderTags(list) {
    return (list || []).map((tag) => `<span class="tag">${escapeHtml(tag)}</span>`).join("");
  }

  function buildCard(category, item) {
    return `
      <a class="doc-card" href="./${item.id}.html">
        <div class="doc-card-top">
          <h3>${escapeHtml(item.title)}</h3>
          ${badge(item.status)}
        </div>
        <p>${escapeHtml(item.summary || "")}</p>
        <div class="tag-list">${renderTags(item.tags)}</div>
      </a>
    `;
  }

  function renderIndex(category) {
    const root = document.querySelector("[data-role='index-page']");
    if (!root) return;
    const items = getCollection(category);
    const list = root.querySelector("[data-role='doc-list']");
    const search = root.querySelector("[data-role='search']");
    const count = root.querySelector("[data-role='count']");
    const empty = root.querySelector("[data-role='empty']");

    function applyFilter() {
      const keyword = (search.value || "").trim().toLowerCase();
      const filtered = items.filter((item) => {
        const haystack = [
          item.title,
          item.summary,
          ...(item.tags || []),
          ...(item.notes || []),
          ...((item.apis || []).flatMap((api) => [api.name, api.signature, api.summary, api.returns || "", api.example || ""])),
          ...((item.sections || []).flatMap((section) => [section.title, ...(section.body || [])])),
        ]
          .join(" ")
          .toLowerCase();
        return haystack.includes(keyword);
      });

      list.innerHTML = filtered.map((item) => buildCard(category, item)).join("");
      count.textContent = `${filtered.length} / ${items.length}`;
      empty.hidden = filtered.length !== 0;
    }

    search.addEventListener("input", applyFilter);
    applyFilter();
  }

  function renderModule(category, id) {
    const root = document.querySelector("[data-role='module-page']");
    const doc = getDoc(category, id);
    if (!root || !doc) return;
    const allDocs = getCollection(category);
    const title = root.querySelector("[data-role='title']");
    const summary = root.querySelector("[data-role='summary']");
    const status = root.querySelector("[data-role='status']");
    const tags = root.querySelector("[data-role='tags']");
    const overview = root.querySelector("[data-role='overview']");
    const api = root.querySelector("[data-role='api']");
    const examples = root.querySelector("[data-role='examples']");
    const nav = root.querySelector("[data-role='module-nav']");
    const search = root.querySelector("[data-role='module-search']");

    title.textContent = doc.title;
    summary.textContent = doc.summary || "";
    status.innerHTML = badge(doc.status);
    tags.innerHTML = renderTags(doc.tags);

    nav.innerHTML = allDocs
      .map((item) => {
        const active = item.id === id ? "module-link active" : "module-link";
        return `<a class="${active}" href="./${item.id}.html">${escapeHtml(item.title)}</a>`;
      })
      .join("");

    overview.innerHTML = (doc.notes || []).length
      ? `
        <section class="detail-section">
          <h2>模块说明</h2>
          <ul class="bullet-list">
            ${doc.notes.map((note) => `<li>${escapeHtml(note)}</li>`).join("")}
          </ul>
        </section>
      `
      : "";

    api.innerHTML = doc.apis && doc.apis.length
      ? `
        <section class="detail-section">
          <h2>核心 API</h2>
          <div class="api-grid">
            ${doc.apis
              .map(
                (item) => `
              <article class="api-card" data-searchable="${escapeHtml(
                [item.name, item.signature, item.summary, item.returns || "", item.example || ""].join(" ")
              )}">
                <div class="api-header">
                  <h3>${escapeHtml(item.name)}</h3>
                  ${item.returns ? `<span class="return-chip">${escapeHtml(item.returns)}</span>` : ""}
                </div>
                <pre><code>${escapeHtml(item.signature)}</code></pre>
                <p>${escapeHtml(item.summary || "")}</p>
                ${item.example ? `<div class="code-block"><pre><code>${escapeHtml(item.example)}</code></pre></div>` : ""}
              </article>
            `
              )
              .join("")}
          </div>
        </section>
      `
      : (doc.sections || [])
          .map(
            (section) => `
            <section class="detail-section api-card" data-searchable="${escapeHtml(
              [section.title, ...(section.body || [])].join(" ")
            )}">
              <h2>${escapeHtml(section.title)}</h2>
              <ul class="bullet-list">
                ${(section.body || []).map((line) => `<li>${escapeHtml(line)}</li>`).join("")}
              </ul>
            </section>
          `
          )
          .join("");

    examples.innerHTML = (doc.examples || []).length
      ? `
        <section class="detail-section">
          <h2>调用方式</h2>
          ${doc.examples
            .map(
              (item) => `
              <article class="example-block" data-searchable="${escapeHtml([item.name, item.code].join(" "))}">
                <h3>${escapeHtml(item.name)}</h3>
                <div class="code-block"><pre><code>${escapeHtml(item.code)}</code></pre></div>
              </article>
            `
            )
            .join("")}
        </section>
      `
      : "";

    function applyFilter() {
      const keyword = (search.value || "").trim().toLowerCase();
      root.querySelectorAll("[data-searchable]").forEach((node) => {
        const text = (node.getAttribute("data-searchable") || "").toLowerCase();
        node.style.display = !keyword || text.includes(keyword) ? "" : "none";
      });
      root.querySelectorAll(".module-link").forEach((node) => {
        const text = node.textContent.toLowerCase();
        node.style.display = !keyword || text.includes(keyword) ? "" : "none";
      });
    }

    search.addEventListener("input", applyFilter);
  }

  window.WIKI_SITE = {
    renderIndex,
    renderModule,
  };
})();
