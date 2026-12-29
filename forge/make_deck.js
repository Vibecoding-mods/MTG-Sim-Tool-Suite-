// Convert a pasted `N Card` deck list (commander first) into the mtg-tts JSON deck format. Same order as the text file, so
// two lists that differ in one line keep every other card at the same library position (same seed = same shuffle).
//   node make_deck.js "<in.txt>" <out.json> <id>
const fs = require("fs");
const [, , inFile, outFile, id] = process.argv;
const lines = fs.readFileSync(inFile, "utf8").split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
const cards = [];
for (const l of lines) {
  const m = /^(\d+)\s+(.+)$/.exec(l); if (!m) throw new Error("bad line: " + l);
  let name = m[2];
  if (name === "Sink into Stupor // Soporific Springs") name = "Sink into Stupor"; // MDFC: front-face name only
  cards.push({ name, count: +m[1] });
}
const total = cards.reduce((a, c) => a + c.count, 0);
if (total !== 100) throw new Error("deck has " + total + " cards, expected 100");
fs.writeFileSync(outFile, JSON.stringify({ id, label: id, commander: cards[0].name, format: "commander", cards }, null, 1));
console.log(outFile, total, "cards, commander", cards[0].name);
