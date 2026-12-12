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
  console.log("OK");
})().catch(e => { console.error(e); process.exit(1); });
