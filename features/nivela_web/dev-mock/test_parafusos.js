// Teste da regra UNICA do veredito dos parafusos (bloco NIVEL-REGRA do calibra.html),
// conferida contra o _acao_pt do screws_tilt_adjust.py e o _RELATORIO_PARAFUSOS do macro.
// Uso: node features/nivela_web/dev-mock/test_parafusos.js
const fs = require("fs"), path = require("path"), assert = require("assert"), {spawnSync} = require("child_process");
const raiz = path.join(__dirname, "..", "..");
const html = fs.readFileSync(path.join(__dirname, "..", "calibra.html"), "utf8");
const bloco = html.match(/\/\/ NIVEL-REGRA-INICIO[\s\S]*?\/\/ NIVEL-REGRA-FIM/);
assert(bloco, "bloco NIVEL-REGRA nao encontrado no calibra.html");
const {nivelVeredito, nivelRawDeDiff} = new Function(bloco[0] + "\nreturn {nivelVeredito, nivelRawDeDiff};")();

// veredito por minutos de volta: <=3 ok, 4-5 limite, >=6 girar
const esperado = t => t <= 3 ? "ok" : t <= 5 ? "limite" : "girar";
for (let t = 0; t <= 130; t++) {
  const raw = String(Math.floor(t / 60)).padStart(2, "0") + ":" + String(t % 60).padStart(2, "0");
  assert.strictEqual(nivelVeredito(raw), esperado(t), raw);
}
assert.strictEqual(nivelVeredito("00:60"), "girar", "py pode mandar 00:60");
// diff (mm) -> raw: 0,7 mm/volta
assert.strictEqual(nivelRawDeDiff(0.0005), "00:00");
assert.strictEqual(nivelRawDeDiff(-0.035), "00:03");
assert.strictEqual(nivelRawDeDiff(0.7), "01:00");
assert.strictEqual(nivelRawDeDiff(0.6999), "01:00", "rollover de 60 min");

// py: mesmo veredito para os mesmos diffs (inclui os degraus 3,5 e 5,5 min)
const diffs = [];
for (let m = 0; m <= 9; m += 0.25) diffs.push(+(m * 0.7 / 60).toFixed(6), -+(m * 0.7 / 60).toFixed(6));
const pyCod = [
  "import sys, types, importlib.util, json",
  "pkg = types.ModuleType('extras'); pkg.__path__ = []; sys.modules['extras'] = pkg",
  "pr = types.ModuleType('extras.probe'); pr.ProbePointsHelper = object; sys.modules['extras.probe'] = pr; pkg.probe = pr",
  "sp = importlib.util.spec_from_file_location('extras.sta', sys.argv[1]); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)",
  "out = []",
  "for d in json.loads(sys.argv[2]):",
  "    adj = 0 if abs(d) < 0.001 else abs(d) / 0.7",
  "    ft = int(adj); mi = round((adj - ft) * 60, 0)",
  "    out.append(m._acao_pt('CW', ft, mi))",
  "print(json.dumps(out))",
].join("\n");
const py = spawnSync(process.platform === "win32" ? "python" : "python3",
  ["-c", pyCod, path.join(raiz, "screws_tilt_adjust", "screws_tilt_adjust.py"), JSON.stringify(diffs)], {encoding: "utf8"});
if (py.status === 0) {
  const acoes = JSON.parse(py.stdout);
  diffs.forEach((d, i) => {
    const pyVer = acoes[i] === "OK" ? "ok" : /^NO LIMITE/.test(acoes[i]) ? "limite" : "girar";
    assert.strictEqual(nivelVeredito(nivelRawDeDiff(d)), pyVer, "diff " + d + ": py '" + acoes[i] + "'");
  });
} else console.log("aviso: python indisponivel, comparacao com o py pulada\n" + (py.stderr || ""));

// macro: mesmos limiares
const cfg = fs.readFileSync(path.join(raiz, "macros", "nivela_parafusos", "nivela_parafusos.cfg"), "utf8");
assert(/\{% if total <= 3 %\}[\s\S]*?\{% elif total <= 5 %\}[\s\S]*?NO LIMITE/.test(cfg), "macro fora da regra 3/5");
console.log("ok");
