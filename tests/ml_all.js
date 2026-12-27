// Every language in one file (both shapes). Read statically.
const COMMANDS = {
  moveTo: { en: 'Choose destination', ja: '移動先を選択', 'zh-Hant': '選擇目的地', "zh-Hans": '选择目的地' },
  wait3d: { en: 'Wait for {n} frames', "zh-Hant": '等待 {n} 幀', 'zh-Hans': '等待 {n} 帧' },
  open: { en: "Open file", "zh-Hant": "打開檔案" },
  joined: { en: 'A' + 'B', 'zh-Hant': '甲' + '乙' },
};
window.RR = {
  "text": {
    "en": { "plugins.save": "Save plugins", "plugins.err": "Error saving plugins: {msg}" },
    "zh-Hant": { "plugins.save": "保存插件", "plugins.err": "儲存外掛時發生錯誤：" },
    "zh-Hans": { "plugins.save": "保存插件" }
  },
  "deep": { "zh-Hant": { "Message Window": "訊息視窗", "Battle Status Window": "戰鬥狀態窗口" } }
};
// zh-Hant block whose en block sits in another object: source comes from the file-wide en block;
// an id key with no English anywhere is checked for terms only (no placeholder / untranslated noise).
const STR = { en: { 'ctx.copyN': 'Copy {n} items', 'ctx.ren': 'Rename {name}' } };
Object.assign(STR, { 'zh-Hant': { 'ctx.copyN': '複製 {n} 個項目', 'ctx.ren': '重新命名', 'ctx.only': '用 {x} 打開 RPG Maker MZ' } });
// a regex literal with a quote must not start a string; nested blocks flatten to menu.open;
// \u escapes (pairs and \u{…}) decode before placeholders are compared.
function esc(s) { return s.replace(/'/g, "\\'").replace(/"/g, '\\"'); }
const NEST = { en: { menu: { open: 'Open {f}', save: 'Save' } }, 'zh-Hant': { menu: { open: '打開', save: '儲存' } } };
const EMO = { en: 'Party \u{1F389} {n}', 'zh-Hant': '派對 \uD83C\uDF89 {n} 個' };
// missing: an object translated into other languages but not zh-Hant, and a key the sibling en block has
const MISS = { en: 'Delete map', ja: 'マップを削除', es: 'Eliminar mapa' };
const MISS2 = { en: { a: 'Undo', b: 'Redo' }, 'zh-Hant': { a: '復原' } };
const NOTLANG = { en: 'Just one', note: 'x', id: 'y' };
