import {select, linkHorizontal} from './vendor/d3.js';

const $ = id => document.getElementById(id);
const symbols = {friendly:'✓', enemy:'×', neutral:'–', assassin:'☠'};
const colors = {friendly:'#85e0b0', enemy:'#ff9e86', neutral:'#e0e0d6', assassin:'#243832'};
const params = new URLSearchParams(location.search);
const names = {greedy:'Greedy', searched:'Searched'};
const descriptions = {
  greedy:'Maximise friendly strength. This strategy ignores penalties.',
  searched:'Reward strong friendly links and deduct penalties for risks.',
};
let strategy = Object.hasOwn(names, params.get('strategy')) ? params.get('strategy') : 'searched';
const fmt = value => String(Number(value.toFixed(3)));
let seed, game, guesses, result, factor, active, pending = false;
let catalog, vocabulary;

function graphSize({floor, links}) {
  return catalog.histograms[links].reduce(
    (total, [weight, count]) => weight >= floor ? total + count : total, catalog.base);
}

async function initialVocabulary() {
  const response = await fetch('/api/vocabulary');
  if (!response.ok) throw Error('Could not load the vocabulary rules.');
  catalog = await response.json();
  let floor = Number(params.get('floor'));
  const links = Number(params.get('links'));
  const pool = Number(params.get('pool'));
  // Old size links use the closest attainable count without splitting ties.
  if (!params.has('floor') && params.has('size')) {
    const size = Number(params.get('size'));
    let total = graphSize({floor:1, links:2});
    if (Number.isInteger(size) && size >= catalog.base && size <= total) {
      let distance = Infinity;
      for (const [weight, count] of [...catalog.histograms[2], [11, 0]]) {
        if (Math.abs(total - size) < distance) {
          floor = weight;
          distance = Math.abs(total - size);
        }
        total -= count;
      }
    }
  }
  return {
    floor: floor >= 1 && floor <= 11 ? floor : 2,
    links: Object.hasOwn(catalog.histograms, links) ? links : 2,
    pool: [70,100,140].includes(pool) ? pool : 100
  };
}
let revision = 0, timer;

async function request(payload, settings = vocabulary) {
  payload = {...payload, ...settings};
  const response = await fetch('/api/turn', {
    method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(payload)
  });
  const data = await response.json();
  if (!response.ok) throw Error(data.error);
  return data;
}

function errorMessage(error) {
  $('error').hidden = !error;
  $('error').textContent = error?.message || '';
}

let solo = params.get('mode') !== 'single';
let moves = [], review = 0;

function restart(number, mode = strategy, settings = vocabulary, full = solo) {
  if (solo && moves.length && !game.outcome && !window.confirm('Restart and lose this match’s progress?')) return;
  return start(number, mode, settings, full);
}

async function start(number, mode = strategy, settings = vocabulary, full = solo, actions = []) {
  if (pending) return;
  pending = true;
  errorMessage();
  try {
    settings ??= await initialVocabulary();
    const data = await request({seed:number, strategy:mode, ...(full ? {moves:actions} : {})}, settings);
    clearTimeout(timer);
    revision++;
    const known = actions.length && game?.revealed;
    game = data;
    seed = number;
    solo = full;
    moves = actions;
    guesses = [];
    result = null;
    strategy = active = mode;
    $('match').setAttribute('aria-pressed',solo);
    $('single').setAttribute('aria-pressed',!solo);
    for (const button of $('strategies').children)
      button.setAttribute('aria-pressed',button.dataset.mode === strategy);
    $('clue-label').textContent = names[strategy] + ' clue';
    factor = 1;
    vocabulary = settings;
    $('vocab').hidden = false;
    $('vocab').textContent = 'Vocabulary · ' + graphSize(settings).toLocaleString('en-US') + ' ▾';
    $('vocab').title = settings.pool + ' board words, ' + settings.links + ' links of weight ≥ ' + settings.floor;
    const query = new URLSearchParams({seed, strategy, ...settings});
    if (!solo) query.set('mode','single');
    history.replaceState({moves}, '', '?' + query);
    $('seed').textContent = 'Board #' + seed;
    $('word').textContent = game.clue;
    $('word').style.fontSize = game.clue.length > 7 ? (7 / game.clue.length) + 'em' : '';
    $('count').textContent = game.k;
    $('count').hidden = false;
    delete $('ticket').dataset.outcome;
    $('prompt').hidden = true;
    $('strategies').hidden = false;
    $('lab').hidden = $('legend').hidden = true;
    $('race').hidden = $('status').hidden = $('review-label').hidden = !solo;
    $('log').hidden = !solo || !actions.length;
    $('board').replaceChildren(...game.words.map(word => {
      const card = document.createElement('button');
      card.className = 'card';
      if (known && known[word]) card.style.animation = 'none';
      card.style.setProperty('--size', 158 / word.length + 'cqi');
      card.innerHTML = '<strong>' + word + '</strong><i></i><em></em>';
      card.onclick = () => {
        if (result || pending || game.outcome) return;
        if (guesses.includes(word)) guesses = guesses.filter(w => w !== word);
        else if (solo) guesses = [word];
        else if (guesses.length < game.k) guesses.push(word);
        updateSelection();
      };
      return card;
    }));
    updateSelection();
    if (solo) renderMatch();
    if (!actions.length) window.scrollTo(0,0);
  } catch (e) { errorMessage(e); }
  finally { pending = false; }
}

