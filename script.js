const FEED_PATH = 'data/youtube-feed.json';
const CACHE_KEY = 'realtalk-madrid-youtube-feed-v1';

function validFeed(value) {
  return value && typeof value === 'object'
    && Array.isArray(value.videos)
    && Array.isArray(value.shorts);
}

async function loadFeed() {
  try {
    const response = await fetch(new URL(FEED_PATH, document.baseURI), { cache: 'no-store' });
    if (!response.ok) throw new Error('feed unavailable');
    const feed = await response.json();
    if (!validFeed(feed)) throw new Error('feed invalid');
    try { localStorage.setItem(CACHE_KEY, JSON.stringify(feed)); } catch {}
    return { feed, cached: false };
  } catch {
    try {
      const cached = JSON.parse(localStorage.getItem(CACHE_KEY) || 'null');
      if (validFeed(cached)) return { feed: cached, cached: true };
    } catch {}
    return {
      feed: { videos: [], shorts: [], updatedAt: null, shortsStatus: 'unavailable' },
      cached: true
    };
  }
}

function formatDate(value) {
  if (!value) return '';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '';
  return new Intl.DateTimeFormat('de-DE', {
    day: '2-digit', month: 'short', year: 'numeric', timeZone: 'UTC'
  }).format(date);
}

function videoCard(item, isShort = false) {
  if (!item || !/^[\w-]{11}$/.test(item.id || '') || !item.title) return null;
  const card = document.createElement('a');
  card.className = 'video-card reveal visible' + (isShort ? ' shorts-video-card' : '');
  card.href = isShort
    ? 'https://www.youtube.com/shorts/' + encodeURIComponent(item.id)
    : 'https://www.youtube.com/watch?v=' + encodeURIComponent(item.id);
  card.target = '_blank';
  card.rel = 'noopener noreferrer';

  const thumb = document.createElement('div');
  thumb.className = 'video-thumb';
  const image = document.createElement('img');
  image.src = /^https:\/\//.test(item.thumbnailUrl || '')
    ? item.thumbnailUrl
    : 'https://i.ytimg.com/vi/' + encodeURIComponent(item.id) + '/hqdefault.jpg';
  image.alt = 'YouTube thumbnail: ' + item.title;
  image.loading = 'lazy';
  image.decoding = 'async';
  const play = document.createElement('span');
  play.className = 'video-play';
  play.setAttribute('aria-hidden', 'true');
  play.textContent = '▶';
  thumb.append(image, play);

  const meta = document.createElement('div');
  meta.className = 'video-meta';
  const kind = document.createElement('span');
  kind.textContent = isShort ? 'YOUTUBE SHORT' : 'REAL MADRID';
  const published = document.createElement('span');
  published.textContent = formatDate(item.publishedAt);
  meta.append(kind, published);

  const title = document.createElement('h3');
  title.textContent = item.title;
  card.append(thumb, meta, title);
  return card;
}

function renderCards(gridId, emptyId, items, isShort = false) {
  const grid = document.getElementById(gridId);
  const empty = document.getElementById(emptyId);
  if (!grid || !empty) return;
  const cards = items
    .filter(item => item && item.id && item.title)
    .sort((a, b) => Date.parse(b.publishedAt || '') - Date.parse(a.publishedAt || ''))
    .map(item => videoCard(item, isShort))
    .filter(Boolean);
  grid.replaceChildren(...cards);
  empty.hidden = cards.length > 0;
}

async function renderYoutubeFeed() {
  const { feed, cached } = await loadFeed();
  renderCards('video-grid', 'video-empty', feed.videos);
  renderCards('shorts-grid', 'shorts-empty', feed.shorts, true);

  const updated = document.getElementById('feed-updated');
  if (updated && feed.updatedAt) {
    updated.hidden = false;
    updated.textContent = (cached ? 'GESPEICHERTES UPDATE' : 'LETZTES UPDATE')
      + ' · ' + formatDate(feed.updatedAt);
  }
}

const toggle = document.querySelector('.menu-toggle');
const nav = document.querySelector('.nav');
toggle?.addEventListener('click', () => {
  const open = toggle.getAttribute('aria-expanded') === 'true';
  toggle.setAttribute('aria-expanded', String(!open));
  toggle.setAttribute('aria-label', open ? 'Menü öffnen' : 'Menü schließen');
  nav?.classList.toggle('open', !open);
});
nav?.querySelectorAll('a').forEach(link => link.addEventListener('click', () => {
  nav.classList.remove('open');
  toggle?.setAttribute('aria-expanded', 'false');
  toggle?.setAttribute('aria-label', 'Menü öffnen');
}));
if ('IntersectionObserver' in window) {
  const observer = new IntersectionObserver(entries => entries.forEach(entry => {
    if (entry.isIntersecting) {
      entry.target.classList.add('visible');
      observer.unobserve(entry.target);
    }
  }), { threshold: 0.12 });
  document.querySelectorAll('.reveal:not(.visible)').forEach(el => observer.observe(el));
} else {
  document.querySelectorAll('.reveal').forEach(el => el.classList.add('visible'));
}

document.querySelector('#year').textContent = new Date().getFullYear();
renderYoutubeFeed();
