(() => {
  const page = document.querySelector('.birthday-page');
  if (!page) return;
  const gallery = [...document.querySelectorAll('[data-gallery-src]')];
  const lightbox = document.getElementById('galleryLightbox');
  if (gallery.length && lightbox) {
    let index = 0;
    const image = lightbox.querySelector('img');
    const caption = lightbox.querySelector('figcaption');
    const show = i => {
      index = (i + gallery.length) % gallery.length;
      image.src = gallery[index].dataset.gallerySrc;
      caption.textContent = gallery[index].dataset.galleryCaption || 'A treasured moment';
    };
    gallery.forEach((button, i) => button.addEventListener('click', () => { show(i); lightbox.hidden = false; }));
    lightbox.querySelector('.gallery-close')?.addEventListener('click', () => lightbox.hidden = true);
    lightbox.querySelector('.gallery-next')?.addEventListener('click', () => show(index + 1));
    lightbox.querySelector('.gallery-prev')?.addEventListener('click', () => show(index - 1));
  }

  document.getElementById('blowCandles')?.addEventListener('click', () => {
    document.querySelectorAll('.flame').forEach(flame => flame.classList.add('out'));
    const message = document.getElementById('cakeMessage');
    if (message) message.textContent = 'Your candles are out. May every beautiful wish begin to come true!';
    const confetti = document.getElementById('celebrationConfetti');
    if (confetti) {
      confetti.innerHTML = '';
      for (let i = 0; i < 70; i++) {
        const piece = document.createElement('i');
        piece.style.setProperty('--x', `${Math.random() * 100}vw`);
        piece.style.setProperty('--delay', `${Math.random() * 1.2}s`);
        piece.style.setProperty('--color', ['#d4af37','#b84c70','#fff','#80558a','#ef9bad'][i % 5]);
        confetti.appendChild(piece);
      }
    }
  });

  const copyButton = document.getElementById('copyCelebrationLink');
  copyButton?.addEventListener('click', async () => {
    const url = copyButton.dataset.link;
    try { await navigator.clipboard.writeText(url); copyButton.innerHTML = '<i class="bi bi-check2"></i> Link copied'; }
    catch (_) {
      const input = document.getElementById('publicCelebrationUrl');
      input?.select();
      document.execCommand('copy');
      copyButton.innerHTML = '<i class="bi bi-check2"></i> Link copied';
    }
  });
  document.getElementById('nativeShare')?.addEventListener('click', async event => {
    const button = event.currentTarget;
    if (navigator.share) await navigator.share({title: button.dataset.title, url: button.dataset.link}).catch(() => {});
  });
})();
