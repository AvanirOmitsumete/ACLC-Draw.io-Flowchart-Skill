// Checks that docs/index.html produces byte-identical output to scripts/outline.py.
// Run:  node tests/web_parity.cjs
const fs = require("fs"), path = require("path"), vm = require("vm"), os = require("os");
const { spawnSync } = require("child_process");
const root = path.join(__dirname, "..");
const html = fs.readFileSync(path.join(root, "docs", "index.html"), "utf8");
const grab = (id) => new RegExp('<script id="' + id + '">([\\s\\S]*?)</script>').exec(html)[1];
const Core = vm.runInNewContext(grab("core") + "\nOutlineCore;", {});
const PY = process.env.PYTHON || (process.platform === "win32" ? "python" : "python3");
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "parity-"));

function viaPython(text) {
  const inp = path.join(tmp, "in.txt"), out = path.join(tmp, "out.drawio");
  fs.writeFileSync(inp, text, "utf8");
  if (fs.existsSync(out)) fs.unlinkSync(out);
  const r = spawnSync(PY, ["-I", path.join(root, "scripts", "outline.py"), inp, "-o", out, "--force"], { encoding: "utf8" });
  if (r.status === 0) return { ok: true, xml: fs.readFileSync(out, "utf8") };
  const m = /^.*in\.txt:(\d+): (.*)$/m.exec(r.stderr + r.stdout);
  return { ok: false, line: m ? +m[1] : null, msg: m ? m[2] : (r.stderr + r.stdout).trim() };
}
function viaJs(text) {
  try { return { ok: true, xml: Core.build(text).xml }; }
  catch (e) { if (e.line === undefined) throw e; return { ok: false, line: e.line, msg: e.msg }; }
}
let seed = 12345;
const rnd = (n) => { seed = (seed * 1103515245 + 12345) & 0x7fffffff; return seed % n; };
const WORDS = ["Save", "the", "user", "R&D", "<b>x</b>", "it's", "\"q\"", "record", "a_very_long_identifier_for_the_table_name_here", "check", "Open", "Show", "é", "→"];
const phrase = () => Array.from({ length: 1 + rnd(7) }, () => WORDS[rnd(WORDS.length)]).join(" ");
function genBlock(depth, ind, ids) {
  const out = [], pad = " ".repeat(ind), n = 1 + rnd(4);
  for (let i = 0; i < n; i++) {
    const k = rnd(depth > 2 ? 4 : 6);
    if (k === 0) out.push(pad + "input: " + phrase() + (rnd(3) === 0 ? " #i" + ids.length : ""), ...(rnd(5) === 0 ? [] : []));
    else if (k === 1) { out.push(pad + "process: " + phrase() + (rnd(3) === 0 ? " #p" + ids.length : "")); if (rnd(3) === 0) out.push(pad + "db: " + phrase()); }
    else if (k === 2) out.push(pad + "output: " + phrase());
    else if (k === 3) { out.push(pad + (rnd(2) ? "end: " : "link: ") + phrase()); break; }
    else {
      out.push(pad + "decision: " + phrase());
      out.push(pad + "  yes:", ...genBlock(depth + 1, ind + 4, ids));
      out.push(pad + "  no:", ...genBlock(depth + 1, ind + 4, ids));
    }
  }
  return out;
}
function mutate(lines) {
  const l = lines.slice(), k = rnd(9), i = rnd(l.length);
  if (k === 0) l.splice(i, 1);
  else if (k === 1) l[i] = "\t" + l[i];
  else if (k === 2) l[i] = " " + l[i];
  else if (k === 3) l[i] = l[i].replace(/^(\s*)\w+:/, "$1bogus:");
  else if (k === 4) l.splice(i, 0, (" ".repeat(rnd(5) * 2)) + "-> #" + ["i0", "p1", "nope"][rnd(3)]);
  else if (k === 5) l.splice(i, 0, "  ".repeat(rnd(4)) + "db: " + phrase());
  else if (k === 6) l[i] = l[i].replace(/:.*/, ":");
  else if (k === 7) l.splice(i, 0, "page: " + (rnd(2) ? phrase() : ""));
  else l.splice(i, 0, "  ".repeat(rnd(4)) + ["yes:", "no:", "end: x", "start: s"][rnd(4)] + (rnd(2) ? " z" : ""));
  return l;
}
const cases = [];
for (const f of fs.readdirSync(path.join(root, "examples", "outlines")).sort()) cases.push([f, fs.readFileSync(path.join(root, "examples", "outlines", f), "utf8")]);
for (let i = 0; i < 160; i++) {
  const lines = ["page: Fuzz " + i, "start: " + phrase(), ...genBlock(0, 0, [])];
  if (rnd(4) === 0) lines.push("page: Second", "start: s", "end: e");
  cases.push(["fuzz-valid-" + i, lines.join("\n") + "\n"]);
  if (i % 2 === 0) cases.push(["fuzz-bad-" + i, mutate(lines).join("\n") + "\n"]);
}
// embedded examples must equal the files
const emb = vm.runInNewContext("(" + /const EXAMPLES = (\{[\s\S]*?\n\});\nconst PROMPT/.exec(html)[1] + ")", {});
const files = cases.slice(0, 4).map((c) => c[1]);
const embedded = Object.values(emb);
let fail = 0;
files.forEach((t, i) => { if (t !== embedded[i]) { fail++; console.log("EMBEDDED EXAMPLE DIFFERS from file", i + 1); } });

let okCount = 0, errCount = 0;
for (const [name, text] of cases) {
  const p = viaPython(text), j = viaJs(text);
  const same = p.ok === j.ok && (p.ok ? p.xml === j.xml : p.line === j.line && p.msg === j.msg);
  if (!same) {
    fail++;
    console.log("MISMATCH", name, p.ok ? "py ok" : "py err " + p.line + ": " + p.msg, "|", j.ok ? "js ok" : "js err " + j.line + ": " + j.msg);
    if (p.ok && j.ok) { let k = 0; while (p.xml[k] === j.xml[k]) k++; console.log("  first diff at", k, "\n  py:", p.xml.slice(k - 60, k + 120), "\n  js:", j.xml.slice(k - 60, k + 120)); }
  } else p.ok ? okCount++ : errCount++;
}
console.log(fail ? "FAILED: " + fail : "ok", "- identical results:", okCount, "charts,", errCount, "error cases");
process.exit(fail ? 1 : 0);
