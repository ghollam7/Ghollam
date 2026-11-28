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
  return new Intl.DateTimeFormat('en-GB', {
    day: '2-digit', month: 'short', year: 'numeric', timeZone: 'UTC'
  }).format(date);
}

function videoCard(item, isShort = false) {
  if (!item || !/^[\w-]{11}$/.test(item.id || '') || !item.title) return null;
  const englishTitle = item.titleEn || 'English title temporarily unavailable';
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
  image.alt = 'YouTube thumbnail';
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
  title.textContent = englishTitle;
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
    updated.textContent = (cached ? 'CACHED FEED' : 'LATEST UPDATE')
      + ' · ' + formatDate(feed.updatedAt);
  }
}

const toggle = document.querySelector('.menu-toggle');
const nav = document.querySelector('.nav');
toggle?.addEventListener('click', () => {
  const open = toggle.getAttribute('aria-expanded') === 'true';
  toggle.setAttribute('aria-expanded', String(!open));
  toggle.setAttribute('aria-label', open ? 'Open menu' : 'Close menu');
  nav?.classList.toggle('open', !open);
});
nav?.querySelectorAll('a').forEach(link => link.addEventListener('click', () => {
  nav.classList.remove('open');
  toggle?.setAttribute('aria-expanded', 'false');
  toggle?.setAttribute('aria-label', 'Open menu');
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


const MEDIA_FEED_PATH = 'data/football-media.json';
const MEDIA_CACHE_KEY = 'realtalk-madrid-editorial-v1';
function safeUrl(value){try{const url=new URL(value);return url.protocol==='https:'?url.href:null}catch{return null}}
function dateText(value, options={day:'2-digit',month:'long',year:'numeric'}){const date=new Date(value);return Number.isNaN(date.getTime())?'':new Intl.DateTimeFormat('en-GB',{...options,timeZone:'Europe/Madrid'}).format(date)}
async function loadEditorialFeed(){try{const response=await fetch(new URL(MEDIA_FEED_PATH,document.baseURI),{cache:'no-store'});if(!response.ok)throw new Error('unavailable');const feed=await response.json();if(!feed||!Array.isArray(feed.news)||!Array.isArray(feed.results)||!feed.match||typeof feed.match!=='object')throw new Error('invalid');try{localStorage.setItem(MEDIA_CACHE_KEY,JSON.stringify(feed))}catch{}return{feed,cached:false}}catch{try{const feed=JSON.parse(localStorage.getItem(MEDIA_CACHE_KEY)||'null');if(feed&&Array.isArray(feed.news)&&Array.isArray(feed.results)&&feed.match)return{feed,cached:true}}catch{}return{feed:{news:[],results:[],match:{},newsStatus:'unavailable',matchStatus:'unavailable'},cached:true}}}
function teamNode(team){const box=document.createElement('div');box.className='match-side'+(team.side==='away'?' away':'');if(team.crest){const img=document.createElement('img');img.src=safeUrl(team.crest)||'';img.alt='';img.loading='lazy';img.onerror=()=>img.replaceWith(teamFallback(team.name));box.append(img)}else box.append(teamFallback(team.name));const name=document.createElement('span');name.className='match-team-name';name.textContent=team.name||'Team TBC';box.append(name);return box}
function teamFallback(name){const node=document.createElement('span');node.className='team-fallback';node.textContent=(name||'FC').split(/\s+/).slice(0,2).map(x=>x[0]).join('').toUpperCase();return node}
function matchPhase(item){if(['LIVE','IN_PLAY','PAUSED','EXTRA_TIME','PENALTIES'].includes(item.status))return'live';if(item.status==='FINISHED')return'finished';return'upcoming'}
function startCountdown(node,kickoffValue,status){
  const kickoff=Date.parse(kickoffValue);if(!Number.isFinite(kickoff))return;
  const update=()=>{const remaining=kickoff-Date.now();if(remaining<=0){node.textContent=status==='live'?'MATCH IN PROGRESS':'KICK-OFF PASSED · AWAITING VERIFIED STATUS';return}const days=Math.floor(remaining/86400000);const hours=Math.floor(remaining%86400000/3600000);const minutes=Math.floor(remaining%3600000/60000);const seconds=Math.floor(remaining%60000/1000);node.textContent=`${days?`${days}D `:''}${String(hours).padStart(2,'0')}:${String(minutes).padStart(2,'0')}:${String(seconds).padStart(2,'0')} TO KICK-OFF`};
  update();window.setInterval(update,1000);
}
function renderMatch(feed){
  const target=document.getElementById('match-content');
  if(!target)return;
  target.replaceChildren();
  const match=feed.match||{};
  if(match.next){
    const item=match.next;
    const card=document.createElement('div');card.className='match-card';
    const top=document.createElement('div');top.className='match-card-topline';
    const competition=document.createElement('span');competition.className='match-competition';competition.textContent=item.competition||'Competition';
    const phase=matchPhase(item);const label=document.createElement('span');label.className='match-live-label'+(phase==='live'?' is-live':'');label.textContent=phase==='live'?'● LIVE':phase==='finished'?'FULL TIME':'NEXT MATCH';top.append(competition,label);
    const teams=document.createElement('div');teams.className='match-mainline';
    teams.append(teamNode({...item.home,side:'home'}));
    const versus=document.createElement('span');versus.className='match-vs';versus.textContent='VS';
    teams.append(versus,teamNode({...item.away,side:'away'}));
    const info=document.createElement('div');info.className='match-date-line';
    const date=dateText(item.utcDate,{weekday:'short',day:'2-digit',month:'short',year:'numeric'});
    const time=dateText(item.utcDate,{hour:'2-digit',minute:'2-digit',timeZoneName:'short'});
    [[date],[time],[item.venue||'Venue not confirmed'],[item.home?.id===86?'HOME':'AWAY']].forEach(([value])=>{if(value){const span=document.createElement('span');span.textContent=value;info.append(span)}});
    card.append(top,teams,info);
    if(phase==='upcoming'){const timer=document.createElement('div');timer.className='match-countdown';timer.setAttribute('aria-live','off');startCountdown(timer,item.utcDate,item.status);card.append(timer)}
    if(phase==='live'){const live=document.createElement('div');live.className='match-live-status';live.textContent='LIVE NOW · STATUS FROM FOOTBALL-DATA.ORG';card.append(live)}
    target.append(card);
  }else{
    const empty=document.createElement('div');empty.className='match-unavailable';
    const text=document.createElement('p');text.textContent=feed.matchStatus==='unconfigured'?'Verified match information is temporarily unavailable.':'No confirmed upcoming fixture is available right now.';empty.append(text);
    const link=document.createElement('a');link.href='https://www.realmadrid.com/en-US/football/first-team/fixtures';link.target='_blank';link.rel='noopener noreferrer';link.textContent='Open Real Madrid official fixtures';empty.append(link);target.append(empty);
  }
  const results=Array.isArray(feed.results)?feed.results.slice(0,3):[];
  if(results.length){
    const recent=document.createElement('div');recent.className='match-recent';
    results.forEach(result=>{
      const resultCard=document.createElement('article');resultCard.className='result-card';
      const meta=document.createElement('div');meta.className='result-card-top';
      const comp=document.createElement('span');comp.textContent=result.competition||'Match';
      const dateNode=document.createElement('span');dateNode.textContent=dateText(result.utcDate,{day:'2-digit',month:'short'});meta.append(comp,dateNode);
      const score=document.createElement('div');score.className='result-card-score';
      const home=document.createElement('div');home.className='result-team';if(result.home?.crest){const logo=document.createElement('img');logo.src=safeUrl(result.home.crest)||'';logo.alt='';logo.loading='lazy';logo.onerror=()=>logo.remove();home.append(logo)}const homeName=document.createElement('span');homeName.textContent=result.home?.shortName||result.home?.name||'';home.append(homeName);
      const hs=document.createElement('strong');hs.textContent=String(result.score.home);
      const as=document.createElement('strong');as.textContent=String(result.score.away);
      const away=document.createElement('div');away.className='result-team';if(result.away?.crest){const logo=document.createElement('img');logo.src=safeUrl(result.away.crest)||'';logo.alt='';logo.loading='lazy';logo.onerror=()=>logo.remove();away.append(logo)}const awayName=document.createElement('span');awayName.textContent=result.away?.shortName||result.away?.name||'';away.append(awayName);
      score.append(home,hs,document.createTextNode(':'),as,away);
      const status=document.createElement('div');status.className='result-card-label';status.textContent='Full time';
      resultCard.append(meta,score,status);recent.append(resultCard);
    });
    target.append(recent);
  }
  const updated=document.getElementById('match-updated');
  const matchStamp=feed.matchUpdatedAt||((feed.matchStatus==='ok'||feed.matchStatus==='empty')?feed.updatedAt:null);
  if(updated&&matchStamp){updated.hidden=false;updated.textContent=(feed.matchStatus==='ok'?'MATCH DATA UPDATED':'LAST VERIFIED MATCH DATA')+' '+String.fromCharCode(0x00b7)+' '+dateText(matchStamp,{day:'2-digit',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit'})}
}
function newsFallbackTheme(item,index){const key=((item.url||'')+' '+(item.title||'')).toLowerCase();if(/samitier|archivo|archive/.test(key))return'archive';if(/alaves|alavés|fixture|match/.test(key))return'match';if(/guler|güler|suarez|suárez|player/.test(key))return'player';return['editorial-a','editorial-b','editorial-c'][index%3]}
function setNewsFallback(art,item,index){const theme=newsFallbackTheme(item,index);art.classList.add('news-art-fallback');art.dataset.theme=theme;const tag=document.createElement('span');tag.className='news-art-label';tag.textContent=theme==='archive'?'CLUB ARCHIVE':theme==='match'?'MATCH COVERAGE':theme==='player'?'PLAYER FOCUS':'EDITORIAL STORY';art.replaceChildren(tag)}
function renderNews(feed,cached){const grid=document.getElementById('news-grid');const empty=document.getElementById('news-empty');if(!grid||!empty)return;const articles=(feed.news||[]).filter(item=>safeUrl(item.url)&&item.title&&item.publishedAt).slice(0,6);grid.replaceChildren(...articles.map((item,index)=>{const card=document.createElement('a');card.className='news-card';card.href=safeUrl(item.url);card.target='_blank';card.rel='noopener noreferrer';const art=document.createElement('div');art.className='news-art';const articleImage=safeUrl(item.image);if(articleImage){const img=document.createElement('img');img.className='news-image';img.src=articleImage;img.alt='';img.loading='lazy';img.decoding='async';img.onerror=()=>setNewsFallback(art,item,index);art.append(img)}else setNewsFallback(art,item,index);card.append(art);const copy=document.createElement('div');copy.className='news-card-copy';const source=document.createElement('div');source.className='news-source';const publisher=document.createElement('span');publisher.textContent=item.source||'Sports news';const arrow=document.createElement('span');arrow.textContent=String.fromCharCode(0x2197);source.append(publisher,arrow);const title=document.createElement('h3');title.textContent=item.titleEn||'English headline temporarily unavailable';const date=document.createElement('time');date.className='news-date';date.dateTime=item.publishedAt;date.textContent=dateText(item.publishedAt);copy.append(source,title,date);card.append(copy);return card}));empty.hidden=articles.length>0;const status=document.getElementById('news-status');if(status&&!articles.length)status.textContent=feed.newsStatus==='unavailable'?'The news feed is temporarily unavailable. No unverified stories are shown.':'Verified articles will appear here when the publisher feed is available.';const updated=document.getElementById('news-updated');const newsStamp=feed.newsUpdatedAt||((feed.newsStatus==='ok'||feed.newsStatus==='empty')?feed.updatedAt:null);if(updated&&newsStamp){updated.hidden=false;updated.textContent=(feed.newsStatus==='stale'?'LAST SUCCESSFUL NEWS FEED':cached?'CACHED UPDATE':'NEWS UPDATED')+' '+String.fromCharCode(0x00b7)+' '+dateText(newsStamp,{day:'2-digit',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit'})}}
async function renderEditorialFeed(){const{feed,cached}=await loadEditorialFeed();renderMatch(feed);renderNews(feed,cached)}
renderEditorialFeed();

// Defer the official X embed until the social area is close to the viewport.
const socialLive=document.getElementById('social-live');
if(socialLive&&'IntersectionObserver'in window){
  const socialObserver=new IntersectionObserver(entries=>{
    if(!entries.some(entry=>entry.isIntersecting))return;
    socialObserver.disconnect();
    if(document.querySelector('script[data-x-widgets]'))return;
    const widget=document.createElement('script');widget.src='https://platform.twitter.com/widgets.js';widget.async=true;widget.charset='utf-8';widget.dataset.xWidgets='true';
    widget.onerror=()=>{const slot=document.getElementById('x-timeline-slot');if(slot)slot.classList.add('embed-unavailable')};
    document.body.append(widget);
  },{rootMargin:'220px'});
  socialObserver.observe(socialLive);
}

