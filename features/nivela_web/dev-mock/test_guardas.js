// Teste das guardas da Central (calibra.html), sem navegador.
// Uso: node features/nivela_web/dev-mock/test_guardas.js
const fs = require("fs"), path = require("path"), assert = require("assert");
const html = fs.readFileSync(path.join(__dirname, "..", "calibra.html"), "utf8").replace(/\r\n/g, "\n");
for (const m of html.matchAll(/<script>([\s\S]*?)<\/script>/g)) new Function(m[1]);   // sintaxe da pagina inteira

// pega do inicio marcado ate o fim do bloco (linha "}" ou "};" sem recuo)
function pega(inicio){
  const i = html.indexOf(inicio);
  assert(i >= 0, "nao achei: " + inicio);
  const fim = /\n\};?\n/g; fim.lastIndex = i;
  const m = fim.exec(html);
  return html.slice(i, m.index + m[0].length);
}
const monta = (codigo, ctx, saida) => new Function(...Object.keys(ctx), codigo + "\nreturn " + saida + ";")(...Object.values(ctx));

(async () => {
  // 1a camada: so libera imprimindo E ja extrudando
  const botoes = [{}, {}], els = {"pc-save": {}};
  const pc = monta(pega("var pcLiberado") + pega("function pcLibera"), {
    document: {querySelectorAll: () => botoes}, $: id => els[id], pcCombo: () => ({ok: true}), zcDispo: true}, "pcLibera");
  for (const [state, filament_used, trava] of [["printing", 0, true], ["paused", 50, true], ["printing", 50, false]]) {
    pc({state, filament_used});
    assert.deepStrictEqual([botoes[0].disabled, els["pc-save"].disabled], [trava, trava], state + " " + filament_used);
  }

  // DXC2: fora da faixa ou janela invertida nao chega no box.cfg
  let posts = 0;
  const salva = monta(pega("const DXC_FAIXAS") + pega("async function dxcSalvar"), {
    ocupado: false, logLinha(){}, setStatus(){}, fbNaoImprimindo: async () => true, confirm: () => true,
    trava(){}, dxcPost: async () => { posts++; }, dxcRestart: async () => {}}, "dxcSalvar");
  const par = (min, max) => [["check_cut_pos_x_min", {value: min}], ["check_cut_pos_x_max", {value: max}]];
  await salva(par("-95", "-5")); await salva(par("-5", "-9.5")); await salva([["Tn_retrude", {value: "18"}]]);
  assert.strictEqual(posts, 0);
  await salva(par("-9.5", "-5.0"));
  assert.strictEqual(posts, 2);

  // SAVE_CONFIG: mesh default parcial pede confirmacao; cancelar nao roda nada
  const cfg = {mesh_min: [5, 5], mesh_max: [345, 345]};
  const mesh = p => async () => ({status: {bed_mesh: {profiles: {default: {mesh_params: p}}}, configfile: {settings: {bed_mesh: cfg}}}});
  const inteiro = {min_x: 5, min_y: 5, max_x: 345, max_y: 345}, parcial = {min_x: 82, min_y: 83, max_x: 268, max_y: 267};
  for (const [p, aceita, roda] of [[inteiro, false, 1], [parcial, false, 0], [parcial, true, 1]]) {
    let rodou = 0;
    const btn = {style: {}};
    monta(pega("async function meshParcial") + pega('$("salvar").onclick = async'), {
      rpc: mesh(p), confirm: () => aceita, $: () => btn, roda: () => { rodou++; }, resetaMotores(){}}, "0");
    await btn.onclick();
    assert.strictEqual(rodou, roda, JSON.stringify(p) + " " + aceita);
  }

  // FIRMWARE_RESTART imprimindo: cancelar o aviso nao manda nada
  let chamou = 0;
  const fw = {};
  monta(pega('$("fwrestart").onclick'), {$: () => fw, pcOn: true, klipperOk: true, confirm: () => false,
    ocupaBotao: () => { chamou++; }, fetch: async () => { chamou++; }, setStatus(){}, base: ""}, "0");
  await fw.onclick();
  assert.strictEqual(chamou, 0);

  // rede caiu no meio do comando: espera a impressora ficar ociosa antes de liberar
  let ordem = [];
  const ehRede = monta(html.match(/const ehRede = .*;/)[0], {}, "ehRede");
  const roda = monta(pega("async function roda"), {
    livreImprimindo: () => true, semImpressao: () => true, trava: v => ordem.push(v), setStatus(){}, logLinha(){}, ehRede,
    esperaOciosa: async () => ordem.push("ociosa"), esperaReady: async () => true,
    gcode: async c => { if (c === "rede") throw new TypeError("Failed to fetch"); throw new Error("key33: x"); }}, "roda");
  await roda("rede", "x", 1);
  assert.deepStrictEqual(ordem, [true, "ociosa", false]);
  ordem = []; await roda("erro", "x", 1);           // key33 nao e key3: falha direto, sem repetir
  assert.deepStrictEqual(ordem, [true, false]);

  // aviso de posicao: so longe do centro, com o mesh interpolado no ponto
  const aviso = monta(pega("function meshNoPonto") + pega("function pcAvisoPosicao"), {}, "[meshNoPonto, pcAvisoPosicao]");
  const m = {mesh_matrix: [[0, 0.1], [0.2, 0.3]], mesh_min: [0, 0], mesh_max: [100, 100]};
  assert(Math.abs(aviso[0](m, 50, 50) - 0.15) < 1e-9);
  assert.strictEqual(aviso[0]({mesh_matrix: [[]]}, 1, 1), null);
  assert.strictEqual(aviso[1]([180, 170, 0.2], m), "");
  assert(/centro/.test(aviso[1]([40, 40, 0.2], m)) && /\+0\.120/.test(aviso[1]([40, 40, 0.2], m)));

  // restaurar: so um k2_vars.cfg de verdade
  const valida = monta(pega("function calValida"), {}, "calValida");
  assert(valida("[Variables]\nmesh_scale = 1.0\nmesh_trim = None\n"));
  assert(!valida("[printer]\nkinematics = corexy\n") && !valida("[Variables]\n[gcode_macro X]\n"));

  // offset salvo: material, senao default, senao nada
  const salvo = monta(pega("function zcSalvoDe"), {}, "zcSalvoDe");
  assert.strictEqual(salvo({zoff_pla_a: 0.1, zoff_default_a: 0.2}, "PLA", "a"), 0.1);
  assert.strictEqual(salvo({zoff_default_a: 0.2}, "PETG", "a"), 0.2);
  assert.strictEqual(salvo({}, "PLA", "a"), null);

  // assistente: mesma ordem do START_PRINT, escala so quando ligada
  const prep = monta(pega("function zwPreparo"), {}, "zwPreparo");
  const g = prep(60, 0, 0.035, 1, "").trim().split("\n");
  assert(g.indexOf("Z_TILT_ADJUST") < g.indexOf("G28 Z") && g.indexOf("G28 Z") < g.indexOf("BED_MESH_CALIBRATE"));
  assert.strictEqual(g[g.indexOf("BED_MESH_CALIBRATE") - 1], "EXCLUDE_OBJECT_DEFINE RESET=1"); // mesa toda
  assert(html.includes('roda("EXCLUDE_OBJECT_DEFINE RESET=1\\nBED_MESH_CALIBRATE"'));
  assert.strictEqual(g[g.length - 1], "SET_GCODE_OFFSET Z=0.035");
  assert(!g.some(l => /^(G4|BED_MESH_SCALE)/.test(l)));
  assert(prep(100, 5, 0, 0.5, "").includes("G4 P300000\n") && prep(60, 0, 0, 0.5, "").includes("BED_MESH_SCALE FACTOR=0.5"));
  console.log("OK");
})().catch(e => { console.error(e); process.exit(1); });
