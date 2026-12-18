document.querySelectorAll('.family-memory-slideshow').forEach(slideshow => {
  let slides;
  try {
    slides = JSON.parse(slideshow.dataset.slides);
  } catch (error) {
    console.error('Family memories slideshow data is invalid.', error);
    return;
  }
  if (!Array.isArray(slides) || !slides.length) return;

  const image = slideshow.querySelector('.family-memory-image');
  const figure = slideshow.querySelector('figure');
  const caption = slideshow.querySelector('figcaption');
  const counter = slideshow.querySelector('.family-memory-counter');
  const toggleButton = slideshow.querySelector('[data-action="toggle"]');
  let index = 0;
  let timer;
  let playing = slides.length > 1;

  const show = nextIndex => {
    index = (nextIndex + slides.length) % slides.length;
    image.className = 'family-memory-image';
    image.classList.add('is-changing');
    window.setTimeout(() => {
      image.src = slides[index].src;
      figure.style.setProperty('--family-memory-backdrop', `url("${slides[index].src}")`);
      image.alt = slides[index].caption || 'A treasured family memory';
      caption.textContent = slides[index].caption || '';
      counter.textContent = `${index + 1} of ${slides.length}`;
      image.classList.remove('is-changing');
      image.className = `family-memory-image family-transition-${['fade','slide','zoom','rotate','flip'][index % 5]}`;
      requestAnimationFrame(() => image.classList.add('is-visible'));
    }, 180);
  };
  const schedule = () => {
    window.clearInterval(timer);
    if (playing && slides.length > 1) timer = window.setInterval(() => show(index + 1), 5000);
    toggleButton.textContent = playing ? 'Pause slideshow' : 'Play slideshow';
    toggleButton.setAttribute('aria-pressed', String(!playing));
    toggleButton.disabled = slides.length < 2;
  };

  slideshow.querySelector('[data-action="previous"]').addEventListener('click', () => show(index - 1));
  slideshow.querySelector('[data-action="next"]').addEventListener('click', () => show(index + 1));
  toggleButton.addEventListener('click', () => {
    playing = !playing;
    schedule();
  });
  slideshow.querySelector('[data-action="fullscreen"]').addEventListener('click', async () => {
    try {
      if (document.fullscreenElement) await document.exitFullscreen();
      else await slideshow.requestFullscreen();
    } catch (error) {
      console.error('Could not toggle slideshow full screen.', error);
    }
  });
  show(0);
  schedule();
});
