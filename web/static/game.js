import {select, linkHorizontal} from './vendor/d3.js';

const $ = id => document.getElementById(id);
const symbols = {friendly:'✓', enemy:'×', neutral:'–', assassin:'☠'};
const colors = {friendly:'#85e0b0', enemy:'#ff9e86', neutral:'#e0e0d6', assassin:'#243832'};
const params = new URLSearchParams(location.search);
const names = {greedy:'Greedy', balanced:'Balanced', strict:'Strict margin'};
const descriptions = {
  greedy:'Maximise friendly strength. This strategy ignores penalties.',
  balanced:'Reward strong friendly links and deduct penalties for risks.',
  strict:'Apply Balanced rules and require every target to outweigh every non-friendly card, including neutrals, using raw weights.'
};
let strategy = Object.hasOwn(names, params.get('strategy')) ? params.get('strategy') : 'balanced';
const fmt = value => String(Number(value.toFixed(3)));
let seed, game, guesses, result, weights, active, pending = false;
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

async function start(number, mode = strategy, settings = vocabulary) {
  if (pending) return;
  pending = true;
  errorMessage();
  try {
    settings ??= await initialVocabulary();
    const data = await request({seed:number, strategy:mode}, settings);
    clearTimeout(timer);
    revision++;
    game = data;
    seed = number;
    guesses = [];
    result = null;
    strategy = active = mode;
    for (const button of $('strategies').children)
      button.setAttribute('aria-pressed',button.dataset.mode === strategy);
    $('clue-label').textContent = names[strategy] + ' clue';
    weights = {...game.defaults};
    vocabulary = settings;
    $('vocab').hidden = false;
    $('vocab').textContent = 'Vocabulary · ' + graphSize(settings).toLocaleString('en-US') + ' ▾';
    $('vocab').title = settings.pool + ' board words, ' + settings.links + ' links of weight ≥ ' + settings.floor;
    const query = new URLSearchParams({seed, strategy, ...settings});
    history.replaceState(null, '', '?' + query);
    $('seed').textContent = 'Board #' + seed;
    $('word').textContent = game.clue;
    $('word').style.fontSize = game.clue.length > 7 ? (7 / game.clue.length) + 'em' : '';
    $('count').textContent = game.k;
    $('prompt').hidden = true;
    $('strategies').hidden = false;
    $('lab').hidden = $('legend').hidden = true;
    $('board').replaceChildren(...game.words.map(word => {
      const card = document.createElement('button');
      card.className = 'card';
      card.style.setProperty('--size', 158 / word.length + 'cqi');
      card.innerHTML = '<strong>' + word + '</strong><i></i><em></em>';
      card.onclick = () => {
        if (result || pending) return;
        if (guesses.includes(word)) guesses = guesses.filter(w => w !== word);
        else if (guesses.length < game.k) guesses.push(word);
        updateSelection();
      };
      return card;
    }));
    updateSelection();
    window.scrollTo(0,0);
  } catch (e) { errorMessage(e); }
  finally { pending = false; }
}

function updateSelection() {
  const full = guesses.length === game.k;
  $('progress').textContent = guesses.length + ' of ' + game.k + ' selected';
  $('confirm').disabled = !full;
  $('confirm').innerHTML = (game.k === 1 ? 'Confirm guess' : 'Confirm guesses') + ' <span>→</span>';
  Array.from($('board').children).forEach((card,i) => {
    const selected = guesses.includes(game.words[i]);
    card.setAttribute('aria-pressed',selected);
    card.disabled = full && !selected;
    card.querySelector('i').textContent = selected ? '✓' : '';
  });
}

$('confirm').onclick = async () => {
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
    Array.from($('board').children).forEach((card,i) => {
      const word = game.words[i], role = result.roles[word];
      card.disabled = true;
      card.style.animationDelay = i * 12 + 'ms';
      card.classList.add('revealed',role);
      if (guesses.includes(word)) card.classList.add('picked');
      card.querySelector('i').textContent = symbols[role];
      card.querySelector('em').textContent = result.targets.includes(word) ? '★' : '';
      card.setAttribute('aria-label', word + ', ' + role + (result.targets.includes(word) ? ', target' : ''));
    });
    $('lab').hidden = $('legend').hidden = false;
    sliders();
    compare();
  } catch (e) { errorMessage(e); }
  finally { pending = false; }
};

function sliders() {
  $('sliders').replaceChildren(...Object.keys(weights).map(key => {
    const label = document.createElement('label');
    label.innerHTML = key[0].toUpperCase() + key.slice(1) +
      ' <output>' + weights[key] + '</output><input type="range" min="0" max="' +
      game.limits[key] + '" value="' + weights[key] + '">';
    label.querySelector('input').oninput = event => {
      weights[key] = Number(event.target.value);
      label.querySelector('output').value = weights[key];
      rescore();
    };
    return label;
  }));
}

function rescore() {
  const current = ++revision;
  clearTimeout(timer);
  $('stats').textContent = 'Recalculating…';
  timer = setTimeout(async () => {
    try {
      const updated = await request({seed, strategy, guesses, penalties:weights});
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
  if (active === 'balanced' && base && greedy) {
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
  $('performance').replaceChildren(...['full','reverse'].map(method => {
    const row = document.createElement('tr');
    const ms = data[method + '_ms'];
    const fraction = ms / Math.max(data.full_ms, data.reverse_ms, 0.000001);
    row.innerHTML = '<th>' + (method === 'full' ? 'Full scan' : 'Reverse') + '</th><td>' +
      result[method + '_words'] + '</td><td>' + result[method + '_edges'] +
      '</td><td><div style="--width:' + fraction * 100 + '%">' + ms.toFixed(3) + ' ms</div></td>';
    return row;
  }));
  $('speed').textContent = names[active] + ' · Same ' + data.legal + ' legal pairs';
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
    start(seed,strategy,settings);
};
$('reset').onclick = () => { weights = {...game.defaults}; sliders(); rescore(); };
$('help').onclick = () => $('rules').showModal();
$('next').onclick = () => start((Number(seed || 0) + 1 + Math.floor(Math.random()*999999)) % 1000000);
$('seed').onclick = () => {
  $('jump').querySelector('input').value = seed;
  $('chooser').showModal();
};
$('jump').onsubmit = e => {
  e.preventDefault();
  $('chooser').close();
  start(Number($('jump').querySelector('input').value));
};
for (const [mode, title] of Object.entries(names)) {
  const button = document.createElement('button');
  button.dataset.mode = mode;
  button.textContent = title;
  button.title = descriptions[mode];
  button.onclick = () => { if (mode !== strategy) start(seed,mode); };
  $('strategies').append(button);
}
const initial = Number(params.get('seed'));
start(Number.isInteger(initial) && initial >= 0 && initial <= 999999 ? initial : 0);
