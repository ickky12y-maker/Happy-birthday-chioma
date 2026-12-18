(() => {
  const content = document.getElementById('persistentPageContent');
  const pageSelector = '.waiting-room, .unlock-page, .birthday-page, .public-page';
  if (!content) return;

  let navigationQueue = Promise.resolve();

  function isExperiencePage(container) {
    return Boolean(container?.querySelector(pageSelector));
  }

  function updatePageStyles(nextDocument) {
    document.head.querySelectorAll('link[data-page-style]').forEach(link => link.remove());
    nextDocument.head.querySelectorAll('link[data-page-style]').forEach(link => {
      document.head.appendChild(link.cloneNode(true));
    });

    document.head.querySelectorAll('meta[name="robots"], meta[name="description"], meta[property^="og:"]')
      .forEach(meta => meta.remove());
    nextDocument.head.querySelectorAll('meta[name="robots"], meta[name="description"], meta[property^="og:"]')
      .forEach(meta => document.head.appendChild(meta.cloneNode(true)));
  }

  async function loadPageScripts(nextDocument) {
    const currentScripts = document.getElementById('persistentPageScripts');
    const nextScripts = nextDocument.getElementById('persistentPageScripts');
    if (!currentScripts || !nextScripts) return;

    currentScripts.replaceChildren();
    for (const original of nextScripts.querySelectorAll('script')) {
      const script = document.createElement('script');
      for (const attribute of original.attributes) {
        script.setAttribute(attribute.name, attribute.value);
      }
      if (original.src) {
        script.async = false;
        await new Promise((resolve, reject) => {
          script.addEventListener('load', resolve, {once: true});
          script.addEventListener('error', () => reject(new Error(`Page script failed to load: ${script.src}`)), {once: true});
          currentScripts.appendChild(script);
        });
      } else {
        script.textContent = original.textContent;
        currentScripts.appendChild(script);
      }
    }
  }

  async function performNavigation(url, options) {
    const request = {
      method: options.method || 'GET',
      credentials: 'same-origin',
      headers: {'X-Requested-With': 'XMLHttpRequest'}
    };
    if (options.body) request.body = options.body;

    const response = await fetch(url, request);
    const html = await response.text();
    const nextDocument = new DOMParser().parseFromString(html, 'text/html');
    const nextContent = nextDocument.getElementById('persistentPageContent');
    if (!nextContent || !response.headers.get('content-type')?.includes('text/html')) {
      throw new Error(`This page cannot be navigated without reloading (${response.status}).`);
    }

    window.dispatchEvent(new Event('site:before-page-change'));
    updatePageStyles(nextDocument);
    content.innerHTML = nextContent.innerHTML;
    document.title = nextDocument.title;
    if (options.pushHistory !== false) {
      window.history.pushState({musicNavigation: true}, '', response.url || url);
    } else if (response.url && response.url !== window.location.href) {
      window.history.replaceState({musicNavigation: true}, '', response.url);
    }
    await loadPageScripts(nextDocument);
    window.scrollTo(0, 0);
  }

  function navigate(url, options = {}) {
    const pending = navigationQueue.then(() => performNavigation(url, options));
    navigationQueue = pending.catch(() => {});
    return pending;
  }

  document.addEventListener('click', event => {
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const clickedElement = event.target instanceof Element ? event.target : event.target.parentElement;
    const link = clickedElement?.closest('a[href]');
    if (!link || !content.contains(link) || link.target || link.hasAttribute('download')) return;

    const url = new URL(link.href, window.location.href);
    if (url.origin !== window.location.origin || url.hash && url.pathname === window.location.pathname ||
        /\.pdf$/i.test(url.pathname) || !isExperiencePage(content)) return;

    event.preventDefault();
    event.stopImmediatePropagation();
    const navigateToLink = async () => {
      if (link.hasAttribute('data-save-progress')) {
        const page = content.querySelector('.birthday-page');
        const nextStage = Number(link.dataset.nextStage || page?.dataset.stage || 1);
        const completed = (page?.dataset.completed || '').split(',').filter(Boolean).map(Number);
        if (!completed.includes(nextStage)) completed.push(nextStage);
        try {
          const progressResponse = await fetch(`/${page.dataset.slug}/progress`, {
            method: 'POST',
            credentials: 'same-origin',
            headers: {
              'Content-Type': 'application/json',
              'X-CSRFToken': document.querySelector('meta[name="csrf-token"]')?.content || ''
            },
            body: JSON.stringify({stage: nextStage, completed})
          });
          if (!progressResponse.ok) console.error(`Birthday progress could not be saved (${progressResponse.status}).`);
        } catch (error) {
          console.error('Birthday progress could not be saved.', error);
        }
      }

      try {
        await navigate(url.href);
      } catch (error) {
        console.error('In-page navigation failed; loading the requested page normally.', error);
        window.location.assign(url.href);
      }
    };
    navigateToLink();
  }, true);

  document.addEventListener('submit', event => {
    const form = event.target;
    if (!(form instanceof HTMLFormElement) || !content.contains(form) ||
        form.method.toLowerCase() !== 'post' || !isExperiencePage(content)) return;
    if (form.target && form.target !== '_self') return;

    event.preventDefault();
    event.stopImmediatePropagation();
    const submitter = event.submitter;
    const body = submitter ? new FormData(form, submitter) : new FormData(form);
    navigate(form.action || window.location.href, {method: 'POST', body})
      .catch(error => {
        console.error('In-page form submission failed.', error);
        const notice = document.createElement('p');
        notice.setAttribute('role', 'alert');
        notice.textContent = 'The page could not be updated. Please try submitting again.';
        content.prepend(notice);
      });
  }, true);

  window.addEventListener('popstate', () => {
    if (!isExperiencePage(content)) return;
    navigate(window.location.href, {pushHistory: false})
      .catch(error => {
        console.error('In-page history navigation failed; reloading the current page.', error);
        window.location.reload();
      });
  });
})();