function updateSelection() {
  const full = guesses.length === (solo ? 1 : game.k);
  if (!solo) $('progress').textContent = guesses.length + ' of ' + game.k + ' selected';
  $('confirm').disabled = !full;
  $('confirm').innerHTML = (solo || game.k === 1 ? 'Confirm guess' : 'Confirm guesses') + ' <span>→</span>';
  Array.from($('board').children).forEach((card,i) => {
    const word = game.words[i];
    if (game.revealed?.[word]) return;
    const selected = guesses.includes(word);
    card.setAttribute('aria-pressed',selected);
    card.disabled = !solo && full && !selected;
    card.querySelector('i').textContent = selected ? '✓' : '';
  });
}

function reveal(roles, picks, targets) {
  Array.from($('board').children).forEach((card,i) => {
    const word = game.words[i], role = roles[word];
    if (!role) return;
    card.disabled = true;
    card.removeAttribute('aria-pressed');
    card.classList.add('revealed',role);
    card.classList.toggle('picked',picks.includes(word));
    card.querySelector('i').textContent = symbols[role];
    card.querySelector('em').textContent = targets.includes(word) ? '★' : '';
    card.setAttribute('aria-label', word + ', ' + role + (targets.includes(word) ? ', target' : ''));
  });
}

function renderMatch() {
  const {rounds, outcome, revealed} = game;
  const current = rounds.at(-1);
  function score(role, total, label, track) {
    const n = Object.values(revealed).filter(r => r === role).length;
    $(label).textContent = n + '/' + total;
    $(track).replaceChildren(...Array.from({length:total},(_,i) => {
      const pip = document.createElement('i');
      if (i < n) pip.className = 'filled';
      return pip;
    }));
  }
  score('friendly',9,'ours','agents');
  score('enemy',8,'theirs','opponents');
  $('round').textContent = 'Turn ' + rounds.length;
  $('rounds').replaceChildren(...rounds.map((r,i) => {
    const row = document.createElement('li');
    const title = document.createElement('b');
    title.textContent = r.clue + ' · ' + r.k;
    const picks = r.picks.map(w => symbols[revealed[w]] + ' ' + w).join(', ');
    row.append(title, picks || (i === rounds.length - 1 && !outcome ? 'In play' : 'Passed'),
      r.rival ? '   ·   Rival took ' + r.rival : '');
    return row;
  }));
  $('pass').hidden = !!outcome;
  $('strategies').hidden = !!moves.length;
  $('prompt').hidden = !moves.length;
  $('prompt').textContent = names[strategy] + ' · ' + (outcome ? 'Final board' : 'Find your agents');
  reveal(game.roles || revealed, [], []);
  const last = moves.at(-1);
  const previous = current.picks.length || outcome ? current : rounds.at(-2);
  const feedback = last ? last + ' · ' + revealed[last] + '. ' : '';
  $('notice').textContent = feedback + (previous?.rival ? 'Rival took ' + previous.rival + '. ' : '') +
    (!current.k ? 'No direct clue qualifies. Pass or try one guess from earlier clues.' :
      !moves.length ? 'Find 9 agents before the rival finds 8. Pick one card at a time.' :
      !current.picks.length ? 'New clue!' :
      current.picks.length === game.k ? 'Take one extra guess or end your turn.' :
      'Keep guessing or end your turn.');
  $('progress').textContent = !game.k ? 'One optional guess' : current.picks.length === game.k ? 'Bonus guess!' :
    current.picks.length + ' of ' + game.k + ' found';
  if (!outcome) return;
  $('ticket').dataset.outcome = outcome;
  $('clue-label').textContent = 'Game over · ' + rounds.length + (rounds.length === 1 ? ' turn' : ' turns');
  $('word').textContent = {win:'You win!',rival:'Rival wins',assassin:'Assassin!'}[outcome];
  $('word').style.fontSize = '';
  $('count').hidden = true;
  $('progress').textContent = {win:'All 9 agents found',rival:'Rival found all 8',assassin:'Mission failed'}[outcome];
  $('confirm').disabled = false;
  $('confirm').textContent = 'Review game ↓';
  $('notice').textContent = feedback + (current.rival ? 'Rival took ' + current.rival + '. ' : '') + 'Review any turn or start a new board.';
  $('review').replaceChildren(...rounds.map((r,i) => new Option((i+1) + ' · ' + r.clue + ' · ' + r.k,i)));
  review = 0;
  $('legend').hidden = false;
  $('legend').firstChild.textContent = 'All roles revealed ';
}

