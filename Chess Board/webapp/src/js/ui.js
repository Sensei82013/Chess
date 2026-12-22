/* Small DOM helpers: element builder, toasts, modals. */
(function () {
  const CB = globalThis.CB = globalThis.CB || {};

  function h(tag, attrs, ...kids) {
    const e = document.createElement(tag);
    if (attrs) for (const k in attrs) {
      const v = attrs[k];
      if (v == null || v === false) continue;
      if (k === 'class') e.className = v;
      else if (k === 'html') e.innerHTML = v;
      else if (k.startsWith('on') && typeof v === 'function') e.addEventListener(k.slice(2), v);
      else if (k === 'style' && typeof v === 'object') Object.assign(e.style, v);
      else e.setAttribute(k, v === true ? '' : v);
    }
    for (const k of kids.flat()) if (k != null && k !== false) e.appendChild(typeof k === 'string' || typeof k === 'number' ? document.createTextNode(String(k)) : k);
    return e;
  }
  const $ = (sel, root = document) => root.querySelector(sel);

  function toast(text, ms = 2600) {
    let box = $('#toasts');
    if (!box) { box = h('div', { id: 'toasts' }); document.body.appendChild(box); }
    const t = h('div', { class: 'toast' }, text);
    box.appendChild(t);
    setTimeout(() => t.classList.add('out'), ms);
    setTimeout(() => t.remove(), ms + 400);
  }

  function modal(title, body, buttons = [{ label: 'OK' }]) {
    return new Promise((resolve) => {
      const close = (v) => { wrap.remove(); resolve(v); };
      const wrap = h('div', { class: 'modal-wrap', onclick: (e) => { if (e.target === wrap) close(null); } },
        h('div', { class: 'modal panel' },
          h('div', { class: 'panel-title' }, title),
          typeof body === 'string' ? h('p', {}, body) : body,
          h('div', { class: 'row end' }, buttons.map((b) => h('button', { class: b.primary ? 'btn primary' : 'btn', onclick: () => close(b.value === undefined ? b.label : b.value) }, b.label)))));
      document.body.appendChild(wrap);
    });
  }

  CB.UI = { h, $, toast, modal };
})();
