  const originalText = new WeakMap(), originalAttrs = new WeakMap();
  let language = "en", scheduled = false;
  const excluded = "#log .say,#log .you,#log .step,code,pre,.math,.file-name,.commit-row,"
    + ".palette-option,.terminal-screen,.d-body,.diagnostic,.model-status,#next-question-text,.raw,"
    + ".queue-preview,.queue-body,#side .row .name,#side .proj-head .name,.project-list button:not(.loose) .project-text";
  const serviceDetail = ".wb-error,.term-status,.preview-problem,.rewind-error-detail";
  const serviceBanner = "#notice,.toast,.preview-error,dialog.settings .pane > .lede";
  const translateBanner = (source) => translateService(source) || translate(source);
  const roots = "#side,#head,#drawer,dialog,.pop,#findbar,#dock,#toasts,.termdock,#log .welcome,"
    + "#log details.work > summary,#log .turn > summary,#log .retry-status,#log .transport-warning,"
    + "#log .foot,#log .ctx,#log .tag,#log .chip";
  const attrNames = ["placeholder", "aria-label", "title"];
  const attrSelector = attrNames.map((key) => `[${key}]`).join(",");
  function localize(now, old, translator = translate) {
    if (now === null || now === "") return undefined;
    if (old && (now === old.source || now === old.translated)) return old;
    const translated = translator(now);
    if (translated) return { source: now, translated: now.replace(now.trim(), () => translated) };
  }
  function update() {
    scheduled = false;
    const chinese = language === "zh";
    for (const root of document.querySelectorAll(roots)) {
      const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
      while (walker.nextNode()) {
        const node = walker.currentNode;
        if (node.parentElement?.closest(`${excluded},textarea,#title`)) continue;
        const translator = node.parentElement?.closest(serviceDetail) ? translateService
          : node.parentElement?.closest(serviceBanner) ? translateBanner : translate;
        const pair = localize(node.nodeValue, originalText.get(node), translator);
        if (!pair) { originalText.delete(node); continue; }
        if (!chinese && !originalText.has(node)) continue;
        originalText.set(node, pair);
        const value = chinese ? pair.translated : pair.source;
        if (node.nodeValue !== value) node.nodeValue = value;
      }
      for (const node of [root, ...root.querySelectorAll(attrSelector)]) {
        if (node.closest(`${excluded},${serviceDetail}`)) continue;
        const attrs = originalAttrs.get(node) || {};
        for (const key of attrNames) {
          const now = node.getAttribute(key), pair = localize(now, attrs[key]);
          if (!pair) { delete attrs[key]; continue; }
          if (!chinese && !attrs[key]) continue;
          attrs[key] = pair;
          const value = chinese ? pair.translated : pair.source;
          if (now !== value) node.setAttribute(key, value);
        }
        if (Object.keys(attrs).length) originalAttrs.set(node, attrs);
      }
    }
  }
  const observer = new MutationObserver(() => {
    if (!scheduled && language === "zh") { scheduled = true; requestAnimationFrame(update); }
  });
  observer.observe(document.body, { childList: true, subtree: true, characterData: true,
    attributes: true, attributeFilter: attrNames });
  window.freehandLanguage = (value) => {
    language = value;
    document.documentElement.lang = value === "zh" ? "zh-CN" : "en";
    update();
  };
})();
