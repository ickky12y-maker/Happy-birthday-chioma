(() => {
  const playlistUrl = document.currentScript?.dataset.playlist;
  if (!playlistUrl) return;

  const player = document.getElementById('birthdayMusicPlayer');
  const musicIndicator = document.getElementById('musicIndicator');
  const notification = document.getElementById('nowPlayingNotification');
  const notificationTitle = document.getElementById('nowPlayingTitle');
  const notificationArtist = document.getElementById('nowPlayingArtist');
  const startButton = document.getElementById('musicStartExperience');
  const toggleButton = document.getElementById('musicToggle');

  if (!player || !startButton) return;

  const audioA = new Audio();
  const audioB = new Audio();
  audioA.preload = 'metadata';
  audioB.preload = 'metadata';
  let activeAudio = audioA;
  let standbyAudio = audioB;
  let tracks = [];
  let crossfadeSeconds = 0;
  let notificationSeconds = 6;
  let currentIndex = -1;
  let previousIndex = -1;
  let configuredSeconds = 180;
  let elapsedSeconds = 0;
  let playStartedAt = null;
  let clockTimer = null;
  let notificationTimer = null;
  let fadeTimer = null;
  let switching = false;
  let manuallyPaused = false;
  let userStarted = false;
  let needsGesture = false;
  let masterVolume = 0.7;
  let restorePosition = null;
  const failedTracks = new Set();

  function getStoredState() {
    try {
      return JSON.parse(sessionStorage.getItem('birthdayMusicState') || 'null');
    } catch (error) {
      return null;
    }
  }

  function saveState() {
    const track = tracks[currentIndex];
    if (!track) return;
    try {
      sessionStorage.setItem('birthdayMusicState', JSON.stringify({
        trackId: track.id,
        currentIndex,
        position: Number.isFinite(activeAudio.currentTime) ? activeAudio.currentTime : 0,
        elapsed: getElapsed(),
        started: userStarted,
        manuallyPaused
      }));
      sessionStorage.setItem('birthdayMusicStarted', userStarted ? '1' : '0');
    } catch (error) {
      // Session storage is optional; playback still works without it.
    }
  }

  function getElapsed() {
    if (playStartedAt === null) return elapsedSeconds;
    return elapsedSeconds + Math.max(0, (performance.now() - playStartedAt) / 1000);
  }

  function setStatus(label, playing = false) {
    player.dataset.playing = playing ? 'true' : 'false';
    player.setAttribute('aria-label', playing ? 'Birthday music is playing' : 'Birthday music is paused');
    if (musicIndicator) {
      musicIndicator.setAttribute('aria-label', playing ? 'Music is playing' : 'Music is paused');
    }
    if (toggleButton) {
      toggleButton.hidden = currentIndex < 0 || needsGesture;
      toggleButton.innerHTML = playing
        ? '<i class="bi bi-pause-fill"></i>'
        : '<i class="bi bi-play-fill"></i>';
      toggleButton.setAttribute('aria-label', playing ? 'Pause music' : 'Resume music');
    }
  }

  function updateTrackDisplay() {
    player.hidden = false;
    if (toggleButton) toggleButton.hidden = currentIndex < 0 || needsGesture;
    setStatus(manuallyPaused ? 'Paused' : 'Starting…', false);
  }

  function showNotification(track) {
    if (!notification || !track) return;
    window.clearTimeout(notificationTimer);
    notificationTitle.textContent = track.title;
    notificationArtist.textContent = track.artist || '';
    notification.hidden = false;
    notification.classList.remove('show');
    requestAnimationFrame(() => notification.classList.add('show'));
    notificationTimer = window.setTimeout(() => {
      notification.classList.remove('show');
      window.setTimeout(() => { notification.hidden = true; }, 500);
    }, notificationSeconds * 1000);
  }

  function freezeClock() {
    if (playStartedAt !== null) {
      elapsedSeconds += Math.max(0, (performance.now() - playStartedAt) / 1000);
      playStartedAt = null;
    }
    saveState();
  }

  function startClock() {
    if (playStartedAt === null) playStartedAt = performance.now();
    if (!clockTimer) clockTimer = window.setInterval(checkPlaybackClock, 1000);
  }

  function stopClock() {
    window.clearInterval(clockTimer);
    clockTimer = null;
  }

  function findNextIndex() {
    if (!tracks.length) return -1;
    const candidates = tracks
      .map((track, index) => ({track, index}))
      .filter(item => !failedTracks.has(item.track.id) && item.index !== currentIndex);
    if (candidates.length) {
      const withoutPrevious = candidates.filter(item => item.index !== previousIndex);
      const choices = withoutPrevious.length ? withoutPrevious : candidates;
      return choices[Math.floor(Math.random() * choices.length)].index;
    }
    if (currentIndex >= 0 && !failedTracks.has(tracks[currentIndex].id)) return currentIndex;
    const remaining = tracks.map((track, index) => index).filter(index => !failedTracks.has(tracks[index].id));
    return remaining.length ? remaining[Math.floor(Math.random() * remaining.length)] : -1;
  }

  function setRandomPosition(audio, track) {
    if (!track.random_start || !Number.isFinite(audio.duration) || audio.duration <= 0) {
      audio.currentTime = 0;
      return;
    }
    const trackSeconds = Math.max(1, Number(track.duration) || 180);
    const playable = Math.max(0, audio.duration - Math.min(trackSeconds, audio.duration));
    audio.currentTime = playable > 0 ? Math.random() * playable : 0;
  }

  function waitForMetadata(audio) {
    if (audio.readyState >= HTMLMediaElement.HAVE_METADATA && Number.isFinite(audio.duration)) {
      return Promise.resolve();
    }
    return new Promise((resolve, reject) => {
      let timeout;
      const cleanup = () => {
        window.clearTimeout(timeout);
        audio.removeEventListener('loadedmetadata', loaded);
        audio.removeEventListener('error', failed);
      };
      const loaded = () => {
        cleanup();
        if (Number.isFinite(audio.duration)) resolve();
        else reject(new Error('Audio duration is unavailable'));
      };
      const failed = () => { cleanup(); reject(new Error('Audio could not be loaded')); };
      audio.addEventListener('loadedmetadata', loaded, {once: true});
      audio.addEventListener('error', failed, {once: true});
      timeout = window.setTimeout(() => { cleanup(); reject(new Error('Audio loading timed out')); }, 15000);
      audio.load();
    });
  }

  function resetPlaybackClock(track, elapsed = 0) {
    configuredSeconds = Math.max(1, Number(track.duration) || 180);
    elapsedSeconds = Math.max(0, Math.min(configuredSeconds, elapsed));
    playStartedAt = null;
  }

  async function playTrack(index, options = {}) {
    if (switching || index < 0 || index >= tracks.length) return false;
    switching = true;
    stopClock();
    const track = tracks[index];
    const audio = activeAudio;
    const oldIndex = currentIndex;
    audio.pause();
    standbyAudio.pause();
    audio.src = track.url;
    audio.volume = masterVolume;
    currentIndex = index;
    configuredSeconds = Math.max(1, Number(track.duration) || 180);
    updateTrackDisplay();

    try {
      await waitForMetadata(audio);
      if (options.restore && Number.isFinite(options.position)) {
        const durationLimit = Number.isFinite(audio.duration) ? Math.max(0, audio.duration - 0.1) : options.position;
        audio.currentTime = Math.max(0, Math.min(durationLimit, options.position));
      } else {
        setRandomPosition(audio, track);
      }

      if (manuallyPaused) {
        resetPlaybackClock(track, options.elapsed || 0);
        switching = false;
        needsGesture = false;
        setStatus('Paused', false);
        saveState();
        return true;
      }

      await audio.play();
      previousIndex = oldIndex;
      currentIndex = index;
      userStarted = true;
      needsGesture = false;
      startButton.hidden = true;
      resetPlaybackClock(track, options.elapsed || 0);
      startClock();
      setStatus('Now playing', true);
      if (options.notify !== false) showNotification(track);
      switching = false;
      saveState();
      return true;
    } catch (error) {
      switching = false;
      stopClock();
      freezeClock();
      if (error.name === 'NotAllowedError') {
        needsGesture = true;
        startButton.hidden = false;
        toggleButton.hidden = true;
        setStatus('Tap to start music', false);
        saveState();
        return false;
      }
      failedTracks.add(track.id);
      setStatus('Skipping unavailable track', false);
      const next = findNextIndex();
      if (next >= 0 && next !== index) return playTrack(next);
      showUnavailable();
      return false;
    }
  }

  function showUnavailable() {
    player.hidden = false;
    startButton.hidden = true;
    setStatus('No playable tracks', false);
    player.setAttribute('aria-label', 'Birthday music is unavailable');
    if (toggleButton) toggleButton.hidden = true;
    if (toggleButton) toggleButton.hidden = true;
  }

  async function crossfadeTo(index) {
    if (switching || index < 0 || index >= tracks.length) return;
    switching = true;
    stopClock();
    const track = tracks[index];
    const outgoing = activeAudio;
    const incoming = standbyAudio;
    incoming.pause();
    incoming.src = track.url;
    incoming.volume = 0;

    try {
      await waitForMetadata(incoming);
      setRandomPosition(incoming, track);
      await incoming.play();

      previousIndex = currentIndex;
      currentIndex = index;
      activeAudio = incoming;
      standbyAudio = outgoing;
      configuredSeconds = Math.max(1, Number(track.duration) || 180);
      elapsedSeconds = 0;
      playStartedAt = performance.now();
      userStarted = true;
      needsGesture = false;
      updateTrackDisplay();
      setStatus('Now playing', true);
      showNotification(track);
      startButton.hidden = true;
      switching = false;
      saveState();
      if (!clockTimer) clockTimer = window.setInterval(checkPlaybackClock, 1000);

      const startedAt = performance.now();
      window.clearInterval(fadeTimer);
      fadeTimer = window.setInterval(() => {
        if (manuallyPaused) return;
        const fraction = Math.min(1, (performance.now() - startedAt) / (crossfadeSeconds * 1000));
        incoming.volume = masterVolume * fraction;
        outgoing.volume = masterVolume * (1 - fraction);
        if (fraction >= 1) {
          window.clearInterval(fadeTimer);
          fadeTimer = null;
          outgoing.pause();
          outgoing.currentTime = 0;
        }
      }, 50);
    } catch (error) {
      incoming.pause();
      switching = false;
      if (error.name !== 'NotAllowedError') failedTracks.add(track.id);
      const next = findNextIndex();
      if (next >= 0 && next !== index && next !== currentIndex) {
        await playTrack(next);
      } else if (currentIndex >= 0 && !failedTracks.has(tracks[currentIndex].id) && !outgoing.paused) {
        startClock();
        setStatus('Now playing', true);
      } else {
        showUnavailable();
      }
    }
  }

  function checkPlaybackClock() {
    if (switching || currentIndex < 0 || manuallyPaused) return;
    if (activeAudio.paused && playStartedAt !== null) freezeClock();
    if (activeAudio.paused) return;

    const elapsed = getElapsed();
    const transitionLead = crossfadeSeconds > 0
      ? Math.min(crossfadeSeconds, configuredSeconds / 2)
      : 0;
    if (elapsed >= configuredSeconds - transitionLead) {
      const next = findNextIndex();
      if (next < 0) {
        setStatus('Track unavailable', false);
        return;
      }
      if (crossfadeSeconds > 0 && next !== currentIndex) crossfadeTo(next);
      else playTrack(next);
      return;
    }
  }

  function attachAudioEvents(audio) {
    audio.addEventListener('play', () => {
      if (audio !== activeAudio || switching || manuallyPaused) return;
      startClock();
      setStatus('Now playing', true);
    });
    audio.addEventListener('pause', () => {
      if (audio !== activeAudio || switching) return;
      freezeClock();
      setStatus(manuallyPaused ? 'Paused' : 'Playback paused', false);
    });
    audio.addEventListener('ended', () => {
      if (audio !== activeAudio || switching || manuallyPaused) return;
      checkPlaybackClock();
      if (audio === activeAudio && !audio.paused && !switching) return;
      if (audio === activeAudio && !manuallyPaused && getElapsed() < configuredSeconds) {
        audio.currentTime = 0;
        audio.play().catch(() => {
          needsGesture = true;
          startButton.hidden = false;
          setStatus('Tap to resume music', false);
        });
      }
    });
    audio.addEventListener('error', () => {
      if (audio !== activeAudio || switching || currentIndex < 0) return;
      failedTracks.add(tracks[currentIndex]?.id);
      transitionToNext();
    });
  }

  function transitionToNext() {
    if (switching) return;
    const next = findNextIndex();
    if (next < 0) {
      setStatus('No playable tracks', false);
      return;
    }
    if (crossfadeSeconds > 0 && next !== currentIndex) crossfadeTo(next);
    else playTrack(next);
  }

  async function startExistingTrack() {
    try {
      await activeAudio.play();
      manuallyPaused = false;
      needsGesture = false;
      userStarted = true;
      startButton.hidden = true;
      startClock();
      setStatus('Now playing', true);
      saveState();
    } catch (error) {
      needsGesture = true;
      startButton.hidden = false;
      setStatus('Tap to start music', false);
    }
  }

  async function initialise() {
    try {
      const response = await fetch(playlistUrl, {credentials: 'same-origin'});
      if (!response.ok) throw new Error(`Playlist request failed (${response.status})`);
      const data = await response.json();
      tracks = Array.isArray(data.tracks) ? data.tracks.filter(track => track.url && track.id !== undefined) : [];
      crossfadeSeconds = [0, 3, 5, 8].includes(Number(data.crossfade)) ? Number(data.crossfade) : 0;
      notificationSeconds = [5, 6, 7].includes(Number(data.nowPlayingSeconds)) ? Number(data.nowPlayingSeconds) : 6;
      if (!tracks.length) {
        player.hidden = true;
        startButton.hidden = true;
        return;
      }

      attachAudioEvents(audioA);
      attachAudioEvents(audioB);
      const saved = getStoredState();
      if (saved && typeof saved.manuallyPaused === 'boolean') manuallyPaused = saved.manuallyPaused;
      if (saved && typeof saved.started === 'boolean') userStarted = saved.started;
      if (saved && Number.isFinite(saved.trackId)) {
        const matchingIndex = tracks.findIndex(track => Number(track.id) === Number(saved.trackId));
        if (matchingIndex >= 0) currentIndex = matchingIndex;
      }
      if (currentIndex < 0 && saved && Number.isInteger(saved.currentIndex) && tracks[saved.currentIndex]) {
        currentIndex = saved.currentIndex;
      }

      const initialIndex = currentIndex >= 0 ? currentIndex : Math.floor(Math.random() * tracks.length);
      const restore = Boolean(saved && tracks[initialIndex] &&
        Number(saved.trackId) === Number(tracks[initialIndex].id) &&
        Number.isFinite(saved.position));
      await playTrack(initialIndex, {
        restore,
        position: restore ? saved.position : 0,
        elapsed: restore && Number.isFinite(saved.elapsed) ? saved.elapsed : 0,
        notify: !restore
      });
    } catch (error) {
      console.error('Birthday music could not be initialized', error);
      showUnavailable();
    }
  }

  window.addEventListener('birthday-video-start', () => {
    if (activeAudio && !activeAudio.paused) {
      activeAudio.dataset.videoWasPlaying = 'true';
      activeAudio.pause();
    }
  });
  window.addEventListener('birthday-video-stop', () => {
    if (activeAudio?.dataset.videoWasPlaying === 'true' && !manuallyPaused) {
      delete activeAudio.dataset.videoWasPlaying;
      startExistingTrack().catch(() => {});
    }
  });

  toggleButton?.addEventListener('click', async () => {
    if (currentIndex < 0) return;
    if (manuallyPaused || activeAudio.paused) {
      await startExistingTrack();
      return;
    }
    manuallyPaused = true;
    activeAudio.pause();
    standbyAudio.pause();
    if (fadeTimer) {
      window.clearInterval(fadeTimer);
      fadeTimer = null;
      standbyAudio.pause();
      activeAudio.volume = masterVolume;
    }
    freezeClock();
    setStatus('Paused', false);
    saveState();
  });

  startButton.addEventListener('click', async () => {
    if (currentIndex < 0) {
      if (!tracks.length) await initialise();
      if (currentIndex < 0 && tracks.length) await playTrack(Math.floor(Math.random() * tracks.length));
    } else {
      await startExistingTrack();
    }
  });

  document.addEventListener('visibilitychange', () => {
    if (!document.hidden) checkPlaybackClock();
  });
  window.addEventListener('pagehide', saveState);
  window.addEventListener('beforeunload', saveState);
  initialise();
})();
