(() => {
  const publicLanding = document.getElementById('publicLanding');
  if (publicLanding) {
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    let hasSeenLanding = false;
    try { hasSeenLanding = sessionStorage.getItem('publicLandingSeen') === '1'; } catch (error) { hasSeenLanding = false; }
    if (reducedMotion || hasSeenLanding) {
      publicLanding.remove();
    } else {
      try { sessionStorage.setItem('publicLandingSeen', '1'); } catch (error) {}
      const enterButton = document.getElementById('enterPublicCelebration');
      const closeLanding = () => {
        publicLanding.classList.add('is-leaving');
        window.setTimeout(() => publicLanding.remove(), 500);
      };
      enterButton?.addEventListener('click', closeLanding);
      publicLanding.addEventListener('click', event => {
        if (event.target === publicLanding) closeLanding();
      });
    }
  }

  const slideshow = document.querySelector('.public-photo-slideshow');
  if (slideshow) {
    let slides;
    try { slides = JSON.parse(slideshow.dataset.slides); } catch (error) { slides = []; }
    const image = slideshow.querySelector('.public-slideshow-image');
    const caption = slideshow.querySelector('figcaption');
    const counter = slideshow.querySelector('.public-slideshow-counter');
    const toggle = slideshow.querySelector('[data-action="toggle"]');
    let index = 0;
    let playing = slides.length > 1;
    let timer;
    const show = nextIndex => {
      if (!slides.length) return;
      index = (nextIndex + slides.length) % slides.length;
      image.className = 'public-slideshow-image transition-slide';
      image.classList.add('is-changing');
      window.setTimeout(() => {
        image.src = slides[index].src;
        image.alt = slides[index].caption || 'Public memory';
        caption.textContent = slides[index].caption || '';
        counter.textContent = `${index + 1} of ${slides.length}`;
        image.classList.remove('is-changing');
        image.className = `public-slideshow-image transition-${['fade','slide','zoom','rotate','flip'][index % 5]}`;
        requestAnimationFrame(() => image.classList.add('is-visible'));
      }, 180);
    };
    const schedule = () => {
      window.clearInterval(timer);
      if (playing && slides.length > 1) timer = window.setInterval(() => show(index + 1), 5000);
      if (toggle) {
        toggle.setAttribute('aria-pressed', String(!playing));
        const label = toggle.querySelector('span');
        if (label) label.textContent = playing ? 'Pause' : 'Play';
        const icon = toggle.querySelector('i');
        if (icon) icon.className = playing ? 'bi bi-pause-fill' : 'bi bi-play-fill';
      }
    };
    slideshow.querySelector('[data-action="previous"]')?.addEventListener('click', () => show(index - 1));
    slideshow.querySelector('[data-action="next"]')?.addEventListener('click', () => show(index + 1));
    toggle?.addEventListener('click', () => { playing = !playing; schedule(); });
    show(0);
    schedule();
  }

  const photos = [...document.querySelectorAll('.public-gallery-photo')];
  const lightbox = document.getElementById('publicLightbox');
  if (!photos.length || !lightbox) return;

  let index = 0;
  const image = lightbox.querySelector('img');
  const caption = lightbox.querySelector('figcaption');
  const show = nextIndex => {
    index = (nextIndex + photos.length) % photos.length;
    image.src = photos[index].dataset.photoSrc;
    caption.textContent = photos[index].dataset.photoCaption || 'A beautiful moment';
  };

  photos.forEach((photo, photoIndex) => {
    photo.addEventListener('click', () => {
      show(photoIndex);
      lightbox.hidden = false;
    });
  });
  lightbox.querySelector('.public-lightbox-close')?.addEventListener('click', () => lightbox.hidden = true);
  lightbox.querySelector('.public-lightbox-next')?.addEventListener('click', () => show(index + 1));
  lightbox.querySelector('.public-lightbox-prev')?.addEventListener('click', () => show(index - 1));
})();