// Teste do calculo de PA da Central (bloco PA-CALC do calibra.html).
// Uso: node features/nivela_web/dev-mock/test_pa.js [dados.json de uma varredura real]
const fs = require("fs"), path = require("path"), assert = require("assert");
const html = fs.readFileSync(path.join(__dirname, "..", "calibra.html"), "utf8");
const bloco = html.match(/\/\/ PA-CALC-INICIO[\s\S]*?\/\/ PA-CALC-FIM/);
assert(bloco, "bloco PA-CALC nao encontrado no calibra.html");
const {paErro, paAnalisa} = new Function([bloco[0], "return {paErro, paAnalisa};"].join(String.fromCharCode(10)))();

// sinal sintetico: pressao = atraso de 1a ordem (tau) sobre v + k*dv/dt. O PA certo e k = tau.
const FS = 1280, TAU = 0.05;
function onda(k, atraso){
  const v = t => { t -= atraso; return t < 0.2 ? 1 : t < 1.25 ? 6 : t < 2.65 ? 1 : 0; };
  const liso = t => { let s = 0; for (let i = 0; i < 20; i++) s += v(t - i/1000); return s/20; };
  const w = []; let p = liso(-0.5);
  for (let n = -FS/2; n < 3*FS; n++) {
    const t = n/FS, u = liso(t) + k * (liso(t) - liso(t - 1/FS)) * FS;
    p += (u - p) / (TAU * FS);
    if (n >= 0) w.push(Math.round(500000 + 30000*p + (Math.random() - .5)*2000));
  }
  return w;
}
const varre = (ks, atraso) => [0,1,2,3].flatMap(rep => ks.map(k => ({k, rep, w: onda(k, atraso)})));

for (const atraso of [0, -0.15, 0.4]) {          // a latencia da leitura varia na impressora
  const r = paAnalisa(varre([0, .02, .04, .06, .08, .1], atraso));
  // folga 0,007: neste modelo o metodo le ~0,005 abaixo (janela de 0,4 s corta a cauda)
  assert(Math.abs(r.pa - TAU) <= 0.007, "atraso " + atraso + ": pa " + r.pa + " " + r.motivo);
}
assert.strictEqual(paAnalisa(varre([0, .01, .02], 0)).pa, null, "sem cruzamento nao pode dar valor");
assert.strictEqual(paErro(new Array(3840).fill(500000)), null, "sinal parado nao pode dar erro");

if (process.argv[2]) {
  const r = paAnalisa(JSON.parse(fs.readFileSync(process.argv[2], "utf8")));
  console.log("dados reais:", r.pa, r.faixa, r.pontos.map(p => p[0] + ":" + p[1].toFixed(1)).join(" "));
  assert(r.pa >= 0.045 && r.pa <= 0.056, "dados reais fora do conferido na peca (0,045-0,055)");
}
console.log("ok");
