// The same question always gets the same answer, however it is typed.
export function tidy(question) {
  return question.normalize('NFKD').toLowerCase().replace(/[^\p{L}\p{N}]+/gu, ' ').trim();
}

export function decide(question) {
  let h = 0x811c9dc5;
  for (const c of tidy(question) || question) {
    h ^= c.codePointAt(0);
    h = Math.imul(h, 0x01000193);
  }
  h ^= h >>> 15;
  h = Math.imul(h, 0x2c1b3c6d);
  h ^= h >>> 12;
  return (h & 1) === 0 ? 'yes' : 'no';
}
