(() => {
  const cards = [...document.querySelectorAll('.experience-video-card')];
  if (!cards.length) return;

  const modal = document.createElement('div');
  modal.className = 'experience-video-modal';
  modal.hidden = true;
  modal.innerHTML = '<div class="experience-video-dialog"><button type="button" class="experience-video-close" aria-label="Close video">×</button><canvas width="720" height="1280"></canvas><div class="experience-video-status" hidden></div></div>';
  document.body.appendChild(modal);
  const canvas = modal.querySelector('canvas');
  const ctx = canvas.getContext('2d');
  const status = modal.querySelector('.experience-video-status');
  let stopPreview = null;

  const setStatus = text => {
    status.textContent = text;
    status.hidden = !text;
  };
  const closeModal = () => {
    if (stopPreview) stopPreview();
    stopPreview = null;
    modal.hidden = true;
    window.dispatchEvent(new Event('birthday-video-stop'));
  };
  modal.querySelector('.experience-video-close').addEventListener('click', closeModal);

  const loadImage = src => new Promise((resolve, reject) => {
    const image = new Image();
    image.onload = () => resolve(image);
    image.onerror = () => reject(new Error(`Could not load photograph: ${src}`));
    image.src = src;
  });

  const roundRect = (x, y, w, h, r) => {
    ctx.beginPath();
    ctx.roundRect(x, y, w, h, r);
  };
  const ease = p => 1 - Math.pow(1 - p, 3);

  function wrapText(text, x, y, maxWidth, lineHeight, maxLines = 3) {
    const words = String(text || '').split(/\s+/);
    const lines = [];
    let line = '';
    words.forEach(word => {
      const test = line ? `${line} ${word}` : word;
      if (ctx.measureText(test).width > maxWidth && line) {
        lines.push(line);
        line = word;
      } else line = test;
    });
    if (line) lines.push(line);
    lines.slice(0, maxLines).forEach((item, index) => ctx.fillText(item, x, y + index * lineHeight));
  }

  function drawBackdrop(time) {
    const gradient = ctx.createLinearGradient(0, 0, 720, 1280);
    gradient.addColorStop(0, '#35152f');
    gradient.addColorStop(.48, '#7a1835');
    gradient.addColorStop(1, '#c99a62');
    ctx.fillStyle = gradient;
    ctx.fillRect(0, 0, 720, 1280);
    ctx.save();
    ctx.globalAlpha = .14;
    ctx.fillStyle = '#fff';
    for (let i = 0; i < 38; i++) {
      const x = (i * 97 + time * .018) % 780;
      const y = (i * 173 + time * .012) % 1320;
      ctx.beginPath();
      ctx.arc(x - 30, y - 20, 2 + (i % 4), 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.restore();
  }

  function coverImage(image, frame, zoom, panX = 0, panY = 0) {
    const scale = Math.max(frame.w / image.naturalWidth, frame.h / image.naturalHeight) * zoom;
    const width = image.naturalWidth * scale;
    const height = image.naturalHeight * scale;
    ctx.drawImage(image, frame.x + (frame.w - width) / 2 + panX, frame.y + (frame.h - height) / 2 + panY, width, height);
  }

  function transitionFrame(image, timeInSlide, slideIndex, caption) {
    const duration = 4000;
    const p = Math.max(0, Math.min(1, timeInSlide / duration));
    drawBackdrop(timeInSlide);
    const frame = {x: 36, y: 105, w: 648, h: 940};
    ctx.save();
    roundRect(frame.x, frame.y, frame.w, frame.h, 42);
    ctx.clip();

    const styles = slideIndex % 5;
    let zoom = 1.02;
    let panX = 0;
    let panY = 0;
    if (styles === 0) zoom = 1.02 + ease(p) * .12;
    if (styles === 1) { zoom = 1.08; panX = (ease(p) - .5) * 70; }
    if (styles === 2) { zoom = 1.1; panY = (ease(p) - .5) * 55; }
    if (styles === 3) zoom = 1.14 - ease(p) * .09;
    if (styles === 4) { zoom = 1.08; panX = Math.sin(p * Math.PI) * 42; panY = -ease(p) * 35; }
    ctx.translate(frame.x + frame.w / 2, frame.y + frame.h / 2);
    ctx.rotate((styles === 2 ? -1 : styles === 4 ? 1 : 0) * (1 - p) * .018);
    ctx.translate(-(frame.x + frame.w / 2), -(frame.y + frame.h / 2));
    coverImage(image, frame, zoom, panX, panY);
    ctx.restore();

    ctx.fillStyle = 'rgba(20,10,18,.76)';
    roundRect(55, 1002, 610, 166, 28);
    ctx.fill();
    ctx.fillStyle = '#f3d88c';
    ctx.textAlign = 'center';
    ctx.font = '800 24px Arial';
    ctx.fillText(`CHIOMA • MEMORY ${String(slideIndex + 1).padStart(2, '0')}`, 360, 1038);
    ctx.fillStyle = '#fff';
    ctx.font = '700 38px Georgia';
    wrapText(caption || 'A beautiful moment', 360, 1092, 520, 44, 2);

    const progress = (slideIndex + p) / 1;
    ctx.fillStyle = 'rgba(255,255,255,.24)';
    roundRect(55, 1194, 610, 8, 4);
    ctx.fill();
    ctx.fillStyle = '#f3d88c';
    roundRect(55, 1194, 610 * p, 8, 4);
    ctx.fill();
  }

  function drawCartoon(time) {
    const t = time / 1000;
    const gradient = ctx.createLinearGradient(0, 0, 720, 1280);
    gradient.addColorStop(0, '#f4c9b0');
    gradient.addColorStop(.5, '#f0d6d8');
    gradient.addColorStop(1, '#9a6c91');
    ctx.fillStyle = gradient;
    ctx.fillRect(0, 0, 720, 1280);

    ctx.fillStyle = '#fff8';
    for (let i = 0; i < 18; i++) {
      const x = 40 + (i * 83 + t * 9) % 700;
      const y = 100 + (i * 131) % 820;
      ctx.beginPath();
      ctx.arc(x, y, 3 + (i % 3), 0, Math.PI * 2);
      ctx.fill();
    }

    ctx.fillStyle = '#fffdf7';
    roundRect(64, 108, 592, 280, 36);
    ctx.fill();
    ctx.strokeStyle = '#d4af37';
    ctx.lineWidth = 4;
    roundRect(78, 122, 564, 252, 28);
    ctx.stroke();

    ctx.fillStyle = '#7a1835';
    ctx.textAlign = 'center';
    ctx.font = '900 54px Georgia';
    const scene = t < 8 ? 'A family held together' : t < 16 ? 'by love and care' : 'Happy Birthday, Mum';
    wrapText(scene, 360, 220, 500, 62, 2);
    ctx.fillStyle = '#80558a';
    ctx.font = '700 28px Arial';
    ctx.fillText(t < 16 ? 'Every person has a part in this story' : 'You are deeply loved', 360, 330);

    const drawFamilyMember = (x, y, shirt, skin, scale, phase, isMum = false) => {
      const walk = Math.sin(t * 2.2 + phase);
      ctx.save();
      ctx.translate(x + walk * (isMum ? 7 : 18), y + Math.abs(walk) * -8);
      ctx.scale(scale, scale);
      ctx.fillStyle = skin;
      ctx.beginPath();
      ctx.arc(0, -160, 66, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = '#3b1a22';
      ctx.beginPath();
      ctx.arc(0, -182, 70, Math.PI, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = '#32151e';
      ctx.beginPath();
      ctx.arc(-20, -166, 5, 0, Math.PI * 2);
      ctx.arc(20, -166, 5, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = '#32151e';
      ctx.lineWidth = 5;
      ctx.beginPath();
      ctx.arc(0, -145, 24, .15, Math.PI - .15);
      ctx.stroke();
      ctx.fillStyle = shirt;
      roundRect(-92, -78, 184, 220, 44);
      ctx.fill();
      ctx.strokeStyle = skin;
      ctx.lineCap = 'round';
      ctx.lineWidth = 32;
      ctx.beginPath();
      ctx.moveTo(-76, -34);
      ctx.lineTo(-128 - walk * 24, 58);
      ctx.moveTo(76, -34);
      ctx.lineTo(128 + walk * 24, 58);
      ctx.stroke();
      ctx.fillStyle = '#32151e';
      roundRect(-60, 142, 42, 115, 18);
      ctx.fill();
      roundRect(18, 142, 42, 115, 18);
      ctx.fill();
      ctx.restore();
    };

    drawFamilyMember(145, 930, '#7a1835', '#9a5a3d', .88, 0);
    drawFamilyMember(360, 1000, '#80558a', '#c88a62', 1.08, 1.4, true);
    drawFamilyMember(575, 930, '#d4af37', '#8e4c35', .88, 3);

    const heartT = (t * 1.5) % 4;
    ctx.fillStyle = `rgba(122,24,53,${1 - heartT / 4})`;
    ctx.font = '900 72px Arial';
    ctx.textAlign = 'center';
    ctx.fillText('♥', 360, 750 - heartT * 38);

    if (t > 16) {
      ctx.fillStyle = '#d4af37';
      for (let i = 0; i < 30; i++) {
        const y = ((i * 47 + t * 170) % 1280);
        const x = (i * 137 + Math.sin(t + i) * 42) % 720;
        ctx.save();
        ctx.translate(x, y);
        ctx.rotate(t * 2 + i);
        ctx.fillRect(-5, -10, 10, 20);
        ctx.restore();
      }
    }
  }

  async function setupPreviewAudio(card) {
    try {
      const response = await fetch(`/${encodeURIComponent(card.dataset.slug)}/api/music`, {credentials: 'same-origin'});
      const data = await response.json();
      if (!Array.isArray(data.tracks) || !data.tracks.length) return null;
      const track = data.tracks[Math.floor(Math.random() * data.tracks.length)];
      const audio = new Audio();
      audio.preload = 'metadata';
      audio.src = track.url;
      audio.volume = .45;
      audio.loop = true;
      await new Promise(resolve => {
        audio.addEventListener('loadedmetadata', () => {
          if (Number.isFinite(audio.duration) && audio.duration > 20) audio.currentTime = Math.random() * (audio.duration - 20);
          resolve();
        }, {once: true});
        audio.addEventListener('error', () => resolve(), {once: true});
      });
      await audio.play();
      return audio;
    } catch (error) {
      console.warn('Video preview music could not start.', error);
      return null;
    }
  }

  async function runVideo(card, download) {
    modal.hidden = false;
    window.dispatchEvent(new Event('birthday-video-start'));
    setStatus(download ? 'Preparing your high-quality vertical video…' : 'Playing your celebration video');
    const type = card.dataset.videoType;
    const renderScale = download ? 1 : .75;
    canvas.width = Math.round(720 * renderScale);
    canvas.height = Math.round(1280 * renderScale);
    ctx.setTransform(renderScale, 0, 0, renderScale, 0, 0);
    let slides = [];
    try { slides = JSON.parse(card.dataset.slides || '[]'); } catch (error) { slides = []; }

    let cancel = false;
    let recorder = null;
    let chunks = [];
    let mediaStream = null;
    let videoAudio = null;
    let capturedVideoTrack = null;
    stopPreview = () => { cancel = true; if (videoAudio) videoAudio.pause(); };

    if (download) {
      if (!canvas.captureStream) {
        setStatus('This browser cannot create a video download.');
        return;
      }
      mediaStream = canvas.captureStream(30);
      const mimeTypes = ['video/webm;codecs=vp9,opus', 'video/webm;codecs=vp8,opus', 'video/webm'];
      const mimeType = mimeTypes.find(item => MediaRecorder.isTypeSupported(item));
      try { recorder = new MediaRecorder(mediaStream, mimeType ? {mimeType} : undefined); }
      catch (error) { setStatus('Your browser could not prepare the video download.'); return; }
      recorder.ondataavailable = event => { if (event.data.size) chunks.push(event.data); };
      recorder.onstop = () => {
        const blob = new Blob(chunks, {type: recorder.mimeType || 'video/webm'});
        const url = URL.createObjectURL(blob);
        const link = document.createElement('a');
        link.href = url;
        link.download = type === 'cartoon' ? 'chioma-family-story.webm' : 'chioma-photo-story.webm';
        link.click();
        setTimeout(() => URL.revokeObjectURL(url), 3000);
        setStatus('Video downloaded.');
      };
    } else if (type === 'photo') {
      videoAudio = await setupPreviewAudio(card);
    }

    if (download && type === 'photo') {
      try {
        const response = await fetch(`/${encodeURIComponent(card.dataset.slug)}/api/music`, {credentials: 'same-origin'});
        const data = await response.json();
        if (Array.isArray(data.tracks) && data.tracks.length) {
          const track = data.tracks[Math.floor(Math.random() * data.tracks.length)];
          videoAudio = new Audio();
          videoAudio.preload = 'metadata';
          videoAudio.src = track.url;
          videoAudio.volume = .7;
          videoAudio.loop = true;
          await new Promise(resolve => {
            videoAudio.addEventListener('loadedmetadata', () => {
              if (Number.isFinite(videoAudio.duration) && videoAudio.duration > 20) videoAudio.currentTime = Math.random() * (videoAudio.duration - 20);
              resolve();
            }, {once: true});
            videoAudio.addEventListener('error', () => resolve(), {once: true});
          });
          const audioContext = new AudioContext();
          const source = audioContext.createMediaElementSource(videoAudio);
          const destination = audioContext.createMediaStreamDestination();
          source.connect(destination);
          destination.stream.getAudioTracks().forEach(trackItem => mediaStream.addTrack(trackItem));
          await videoAudio.play();
        }
      } catch (error) {
        console.warn('Random approved music could not be captured.', error);
      }
    }

    if (type === 'photo') {
      const images = [];
      for (const slide of slides) {
        try { images.push({image: await loadImage(slide.src), caption: slide.caption}); }
        catch (error) { console.warn(error.message); }
      }
      if (!images.length) {
        setStatus('No photographs are available for this video.');
        return;
      }
      const duration = Math.max(18000, images.length * 4200);
      const started = performance.now();
      const frameInterval = 1000 / 30;
      let lastFrameAt = started;
      let lastStatusAt = 0;
      if (recorder) recorder.start();
      await new Promise(resolve => {
        const animate = now => {
          if (cancel) return resolve();
          const elapsed = now - started;
          if (now - lastFrameAt >= frameInterval || elapsed >= duration) {
            lastFrameAt = now;
            const slideIndex = Math.min(images.length - 1, Math.floor(elapsed / 4200));
            transitionFrame(images[slideIndex].image, elapsed - slideIndex * 4200, slideIndex, images[slideIndex].caption);
          }
          if (download && elapsed - lastStatusAt >= 1000) {
            lastStatusAt = elapsed;
            setStatus(`Creating vertical video… ${Math.ceil((duration - elapsed) / 1000)}s`);
          }
          if (elapsed >= duration) resolve();
          else requestAnimationFrame(animate);
        };
        requestAnimationFrame(animate);
      });
    } else {
      const duration = 24000;
      const started = performance.now();
      const frameInterval = 1000 / 30;
      let lastFrameAt = started;
      let lastStatusAt = 0;
      if (recorder) recorder.start();
      await new Promise(resolve => {
        const animate = now => {
          if (cancel) return resolve();
          const elapsed = now - started;
          if (now - lastFrameAt >= frameInterval || elapsed >= duration) {
            lastFrameAt = now;
            drawCartoon(elapsed);
          }
          if (download && elapsed - lastStatusAt >= 1000) {
            lastStatusAt = elapsed;
            setStatus(`Creating animated family story… ${Math.ceil((duration - elapsed) / 1000)}s`);
          }
          if (elapsed >= duration) resolve();
          else requestAnimationFrame(animate);
        };
        requestAnimationFrame(animate);
      });
    }
    if (videoAudio) videoAudio.pause();
    if (recorder && recorder.state !== 'inactive') recorder.stop();
    if (!download) setStatus('');
  }

  cards.forEach(card => {
    card.querySelector('[data-action="watch"]')?.addEventListener('click', () => runVideo(card, false));
    card.querySelector('[data-action="download"]')?.addEventListener('click', () => runVideo(card, true));
  });
})();