function analysisRequest() {
  return request({seed,strategy,factor,...(solo ? {moves,review} : {guesses})});
}

async function inspect(index) {
  if (pending) return;
  pending = true;
  clearTimeout(timer);
  revision++;
  errorMessage();
  const previous = review;
  review = index;
  $('lab').hidden = true;
  try {
    result = await analysisRequest();
    reveal(game.roles,game.rounds[index].picks,result.targets);
    $('legend').firstChild.textContent = 'Turn ' + (index + 1) + ' · ★ Target · Purple outline = your pick ';
    $('lab').hidden = false;
    sliders();
    compare();
    $('lab').scrollIntoView();
  } catch (e) {
    review = previous;
    errorMessage(e);
    window.scrollTo(0,0);
  } finally {
    $('review').value = review;
    pending = false;
  }
}
$('review').onchange = e => inspect(Number(e.target.value));
$('pass').onclick = () => start(seed,strategy,vocabulary,true,[...moves,null]);
$('match').onclick = () => { if (!solo) restart(seed,strategy,vocabulary,true); };
$('single').onclick = () => { if (solo) restart(seed,strategy,vocabulary,false); };

$('confirm').onclick = async () => {
  if (solo && !game.outcome) return start(seed,strategy,vocabulary,true,[...moves,guesses[0]]);
  if (solo && $('lab').hidden) return inspect(review);
  if (result) return $('lab').scrollIntoView();
  if (pending) return;
  pending = true;
  errorMessage();
  try {
    result = await request({seed, strategy, guesses});
    const hits = guesses.filter(w => result.roles[w] === 'friendly').length;
    const lost = guesses.some(w => result.roles[w] === 'assassin');
    $('progress').textContent = lost ? 'Assassin found!' : hits === game.k ? 'Perfect turn!' : 'So close!';
    $('prompt').hidden = false;
    $('strategies').hidden = true;
    $('prompt').textContent = hits + ' of ' + game.k + ' friendly · Your picks in purple';
    $('confirm').innerHTML = 'Explore clues <span>↓</span>';
    reveal(result.roles, guesses, result.targets);
    $('legend').firstChild.textContent = '★ Intended target ';
    $('lab').hidden = $('legend').hidden = false;
    sliders();
    compare();
  } catch (e) { errorMessage(e); }
  finally { pending = false; }
};

function sliders() {
  const values = [...game.factors].reverse();
  const input = $('factor');
  input.max = values.length - 1;
  input.value = values.indexOf(factor);
  function display() {
    $('factor-value').textContent = '× ' + factor;
    $('costs').textContent = 'Assassin ' + 10*factor + ' · Enemy ' + 2*factor + ' · Neutral ' + factor;
  }
  input.oninput = () => {
    factor = values[input.valueAsNumber];
    display();
    rescore();
  };
  display();
}

