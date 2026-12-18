(() => {
  const intro = document.getElementById('waitingIntro');
  if (intro) {
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    let hasSeenIntro = false;
    try { hasSeenIntro = sessionStorage.getItem('waitingIntroSeen') === '1'; } catch (error) { hasSeenIntro = false; }
    if (reducedMotion || hasSeenIntro) {
      intro.remove();
    } else {
      try { sessionStorage.setItem('waitingIntroSeen', '1'); } catch (error) {}
      window.setTimeout(() => intro.classList.add('is-leaving'), 1050);
      window.setTimeout(() => intro.remove(), 1450);
    }
  }
  const intervals = [];
  const setPageInterval = (callback, delay) => {
    const timer = window.setInterval(callback, delay);
    intervals.push(timer);
    return timer;
  };
  let updateCountdown = null;
  const updateCountdownOnVisibility = () => {
    if (updateCountdown) updateCountdown();
  };

  const countdown = document.querySelector('.countdown');
  if (countdown) {
    const unlockAt = Number(countdown.dataset.unlock) * 1000;
    let reloadScheduled = false;
    updateCountdown = () => {
      const remaining = Math.max(0, unlockAt - Date.now());
      document.getElementById('days').textContent = String(Math.floor(remaining / 86400000));
      document.getElementById('hours').textContent = String(Math.floor(remaining % 86400000 / 3600000)).padStart(2, '0');
      document.getElementById('minutes').textContent = String(Math.floor(remaining % 3600000 / 60000)).padStart(2, '0');
      document.getElementById('seconds').textContent = String(Math.floor(remaining % 60000 / 1000)).padStart(2, '0');
      if (!remaining && !reloadScheduled && !document.querySelector('.admin-preview-banner')) {
        reloadScheduled = true;
        window.setTimeout(() => window.location.reload(), 800);
      }
    };
    updateCountdown();
    setPageInterval(updateCountdown, 1000);
    document.addEventListener('visibilitychange', updateCountdownOnVisibility);
  }

  const messageNode = document.getElementById('waitingMessage');
  let messages = [];
  try {
    messages = JSON.parse(messageNode?.dataset.messages || '[]')
      .filter(message => typeof message === 'string' && message.trim());
  } catch (error) {
    messages = [];
  }
  if (messageNode && messages.length > 1 && !window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    let messageIndex = 0;
    setPageInterval(() => {
      messageIndex = (messageIndex + 1) % messages.length;
      messageNode.classList.add('is-changing');
      window.setTimeout(() => {
        messageNode.textContent = messages[messageIndex];
        messageNode.classList.remove('is-changing');
      }, 260);
    }, 5500);
  }

  const featured = document.getElementById('waitingFeaturedPhoto');
  const featuredImage = document.getElementById('featuredPhotoImage');
  const fallback = document.getElementById('waitingPhotoFallback');
  if (featured && featuredImage && fallback) {
    const ids = JSON.parse(featured.dataset.photoIds || '[]');
    const photoButtons = [...document.querySelectorAll('#waitingPhotos button')];
    const failedIds = new Set();
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    let currentIndex = 0;

    const setActiveThumbnail = id => {
      photoButtons.forEach(button => {
        const selected = button.dataset.src.endsWith(`/photos/${id}`);
        if (selected) button.setAttribute('aria-current', 'true');
        else button.removeAttribute('aria-current');
      });
    };

    const showFallback = () => {
      featuredImage.hidden = true;
      fallback.hidden = false;
    };

    const loadPhoto = (startIndex, attempts = 0) => {
      if (!ids.length || attempts >= ids.length) {
        showFallback();
        return;
      }
      const index = (startIndex + attempts) % ids.length;
      const id = Number(ids[index]);
      if (failedIds.has(id)) {
        loadPhoto(startIndex, attempts + 1);
        return;
      }
      const url = `/${encodeURIComponent(featured.dataset.slug)}/photos/${id}`;
      const candidate = new Image();
      candidate.onload = () => {
        featuredImage.src = url;
        featuredImage.hidden = false;
        fallback.hidden = true;
        currentIndex = index;
        setActiveThumbnail(id);
        if (!reducedMotion && typeof featuredImage.animate === 'function') {
          featuredImage.animate(
            [{opacity: 0.35, transform: 'scale(1.015)'}, {opacity: 1, transform: 'scale(1)'}],
            {duration: 650, easing: 'ease-out'}
          );
        }
      };
      candidate.onerror = () => {
        failedIds.add(id);
        loadPhoto(startIndex, attempts + 1);
      };
      candidate.src = url;
    };

    photoButtons.forEach(button => {
      button.addEventListener('click', () => {
        const id = Number(button.dataset.src.split('/').pop());
        const index = ids.indexOf(id);
        if (index >= 0) loadPhoto(index);
      });
    });

    featuredImage.addEventListener('error', () => {
      const currentId = Number(ids[currentIndex]);
      if (currentId) failedIds.add(currentId);
      loadPhoto((currentIndex + 1) % Math.max(ids.length, 1));
    });

    if (ids.length > 1 && !reducedMotion) {
      setPageInterval(() => {
        loadPhoto((currentIndex + 1) % ids.length);
      }, 8000);
    }
  }

  const cleanup = () => {
    intervals.forEach(timer => window.clearInterval(timer));
    document.removeEventListener('visibilitychange', updateCountdownOnVisibility);
  };
  window.addEventListener('site:before-page-change', cleanup, {once: true});
  window.addEventListener('beforeunload', cleanup, {once: true});
})();
