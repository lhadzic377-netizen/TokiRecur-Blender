import { decide, tidy } from './answer.js';

const $ = (id) => document.getElementById(id);
const stage = $('stage'), form = $('ask'), input = $('question'), button = $('submit');
const hint = $('hint'), asked = $('asked'), answer = $('answer'), loading = $('loading');
const calmHint = hint.textContent;
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

let horse = null;
let busy = false;

async function ask(question) {
  busy = true;
  button.setAttribute('aria-disabled', 'true');
  asked.classList.remove('on');
  answer.classList.remove('on');
  await wait(asked.textContent ? 170 : 0);
  answer.textContent = '';
  asked.textContent = question;
  requestAnimationFrame(() => asked.classList.add('on'));

  const verdict = decide(question);
  horse?.consider();
  await wait(850);
  const done = horse ? horse.answer(verdict) : wait(0);
  // he gets the first word in: the text follows the first full nod or shake
  await wait(horse ? 950 : 0);
  answer.textContent = verdict === 'yes' ? 'Yes.' : 'No.';
  requestAnimationFrame(() => answer.classList.add('on'));
  await done;
  button.removeAttribute('aria-disabled');
  busy = false;
}

function setHint(text, warn) {
  hint.textContent = text;
  hint.classList.toggle('warn', warn);
  input.toggleAttribute('aria-invalid', warn);
}

form.addEventListener('submit', (e) => {
  e.preventDefault();
  if (busy) return;
  const q = input.value.trim().replace(/\s+/g, ' ');
  if (!tidy(q)) {
    setHint('Type a question first, then ask him.', true);
    input.focus();
    return;
  }
  setHint(calmHint, false);
  if (matchMedia('(pointer: coarse)').matches) input.blur();
  else input.select();
  ask(q);
});

input.addEventListener('input', () => setHint(calmHint, false));
input.addEventListener('focus', () => horse?.listen(true));
input.addEventListener('blur', () => horse?.listen(false));

try {
  const { createHorse } = await import('./horse.js');
  horse = await createHorse($('horse'), (part) => {
    loading.textContent = `Fetching the horse, ${Math.round(part * 100)}%`;
  });
  stage.classList.add('ready');
  loading.textContent = '';
  if (document.activeElement === input) horse.listen(true);
} catch (err) {
  console.error(err);
  stage.classList.add('failed');
  loading.textContent = 'The horse could not be drawn in this browser. He can still answer in words.';
}