function rescore() {
  const current = ++revision;
  clearTimeout(timer);
  $('stats').textContent = 'Recalculating…';
  timer = setTimeout(async () => {
    try {
      const updated = await analysisRequest();
      if (revision !== current) return;
      result = updated;
      compare();
    } catch (e) {
      if (revision === current) $('stats').textContent = 'Update failed. Try Reset.';
    }
  }, 70);
}

function compare() {
  $('choices').replaceChildren(...Object.entries(names).map(([key,title]) => {
    const c = result.analyses[key].top[0];
    const button = document.createElement('button');
    button.setAttribute('aria-pressed',key === active);
    button.innerHTML = '<small>' + title + '</small>' + (c ?
      '<strong>' + c.word + ' · ' + c.k + '</strong><b>' + fmt(c.score) + '</b>' +
      '<span>' + c.counted_friendly.join(', ') + '</span>' : '<strong>No legal clue</strong>');
    button.onclick = () => {
      active = key;
      for (const other of $('choices').children) other.setAttribute('aria-pressed',other === button);
      showStrategy();
    };
    return button;
  }));
  showStrategy();
}

function showStrategy() {
  const data = result.analyses[active];
  $('stats').textContent = names[active] + ' · ' + data.legal + ' legal pairs';
  const base = result.penalized;
  const greedy = result.greedy;
  let why = descriptions[active];
  if (active === 'searched' && base && greedy) {
    if (result.greedy_adjusted === null) why += ' The greedy choice fails the target weight rules.';
    else if (base.word !== greedy.word || base.k !== greedy.k) {
      why += ' With penalties, ' + greedy.word + ' · ' + greedy.k + ' scores ' +
        fmt(result.greedy_adjusted) + '.';
      if (Math.abs(base.score - result.greedy_adjusted) < 1e-9)
        why += ' ' + base.word + ' wins on ' + (base.k < greedy.k ? 'fewer targets.' : 'alphabetical order.');
    }
  }
  $('reason').textContent = why;
  $('ranking').replaceChildren(...data.top.map((c,index) => {
    const button = document.createElement('button');
    button.innerHTML = '<span>' + (index + 1) + '</span><strong>' + c.word + ' · ' +
      c.k + '</strong><b>' + fmt(c.score) + '</b>';
    button.onclick = () => {
      for (const item of $('ranking').children) item.setAttribute('aria-pressed',item === button);
      $('formula').textContent = fmt(c.friendly_sum) + ' friendly − ' + fmt(c.assassin_penalty) +
        ' assassin − ' + fmt(c.enemy_penalty) + ' enemy − ' + fmt(c.neutral_penalty) +
        ' neutral = ' + fmt(c.score);
      draw(c);
    };
    return button;
  }));
  $('network').hidden = !data.top.length;
  if (data.top.length) $('ranking').firstChild.click();
  else $('ranking').textContent = 'No eligible clues on this board.';
  const maximum = Math.max(...Object.values(result.analyses).map(a => a.ms), 0.000001);
  $('performance').replaceChildren(...Object.entries(names).map(([key,title]) => {
    const row = document.createElement('tr');
    const ms = result.analyses[key].ms;
    row.innerHTML = '<th>' + title + '</th><td>' + result.full_words + '</td><td>' +
      result.full_edges + '</td><td><div style="--width:' + ms / maximum * 100 + '%">' +
      ms.toFixed(3) + ' ms</div></td>';
    return row;
  }));
}

