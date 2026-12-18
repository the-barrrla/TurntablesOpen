/* Рисунки готовых знаков кампании для сервера: линии и места четырёх звёзд каждого знака библиотеки
   static/ritual-signs.js — в turntables/sign_marks.json. Сервер рисует по ним знак кампании на сайте
   (turntables/campaign_sign.py), не запуская саму библиотеку.

     node tools/sign_marks.cjs           — пересчитать файл (после правки знаков в библиотеке)
     node tools/sign_marks.cjs --print   — только вывести, файл не трогать (так сверяет tests/test_campaign_sign.py) */
'use strict';
const fs = require('node:fs'), path = require('node:path'), vm = require('node:vm');

const root = path.join(__dirname, '..');
const sandbox = {window: {}, console};
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(path.join(root, 'static', 'ritual-signs.js'), 'utf8'), sandbox, {filename: 'ritual-signs.js'});
const Signs = sandbox.window.RitualSigns;

const marks = {};
for (const {id, name} of Signs.list) marks[id] = {name, ...Signs.mark(id)};
const text = '{\n' + Object.entries(marks).map(([id, made]) => ` ${JSON.stringify(id)}: ${JSON.stringify(made)}`).join(',\n') + '\n}\n';      // знак — строка
if (process.argv.includes('--print')) process.stdout.write(text);
else fs.writeFileSync(path.join(root, 'turntables', 'sign_marks.json'), text);