function draw(clue) {
  const height = Math.max(180,clue.links.length * 58);
  const svg = select('#graph').attr('viewBox','0 0 450 ' + height);
  svg.selectAll('*').remove();
  const curve = linkHorizontal();
  const rows = svg.selectAll('g').data(clue.links).join('g')
    .attr('tabindex',0).attr('role','button').attr('aria-label',d => d.word + ', ' + d.role);
  rows.each(function(d,i) {
    const y = height * (i + .5) / clue.links.length;
    const node = select(this);
    node.append('path').attr('d',curve({source:[142,height/2],target:[273,y]}))
      .attr('fill','none').attr('stroke','#547168').attr('stroke-width',Math.max(1, Math.min(d.weight, 5) * 1.6));
    node.append('rect').attr('x',273).attr('y',y-22).attr('width',175).attr('height',44)
      .attr('rx',11).attr('stroke','#192d29').attr('stroke-width',2).attr('fill',colors[d.role]);
    node.append('text').attr('x',360).attr('y',y).attr('fill',d.role === 'assassin' ? 'white' : '#192d29')
      .text((clue.counted_friendly.includes(d.word) ? '★ ' : '') + d.word);
    node.append('circle').attr('cx',208).attr('cy',(height/2+y)/2).attr('r',14).attr('fill','#fffcf2');
    node.append('text').attr('x',208).attr('y',(height/2+y)/2).style('font-size','12px').text(fmt(Math.min(5,d.weight)));
  });
  svg.append('rect').attr('x',2).attr('y',height/2-26).attr('width',140).attr('height',52)
    .attr('rx',13).attr('stroke','#192d29').attr('stroke-width',2).attr('fill','#ffda59');
  svg.append('text').attr('x',72).attr('y',height/2).style('font-size', Math.min(17, 210/(clue.word.length + 4)) + 'px').text(clue.word + ' · ' + clue.k);
  function inspect(event,d) {
    rows.attr('opacity',link => link === d ? 1 : .45);
    const relation = d.relation === 'hand' ? 'manual link' : d.relation.replaceAll('_',' ');
    $('detail').textContent = clue.word + ' → ' + d.word + ' · ' + d.role + ' · ' + relation + ' · weight ' + d.weight + (d.weight > 5 ? ' (scores as 5)' : '');
  }
  rows.on('pointerenter focus click',inspect).on('keydown',(e,d) => {
    if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); inspect(e,d); }
  });
  $('detail').textContent = 'Select a word to inspect its link. ★ marks counted words.';
}

function readVocabulary() {
  return {floor:$('floor').valueAsNumber, links:Number($('links').value), pool:Number($('pool').value)};
}

function previewVocabulary() {
  const settings = readVocabulary();
  const valid = $('floor').validity.valid;
  if (valid) $('floor-range').value = settings.floor;
  for (const button of $('presets').children)
    button.setAttribute('aria-pressed', settings.links === 2 && Number(button.dataset.floor) === settings.floor);
  const total = graphSize(settings);
  $('breakdown').textContent = valid ?
    total.toLocaleString('en-US') + ' words · ' + (total - catalog.base).toLocaleString('en-US') + ' extra clues' :
    'Enter a weight from 1 to 11.';
}
$('vocab').onclick = () => {
  for (const key of ['pool','links','floor']) $(key).value = vocabulary[key];
  previewVocabulary();
  $('vocab-dialog').showModal();
};
$('floor').oninput = $('links').onchange = previewVocabulary;
$('floor-range').oninput = e => {
  $('floor').value = e.target.value;
  previewVocabulary();
};
for (const button of $('presets').children)
  button.onclick = () => {
    $('links').value = 2;
    $('floor').value = button.dataset.floor;
    previewVocabulary();
  };
$('vocab-form').onsubmit = e => {
  e.preventDefault();
  const settings = readVocabulary();
  $('vocab-dialog').close();
  if (Object.keys(settings).some(key => settings[key] !== vocabulary[key]))
    restart(seed,strategy,settings);
};
$('reset').onclick = () => { factor = 1; sliders(); rescore(); };
$('help').onclick = () => $('rules').showModal();
$('next').onclick = () => restart((Number(seed || 0) + 1 + Math.floor(Math.random()*999999)) % 1000000);
$('seed').onclick = () => {
  $('jump').querySelector('input').value = seed;
  $('chooser').showModal();
};
$('jump').onsubmit = e => {
  e.preventDefault();
  $('chooser').close();
  restart(Number($('jump').querySelector('input').value));
};
for (const [mode, title] of Object.entries(names)) {
  const button = document.createElement('button');
  button.dataset.mode = mode;
  button.textContent = title;
  button.title = descriptions[mode];
  button.onclick = () => { if (mode !== strategy) restart(seed,mode); };
  $('strategies').append(button);
}
const initial = Number(params.get('seed'));
start(Number.isInteger(initial) && initial >= 0 && initial <= 999999 ? initial : 0, strategy, vocabulary, solo, (params.has('two_hop') || params.get('strategy') === 'strict') ? [] : history.state?.moves || []);
