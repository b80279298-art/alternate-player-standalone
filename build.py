#!/usr/bin/env python3
"""Assemble a standalone index.html from the Alternate Player for Twitch.tv XPI.

Original extension code (BSD-3-Clause, (c) Alexander Choporov / CoolCmd) is
embedded verbatim except for the small, documented compatibility patches
marked with TW5 in the build log.
"""
import base64
import json
import pathlib
import re
import sys

SRC = pathlib.Path(__file__).resolve().parent / 'extension-src'
OUT = pathlib.Path(__file__).resolve().parent / 'index.html'
OUT.parent.mkdir(parents=True, exist_ok=True)

def read(name):
    return (SRC / name).read_text(encoding='utf-8')

def b64data(name, mime='image/svg+xml'):
    return 'data:%s;base64,%s' % (mime, base64.b64encode((SRC / name).read_bytes()).decode())

PLAYER_SVG = b64data('player.svg')
TRANSLATE_SVG = b64data('translate.svg')
MANIFEST_SVG = b64data('manifest.svg')

def patch(text, old, new, label, count=1):
    n = text.count(old)
    if n != count:
        sys.exit('PATCH FAIL [%s]: expected %d occurrences, found %d\n  needle: %r' % (label, count, n, old[:160]))
    print('patch ok:', label)
    return text.replace(old, new)

def js_string(s):
    out = json.dumps(s, ensure_ascii=False, separators=(',', ':'))
    out = out.replace('</script', '<\\/script')
    return out

# ---------------------------------------------------------------- messages
def compact_messages(locale):
    raw = json.loads((SRC / '_locales' / locale / 'messages.json').read_text(encoding='utf-8'))
    out = {}
    for code, entry in raw.items():
        msg = entry['message']
        placeholders = entry.get('placeholders') or {}
        for name, ph in placeholders.items():
            msg = msg.replace('$%s$' % name, ph['content'])
        leftovers = re.findall(r'\$[A-Z_]+\$', msg)
        if leftovers:
            sys.exit('unresolved placeholders in %s/%s: %s' % (locale, code, leftovers))
        out[code] = msg
    return out

I18N_EN = compact_messages('en')
I18N_RU = compact_messages('ru')
print('messages: en=%d ru=%d keys' % (len(I18N_EN), len(I18N_RU)))

# ---------------------------------------------------------------- worker
wasm_b64 = base64.b64encode((SRC / 'wasm.wasm').read_bytes()).decode()
asmjs = read('asmjs.js').lstrip('\ufeff')
worker = read('worker.js')
worker = patch(worker,
    r"Number.parseInt(/Firefox\/(\d+)/.exec(navigator.userAgent)[1], 10)",
    r"Number.parseInt((/Firefox\/(\d+)/.exec(navigator.userAgent)||[,'999'])[1], 10)",
    'worker: Firefox version fallback')
worker = patch(worker, "fetch('wasm.wasm').then(оОтвет => оОтвет.arrayBuffer())",
    'Promise.resolve(Uint8Array.from(atob("%s"), ц => ц.charCodeAt(0)).buffer)' % wasm_b64,
    'worker: inline wasm.wasm (base64)')
worker = patch(worker, "importScripts('asmjs.js');",
    '/* asmjs.js inlined above (standalone) */',
    'worker: inline asmjs.js (remove importScripts)')
WORKER_SRC = asmjs + '\n;\n' + worker

# ---------------------------------------------------------------- report document
report_css = read('report.css')
common_css = read('common.css')
report_html = read('report.html')
report_html = patch(report_html,
    '<link rel=stylesheet href=common.css><link rel=stylesheet href=report.css>',
    '<style>' + common_css + '\n' + report_css + '</style>',
    'report: inline CSS')
REPORT_CSS = common_css + '\n' + report_css

# ---------------------------------------------------------------- common.js
pointer_b64 = base64.b64encode((SRC / 'pointerevent.js').read_bytes()).decode()
common = read('common.js')
common = patch(common,
    r"Number(/Firefox\/(\d+)/.exec(navigator.userAgent)[1])",
    r"Number((/Firefox\/(\d+)/.exec(navigator.userAgent)||[,'999'])[1])",
    'common: Firefox version fallback')
common = patch(common, "узСкрипт.src = 'pointerevent.js';",
    'узСкрипт.src = "data:text/javascript;base64,%s";' % pointer_b64,
    'common: pointerevent polyfill as data URI')
common = patch(common, "лПолноценныйЧат: Настройка.Создать(true)",
    "лПолноценныйЧат: Настройка.Создать(false)",
    'common: default to embed chat (popout is X-Frame-Options blocked standalone)', 1)

# ---------------------------------------------------------------- player.js
player = read('player.js')
player = patch(player, "new Worker('/worker.js')",
    'new Worker(window.__TW5_WORKER_URL)', 'player: Worker from Blob URL')
player = patch(player, "уз.src = 'report.html';",
    'уз.srcdoc = window.__TW5_REPORT_HTML;', 'player: report via srcdoc')
player = patch(player,
    "\t\t\tуз.addEventListener('load', () => {\n"
    "\t\t\t\tм_i18n.TranslateDocument(уз.contentDocument);\n"
    "\t\t\t\tфВыполнить(уз.contentDocument);\n"
    "\t\t\t});",
    "\t\t\tуз.addEventListener('load', () => {\n"
    "\t\t\t\ttry {\n"
    "\t\t\t\t\tconst оДокОтчета = уз.contentDocument;\n"
    "\t\t\t\t\tif (!оДокОтчета || !оДокОтчета.body) {\n"
    "\t\t\t\t\t\tthrow 0;\n"
    "\t\t\t\t\t}\n"
    "\t\t\t\t\tм_i18n.TranslateDocument(оДокОтчета);\n"
    "\t\t\t\t\tфВыполнить(оДокОтчета);\n"
    "\t\t\t\t} catch (_) {\n"
    "\t\t\t\t\tфВыполнить(window.__tw5ПоказатьОтчетВСтранице());\n"
    "\t\t\t\t}\n"
    "\t\t\t});",
    'player: report fallback for opaque origins (file://)')
player = patch(player,
    "\tfunction проверитьДоступностьАдреса(сАдрес) {\n"
    "\t\tif (сАдрес.startsWith('https://coolcmd.github.io/')) {\n"
    "\t\t\treturn;\n"
    "\t\t}",
    "\tfunction проверитьДоступностьАдреса(сАдрес) {\n"
    "\t\tif (сАдрес.startsWith('https://coolcmd.github.io/')) {\n"
    "\t\t\treturn;\n"
    "\t\t}\n"
    "\t\tif (сАдрес.includes('usher.ttvnw.net') || сАдрес.includes('.playlist.ttvnw.net') || сАдрес.includes('.playback.live-video.net') || сАдрес.includes('.playlist.live-video.net') || сАдрес.includes('kick.com/api/')) {\n"
    "\t\t\treturn;\n"
    "\t\t}\n"
    "\t\ttry {\n"
    "\t\t\tconst сРасшифрованный = decodeURIComponent(сАдрес);\n"
    "\t\t\tif (сРасшифрованный.includes('usher.ttvnw.net') || сРасшифрованный.includes('.playlist.ttvnw.net') || сРасшифрованный.includes('.playback.live-video.net') || сРасшифрованный.includes('.playlist.live-video.net') || сРасшифрованный.includes('kick.com/api/')) {\n"
    "\t\t\t\treturn;\n"
    "\t\t\t}\n"
    "\t\t} catch (_) {}",
    'player: allow proxied usher URL')
player = patch(player, "const ЖДАТЬ_ПОЛУЧЕНИЯ_ТОКЕНА = 3e4;",
    "const ЖДАТЬ_ПОЛУЧЕНИЯ_ТОКЕНА = 3e4;\n"
    "\t\tif (window.__TW5_STANDALONE__) {\n"
    "\t\t\treturn Promise.reject('ОТКАЗАНО_В_ДОСТУПЕ');\n"
    "\t\t}",
    'player: GQL integrity token unavailable standalone (fail fast, anonymous)')
player = patch(player,
    "\t\tм_Twitch.проверитьДоступностьАдреса(сАдрес);\n"
    "\t\tconst оЗапрос = new XMLHttpRequest();",
    "\t\tсАдрес = window.__tw5ПереписатьАдрес(сАдрес);\n"
    "\t\tм_Twitch.проверитьДоступностьАдреса(сАдрес);\n"
    "\t\tconst оЗапрос = new XMLHttpRequest();",
    'player: rewrite usher/variant playlist URLs through chosen proxy in loader')
player = patch(player, 'parent=localhost',
    "parent=${encodeURIComponent(location.hostname || 'localhost')}",
    "player: embed chat parent = page host")
n_avatar = player.count('player.svg')
player = player.replace('player.svg', PLAYER_SVG)
print('patch ok: player: avatar SVG data URI (%d refs)' % n_avatar)
player = patch(player,
    "return Promise.resolve(`${ПолучитьАбсолютныйАдресСпискаВариантов._сАдрес}&p=${Math.floor(Math.random() * 9999999)}`);",
    "return window.__tw5ВыбратьАдресUsher(`${ПолучитьАбсолютныйАдресСпискаВариантов._сАдрес}&p=${Math.floor(Math.random() * 9999999)}`);",
    'player: usher proxy (cached token)')
player = patch(player,
    "\t\t\treturn сАдрес;\n\t\t});\n\t}\n\tfunction очиститьТокенGql()",
    "\t\t\treturn window.__tw5ВыбратьАдресUsher(сАдрес);\n\t\t});\n\t}\n\tfunction очиститьТокенGql()",
    'player: usher proxy (fresh token)')
player = patch(player,
    "\tfunction ВставитьПанель() {\n"
    "\t\tif (_узЧат) {\n"
    "\t\t\treturn;\n"
    "\t\t}\n"
    "\t\tconst сАдрес = м_Twitch.открытьЧат();",
    "\tfunction ВставитьПанель() {\n"
    "\t\tif (_узЧат) {\n"
    "\t\t\treturn;\n"
    "\t\t}\n"
    "\t\tif (window.__tw5ЧатНуженСамодельный && window.__tw5ЧатНуженСамодельный()) {\n"
    "\t\t\t_узЧат = window.__tw5СоздатьЧатIrc(м_Настройки.Получить('чШиринаПанелиЧата'), м_Настройки.Получить('чВысотаПанелиЧата'));\n"
    "\t\t\tУзел('размерчата').insertAdjacentElement('afterend', _узЧат);\n"
    "\t\t\treturn;\n"
    "\t\t}\n"
    "\t\tconst сАдрес = м_Twitch.открытьЧат();",
    'player: file:// chat panel via shim IRC chat (embeds are CSP/XFO-blocked)')
player = patch(player,
    "\t\t\tм_Twitch.закрытьЧат();\n"
    "\t\t\t_узЧат.remove();",
    "\t\t\tм_Twitch.закрытьЧат();\n"
    "\t\t\tif (window.__tw5ЗакрытьЧатIrc) {\n"
    "\t\t\t\twindow.__tw5ЗакрытьЧатIrc();\n"
    "\t\t\t}\n"
    "\t\t\t_узЧат.remove();",
    'player: close shim IRC chat with panel')
player = patch(player,
    "\tfunction запустить(сКодКанала) {\n"
    "\t\tПроверить(ЭтоНепустаяСтрока(сКодКанала));\n"
    "\t\t_сКодКанала = сКодКанала;",
    "\tfunction запустить(сКодКанала) {\n"
    "\t\tПроверить(ЭтоНепустаяСтрока(сКодКанала));\n"
    "\t\t_сКодКанала = сКодКанала;\n"
    "\t\tif (window.__tw5Platform && window.__tw5Platform() === 'kick') {\n"
    "\t\t\treturn Promise.resolve();\n"
    "\t\t}",
    'kick: skip Twitch cookies/device init')
player = patch(player,
    "function отправитьЗапросGql(оОтменаОбещания, сЗапрос, оПеременные, лПосылатьТокенЗрителя, лПосылатьТокенGql, лПовторятьЗапрос, сНазваниеЗагрузки, чЗагружатьНеДольше = ЗАГРУЖАТЬ_GQL_НЕ_ДОЛЬШЕ) {\n"
    "\t\tconst ПОВТОРЯТЬ_ЗАПРОС_ЧЕРЕЗ = 5e3;",
    "function отправитьЗапросGql(оОтменаОбещания, сЗапрос, оПеременные, лПосылатьТокенЗрителя, лПосылатьТокенGql, лПовторятьЗапрос, сНазваниеЗагрузки, чЗагружатьНеДольше = ЗАГРУЖАТЬ_GQL_НЕ_ДОЛЬШЕ) {\n"
    "\t\tif (window.__tw5Platform && window.__tw5Platform() === 'kick') {\n"
    "\t\t\treturn window.__tw5KickSyntheticGql(сНазваниеЗагрузки, _сКодКанала);\n"
    "\t\t}\n"
    "\t\tconst ПОВТОРЯТЬ_ЗАПРОС_ЧЕРЕЗ = 5e3;",
    'kick: GQL requests replaced by shim synthetic Kick API responses')
player = patch(player,
    "\tfunction ПолучитьАбсолютныйАдресСпискаВариантов(оОтменаОбещания, лБезHttps, лБезРекламы) {\n"
    "\t\tconst ТОКЕН_ПРОТУХНЕТ_ЧЕРЕЗ = 15 * 60 * 1e3;",
    "\tfunction ПолучитьАбсолютныйАдресСпискаВариантов(оОтменаОбещания, лБезHttps, лБезРекламы) {\n"
    "\t\tif (window.__tw5Platform && window.__tw5Platform() === 'kick') {\n"
    "\t\t\treturn window.__tw5KickPlayback(_сКодКанала).then(оРезультатKick => {\n"
    "\t\t\t\t_сИдКанала = оРезультатKick.сИдКанала;\n"
    "\t\t\t\tПолучитьАбсолютныйАдресСпискаВариантов._сАдрес = оРезультатKick.сАдрес;\n"
    "\t\t\t\tПолучитьАбсолютныйАдресСпискаВариантов._чПротухнетПосле = performance.now() + 6e5;\n"
    "\t\t\t\tобновитьМетаданныеЗрителяИКанала();\n"
    "\t\t\t\treturn window.__tw5ВыбратьАдресUsher(оРезультатKick.сАдрес);\n"
    "\t\t\t}).catch(оОшибка => {\n"
    "\t\t\t\tif (оОшибка && оОшибка.tw5Offline) {\n"
    "\t\t\t\t\treturn window.__tw5ВыбратьАдресUsher('https://kick.com/api/v1/channels/' + encodeURIComponent(_сКодКанала) + '/playback');\n"
    "\t\t\t\t}\n"
    "\t\t\t\tthrow оОшибка;\n"
    "\t\t\t});\n"
    "\t\t}\n"
    "\t\tconst ТОКЕН_ПРОТУХНЕТ_ЧЕРЕЗ = 15 * 60 * 1e3;",
    'kick: playback from Kick API instead of Twitch token+usher')
player = patch(player,
    "\tfunction ПолучитьАдресКанала(лНеПеренаправлять) {\n"
    "\t\treturn лНеПеренаправлять ? `https://www.twitch.tv/${encodeURIComponent(_сКодКанала)}?${АДРЕС_НЕ_ПЕРЕНАПРАВЛЯТЬ}` : `https://www.twitch.tv/${encodeURIComponent(_сКодКанала)}`;\n"
    "\t}",
    "\tfunction ПолучитьАдресКанала(лНеПеренаправлять) {\n"
    "\t\tif (window.__tw5Platform && window.__tw5Platform() === 'kick') {\n"
    "\t\t\treturn `https://kick.com/${encodeURIComponent(_сКодКанала)}`;\n"
    "\t\t}\n"
    "\t\treturn лНеПеренаправлять ? `https://www.twitch.tv/${encodeURIComponent(_сКодКанала)}?${АДРЕС_НЕ_ПЕРЕНАПРАВЛЯТЬ}` : `https://www.twitch.tv/${encodeURIComponent(_сКодКанала)}`;\n"
    "\t}",
    'kick: channel URL on kick.com')
player = patch(player,
    "\tfunction получитьАдресКатегории(сИмяКатегории) {\n"
    "\t\tПроверить(ЭтоНепустаяСтрока(сИмяКатегории));\n"
    "\t\treturn `https://www.twitch.tv/directory/category/${encodeURIComponent(сИмяКатегории)}`;\n"
    "\t}",
    "\tfunction получитьАдресКатегории(сИмяКатегории) {\n"
    "\t\tПроверить(ЭтоНепустаяСтрока(сИмяКатегории));\n"
    "\t\tif (window.__tw5Platform && window.__tw5Platform() === 'kick') {\n"
    "\t\t\treturn `https://kick.com/category/${encodeURIComponent(сИмяКатегории)}`;\n"
    "\t\t}\n"
    "\t\treturn `https://www.twitch.tv/directory/category/${encodeURIComponent(сИмяКатегории)}`;\n"
    "\t}",
    'kick: category URL on kick.com')
player = patch(player,
    "\tfunction СоздатьКлип() {\n"
    "\t\tconst чПозиция = м_Проигрыватель.ПолучитьПозициюВоспроизведенияТрансляции(true);",
    "\tfunction СоздатьКлип() {\n"
    "\t\tif (window.__tw5Platform && window.__tw5Platform() === 'kick') {\n"
    "\t\t\tм_Уведомление.ПоказатьЖопу();\n"
    "\t\t\treturn;\n"
    "\t\t}\n"
    "\t\tconst чПозиция = м_Проигрыватель.ПолучитьПозициюВоспроизведенияТрансляции(true);",
    'kick: no Twitch clips')
player = patch(player,
    "\t\t\t\t  case '-X-TWITCH-LIVE-SEQUENCE':",
    "\t\t\t\t  case '-X-NET-LIVE-VIDEO-LIVE-SEQUENCE':\n"
    "\t\t\t\t  case '-X-TWITCH-LIVE-SEQUENCE':",
    'kick: live sequence tag alias (segment timing)')
player = patch(player,
    "Проверить(!амАтрибуты.has('AUDIO') && !амАтрибуты.has('SUBTITLES') && !амАтрибуты.has('CLOSED-CAPTIONS'));",
    "if (!(window.__tw5Platform && window.__tw5Platform() === 'kick')) {\n"
    "\t\t\t\t\t\t\tПроверить(!амАтрибуты.has('AUDIO') && !амАтрибуты.has('SUBTITLES') && !амАтрибуты.has('CLOSED-CAPTIONS'));\n"
    "\t\t\t\t\t\t}",
    'kick: allow SUBTITLES rendition attr')
player = patch(player,
    "location.replace(`?channel=${encodeURIComponent(сКодКанала)}`);\n\t\t\t\treturn;",
    "window.__tw5ЗаменитьКаналВАдресе(сКодКанала); _сКодКанала = сКодКанала;",
    'player: channel rename without reload (file:// bases may not re-resolve)')
player = patch(player,
    "\tif (!navigator.userAgent.includes('Firefox/')) {\n"
    "\t\tм_Отладка.ЗавершитьРаботуИПоказатьСообщение('J0204');\n"
    "\t}\n"
    "\tconst сКанал = (new URLSearchParams(location.search.slice(1)).get('channel') || 'channel').toLowerCase();",
    "\tconst сКанал = window.__tw5ПолучитьКаналИзАдреса();\n"
    "\tif (!сКанал) {\n"
    "\t\twindow.__tw5ПоказатьСтарт();\n"
    "\t\treturn;\n"
    "\t}",
    'player: any browser + channel gate (start screen when no channel)')

# ---------------------------------------------------------------- CSS
player_css = read('player.css')
player_css = player_css.replace('player.svg', PLAYER_SVG).replace('translate.svg', TRANSLATE_SVG)
assert '</style' not in player_css.lower()
print('patch ok: css: player.svg/translate.svg as data URIs')

START_HTML = (
    '<div id=tw5-старт hidden><form id=tw5-форма>'
    '<h1 id=tw5-заголовок>Alternate Player for Twitch.tv</h1>'
    '<p id=tw5-подсказка>Cole o link do canal — da Twitch ou da Kick — ou só o nome do canal, e clique em “Assistir”.</p>'
    '<p id=tw5-платформы><button type=button id=tw5-plat-twitch class=tw5-plat>📺 Twitch</button><button type=button id=tw5-plat-kick class=tw5-plat>🎬 Kick</button></p>'
    '<p><label for=tw5-ссылка>Link do canal</label></p>'
    '<p><input id=tw5-ссылка type=text inputmode=url autocomplete=off spellcheck=false '
    'placeholder="https://www.twitch.tv/gaules"></p>'
    '<p id=tw5-ошибка hidden>Não reconheci o canal. Verifique o link colado.</p>'
    '<p><button id=tw5-открыть type=submit>▶ Assistir transmissão</button></p>'
    '<p id=tw5-favoritos-box hidden><label>⭐ Favoritos</label><br><span id=tw5-favoritos></span></p>'
    '</form></div>'
    '<div id=tw5-banner-ao-vivo hidden><button type=button id=tw5-banner-btn></button><button type=button id=tw5-banner-x title="Fechar">×</button></div>'
)

START_CSS = (
    '#tw5-старт{position:fixed;inset:0;z-index:9999;display:flex;align-items:center;justify-content:center;'
    'background:linear-gradient(45deg,rgba(var(--сЦветГрадиента,212,212,212),.05) 40%,rgba(var(--сЦветГрадиента,212,212,212),.25)),rgba(var(--сЦветФона,40,40,40),1);'
    'color:#eee;font:15px/1.5 sans-serif;padding:1em}'
    '#tw5-форма{max-width:34em;width:100%;text-align:center;'
    'background:linear-gradient(45deg,rgba(var(--сЦветГрадиента,212,212,212),.05) 40%,rgba(var(--сЦветГрадиента,212,212,212),.25)),rgba(var(--сЦветФона,40,40,40),.85);'
    'border-radius:.25rem;padding:1.5em 2em}'
    '#tw5-заголовок{color:rgb(var(--сЦветЗаголовка,205,189,236));font-size:1.4em;margin:.2em 0 .4em}'
    '#tw5-ссылка{width:100%;font-size:1.05em}'
    '#tw5-открыть{font-size:1em;padding:.4em 1.4em;cursor:pointer}'
    '#tw5-ошибка{color:#ff8f8f}'
    '#tw5-подсказка{opacity:.85}'
    '.tw5-plat{margin:0 .25em;cursor:pointer}'
    '.tw5-plat.выбрано{background:rgba(var(--сЦветВыделения,255,216,98),.9);color:#000}'
    '#чат.tw5-chat{display:flex;flex-direction:column;width:var(--tw5-chat-w,340px);height:var(--tw5-chat-h,250px);container-type:inline-size;background:#000;color:#dedede;font:13px/1.45 sans-serif}'
    '.tw5-chat-box{flex:1;min-width:0;overflow-y:auto;overflow-x:hidden;padding:.4em .6em;overflow-wrap:anywhere;white-space:normal;font-size:clamp(11px,4.2cqw,20px)}'
    '.tw5-chat-line{margin:.15em 0;overflow-wrap:anywhere;white-space:normal}'
    '.tw5-chat-user{font-weight:700}'
    '.tw5-chat-status{padding:.3em .6em;opacity:.75;font-size:12px;border-top:1px solid rgba(255,255,255,.12)}'
    '.tw5-chat-line img{vertical-align:-5px;height:1.4em}'
    '.tw5-chat-badge{height:1em;margin-right:.3em}'
    '.tw5-chat-system{text-align:center;opacity:.85;font-style:italic}'
    '.tw5-fav-item{display:inline-flex;align-items:center;gap:.25em;margin:.2em;padding:.15em .3em .15em .6em;border:1px solid rgba(255,255,255,.18);border-radius:999px;background:rgba(255,255,255,.06)}'
    '.tw5-fav-open{background:none;border:0;color:inherit;font:inherit;cursor:pointer;padding:.15em .2em}'
    '.tw5-fav-remove{background:none;border:0;color:#ff9a9a;font-size:1.1em;line-height:1;cursor:pointer;padding:.1em .35em}'
    '.tw5-fav-live{color:#ff4d4d;font-weight:700;font-size:.8em;animation:tw5Pulse 1.4s infinite}'
    '@keyframes tw5Pulse{0%,100%{opacity:1}50%{opacity:.35}}'
    '#tw5-banner-ao-vivo{position:fixed;top:.7em;left:50%;transform:translateX(-50%);z-index:100001;display:flex;gap:.3em;align-items:center;background:#000;border:1px solid #ff4d4d;border-radius:.5em;padding:.45em .6em;max-width:94vw;box-shadow:0 .3em 1.2em rgba(0,0,0,.6)}'
    '#tw5-banner-ao-vivo[hidden]{display:none}'
    '#tw5-banner-btn{background:none;border:0;color:#fff;font:600 14px/1.3 sans-serif;cursor:pointer}'
    '#tw5-banner-x{background:none;border:0;color:#ff9a9a;font-size:18px;line-height:1;cursor:pointer}'
    '#tw5-fav.favoritado{color:rgb(var(--сЦветВыделения,255,216,98))}'
    ':focus-visible{outline:3px solid rgb(var(--сЦветВыделения,255,216,98))!important;outline-offset:2px}'
)

# ---------------------------------------------------------------- shim script
SHIM = r'''<script>
'use strict';
/* Standalone build of "Alternate Player for Twitch.tv" (extension twitch_5).
   Original code: BSD-3-Clause, (c) Alexander Choporov (CoolCmd).
   This shim replaces the Firefox extension APIs (chrome.*) with Web-standard
   equivalents so the unmodified player runs from a single index.html:
   storage -> localStorage, i18n -> bundled en/ru messages, tabs/cookies/system
   -> harmless stubs (anonymous viewing, like a logged-out browser), and the
   duplicate-tab check -> BroadcastChannel. The usher master playlist and the
   variant playlists are served exclusively to Origin https://www.twitch.tv,
   so those (small) text playlists go through a CORS proxy when direct fetch
   is blocked; video segments are fetched directly (they allow any origin).
   Optional: ?proxy=off (direct only), ?proxy=<prefix> or localStorage
   "tw5-proxy" (prefix, "{url}" placeholder, or full prefix + encoded URL). */
window.__TW5_STANDALONE__ = true;
const TW5_I18N_EN = __I18N_EN__;
const TW5_I18N_RU = __I18N_RU__;
window.__TW5_REPORT_HTML = __REPORT_HTML__;
const TW5_REPORT_CSS = __REPORT_CSS__;
const TW5_WORKER_SRC = __WORKER_SRC__;
window.__TW5_WORKER_URL = URL.createObjectURL(new Blob([TW5_WORKER_SRC], {type: 'text/javascript'}));
function tw5GetMessage(sName) {
	const оСловарь = (navigator.language || '').toLowerCase().startsWith('ru') ? TW5_I18N_RU : TW5_I18N_EN;
	const сТекст = оСловарь[sName] !== void 0 ? оСловарь[sName] : TW5_I18N_EN[sName];
	return сТекст === void 0 ? '' : сТекст;
}
const TW5_STORAGE_KEY = 'tw5-standalone-settings';
function tw5StorageRead() {
	try {
		return JSON.parse(localStorage.getItem(TW5_STORAGE_KEY)) || {};
	} catch (_) {
		return {};
	}
}
const tw5Listeners = [];
const tw5Pending = {};
let tw5Bc = null;
try {
	tw5Bc = new BroadcastChannel('tw5-alternate-player');
} catch (_) {}
if (tw5Bc) {
	tw5Bc.onmessage = оСобытие => {
		const оДанные = оСобытие.data || {};
		if (оДанные.__tw5 === 'req') {
			for (const фСлушатель of tw5Listeners) {
				try {
					фСлушатель(оДанные.msg, null, лОтвет => {
						try {
							tw5Bc.postMessage({__tw5: 'res', id: оДанные.id, ans: Boolean(лОтвет)});
						} catch (_) {}
					});
				} catch (_) {}
			}
		} else if (оДанные.__tw5 === 'res' && tw5Pending[оДанные.id]) {
			const фОтветить = tw5Pending[оДанные.id];
			delete tw5Pending[оДанные.id];
			try {
				фОтветить(оДанные.ans);
			} catch (_) {}
		}
	};
}
function tw5SendMessage(оСообщение, фОтветить) {
	if (!tw5Bc || typeof фОтветить != 'function') {
		if (typeof фОтветить == 'function') {
			setTimeout(() => фОтветить(void 0), 0);
		}
		return;
	}
	const сИд = Math.random().toString(36).slice(2) + Date.now();
	tw5Pending[сИд] = фОтветить;
	try {
		tw5Bc.postMessage({__tw5: 'req', id: сИд, msg: оСообщение});
	} catch (_) {}
	setTimeout(() => {
		if (tw5Pending[сИд]) {
			const фОстаток = tw5Pending[сИд];
			delete tw5Pending[сИд];
			try {
				фОстаток(void 0);
			} catch (_) {}
		}
	}, 500);
}
window.chrome = {
	runtime: {
		lastError: void 0,
		getManifest: () => ({
			version: '2026.6.21',
			permissions: []
		}),
		getURL: сПуть => сПуть === 'player.html' ? (location.pathname || 'index.html') : сПуть,
		sendMessage: tw5SendMessage,
		onMessage: {
			addListener: фСлушатель => {
				tw5Listeners.push(фСлушатель);
			}
		}
	},
	i18n: {
		getMessage: tw5GetMessage
	},
	storage: {
		local: {
			get: (пКлючи, фОтветить) => setTimeout(() => фОтветить(tw5StorageRead()), 0),
			set: (оЗначения, фОтветить) => {
				try {
					const оХранилище = tw5StorageRead();
					Object.assign(оХранилище, оЗначения);
					localStorage.setItem(TW5_STORAGE_KEY, JSON.stringify(оХранилище));
				} catch (_) {}
				if (фОтветить) {
					setTimeout(фОтветить, 0);
				}
			},
			clear: фОтветить => {
				try {
					localStorage.removeItem(TW5_STORAGE_KEY);
				} catch (_) {}
				if (фОтветить) {
					setTimeout(фОтветить, 0);
				}
			}
		}
	},
	permissions: {
		contains: (оЗапрос, фОтветить) => фОтветить(true)
	},
	tabs: {
		TAB_ID_NONE: -1,
		getCurrent: фОтветить => фОтветить({
			id: 1,
			index: 0,
			windowId: 1
		}),
		create: оПараметры => {
			window.open(оПараметры.url, '_blank', 'noopener');
		}
	},
	cookies: {
		getAll: (оПараметры, фОтветить) => фОтветить([]),
		remove: (оПараметры, фОтветить) => {
			if (фОтветить) {
				фОтветить(null);
			}
		},
		onChanged: {
			addListener: () => {}
		}
	},
	system: {
		memory: {
			getInfo: фОтветить => фОтветить({capacity: 0, availableCapacity: 0})
		},
		cpu: {
			getInfo: фОтветить => фОтветить({archName: '', modelName: '', numOfProcessors: 1, processors: [{usage: {}}]})
		}
	},
	extension: {
		inIncognitoContext: false
	}
};
function tw5ИзвлечьКанал(пВвод) {
	if (!пВвод) {
		return '';
	}
	let сСтрока = String(пВвод).trim();
	try {
		сСтрока = decodeURIComponent(сСтрока);
	} catch (_) {}
	if (/kick\.com\//i.test(сСтрока)) {
		window.__tw5ПлатформаВыбрана = 'kick';
	} else if (/twitch\.tv\//i.test(сСтрока)) {
		window.__tw5ПлатформаВыбрана = 'twitch';
	}
	сСтрока = сСтрока.replace(/^https?:\/\/(www\.|m\.)?(twitch\.tv|kick\.com)\//i, '');
	сСтрока = сСтрока.split(/[?#/]/)[0].replace(/^@/, '').trim().toLowerCase();
	return /^[a-z0-9_]{1,25}$/.test(сСтрока) ? сСтрока : '';
}
window.__tw5ЗаменитьКаналВАдресе = сКанал => {
	window.__tw5КаналВыбран = сКанал;
	try {
		const оАдрес = new URL(location.href);
		оАдрес.searchParams.set('channel', сКанал);
		if (window.__tw5Platform && window.__tw5Platform() === 'kick') {
			оАдрес.searchParams.set('platform', 'kick');
		} else {
			оАдрес.searchParams.delete('platform');
		}
		оАдрес.hash = '';
		history.replaceState(null, '', оАдрес.toString());
		return;
	} catch (_) {}
	try {
		location.replace('?channel=' + encodeURIComponent(сКанал));
	} catch (_) {}
};
window.__tw5ПлатформаВыбрана = null;
window.__tw5Platform = () => {
	if (window.__tw5ПлатформаВыбрана) {
		return window.__tw5ПлатформаВыбрана;
	}
	return new URLSearchParams(location.search.slice(1)).get('platform') === 'kick' ? 'kick' : 'twitch';
};
window.__tw5ПолучитьКаналИзАдреса = () => {
	if (window.__tw5КаналВыбран) {
		return window.__tw5КаналВыбран;
	}
	const оПараметры = new URLSearchParams(location.search.slice(1));
	let сКанал = tw5ИзвлечьКанал(оПараметры.get('channel') || оПараметры.get('url') || '');
	if (!сКанал && location.hash) {
		сКанал = tw5ИзвлечьКанал(location.hash.slice(1));
	}
	return сКанал;
};
window.__tw5ПоказатьСтарт = () => {
	document.body.removeAttribute('hidden');
	const узИгрок = document.getElementById('проигрывательичат');
	if (узИгрок) {
		узИгрок.hidden = true;
	}
	const узСтарт = document.getElementById('tw5-старт');
	if (узСтарт) {
		узСтарт.hidden = false;
	}
	const узФорма = document.getElementById('tw5-форма');
	if (узФорма && !узФорма.__tw5Настроена) {
		узФорма.__tw5Настроена = true;
		узФорма.addEventListener('submit', оСобытие => {
			оСобытие.preventDefault();
			const узВвод = document.getElementById('tw5-ссылка');
			const сКанал = tw5ИзвлечьКанал(узВвод.value);
			const узОшибка = document.getElementById('tw5-ошибка');
			if (!сКанал) {
				if (узОшибка) {
					узОшибка.hidden = false;
				}
				узВвод.focus();
				return;
			}
			tw5AbrirCanal(window.__tw5Platform(), сКанал);
		});
		const узТвич = document.getElementById('tw5-plat-twitch');
		const узКик = document.getElementById('tw5-plat-kick');
		function tw5ОбновитьПлатформу() {
			const сПлатформа = window.__tw5Platform ? window.__tw5Platform() : 'twitch';
			if (узТвич) {
				узТвич.classList.toggle('выбрано', сПлатформа !== 'kick');
			}
			if (узКик) {
				узКик.classList.toggle('выбрано', сПлатформа === 'kick');
			}
			const узВводПлатформы = document.getElementById('tw5-ссылка');
			if (узВводПлатформы) {
				узВводПлатформы.placeholder = сПлатформа === 'kick' ? 'https://kick.com/xqc' : 'https://www.twitch.tv/gaules';
			}
		}
		if (узТвич) {
			узТвич.addEventListener('click', () => {
				window.__tw5ПлатформаВыбрана = 'twitch';
				tw5ОбновитьПлатформу();
			});
		}
		if (узКик) {
			узКик.addEventListener('click', () => {
				window.__tw5ПлатформаВыбрана = 'kick';
				tw5ОбновитьПлатформу();
			});
		}
		tw5ОбновитьПлатформу();
	}
	const узВвод2 = document.getElementById('tw5-ссылка');
	if (узВвод2) {
		узВвод2.focus();
	}
};
window.__tw5ПоказатьОтчетВСтранице = () => {
	if (!document.getElementById('tw5-report-style')) {
		const узСтиль = document.createElement('style');
		узСтиль.id = 'tw5-report-style';
		узСтиль.textContent = TW5_REPORT_CSS;
		document.head.appendChild(узСтиль);
	}
	const оРазобрано = new DOMParser().parseFromString(window.__TW5_REPORT_HTML, 'text/html');
	document.body.textContent = '';
	while (оРазобрано.body.firstChild) {
		document.body.appendChild(оРазобрано.body.firstChild);
	}
	document.documentElement.removeAttribute('hidden');
	document.body.removeAttribute('hidden');
	return document;
};
let tw5UsherPreferred = null;
const TW5_USHER_PROXIES = [
	'https://proxy.corsfix.com/?',
	'https://proxy.cors.dev/',
	'https://api.allorigins.win/raw?url=',
	'https://api.codetabs.com/v1/proxy/?quest=',
	'https://corsproxy.com/?'
];
window.__TW5_PROXY_TEMPLATE = '';
window.__TW5_PROXY_LIST = [];
let tw5ProxyRotation = 0;
function tw5ОбернутьПрокси(сШаблон, сАдрес) {
	if (!сШаблон) {
		return сАдрес;
	}
	if (сШаблон.includes('{url}')) {
		return сШаблон.split('{url}').join(encodeURIComponent(сАдрес));
	}
	return сШаблон + (сШаблон.includes('corsfix') || сШаблон.includes('cors.dev') ? сАдрес : encodeURIComponent(сАдрес));
}
window.__tw5ПереписатьАдрес = сАдрес => {
	try {
		const оАдрес = new URL(сАдрес);
		if (оАдрес.hostname === 'usher.ttvnw.net' || оАдрес.hostname.endsWith('.playlist.ttvnw.net') || оАдрес.hostname.endsWith('.playback.live-video.net')) {
			if (window.__TW5_PROXY_LIST.length) {
				const сШаблон = window.__TW5_PROXY_LIST[tw5ProxyRotation++ % window.__TW5_PROXY_LIST.length];
				return tw5ОбернутьПрокси(сШаблон, сАдрес);
			}
			return tw5ОбернутьПрокси(window.__TW5_PROXY_TEMPLATE, сАдрес);
		}
	} catch (_) {}
	return сАдрес;
};
/* NOTE: no play() wrapper here on purpose — retrying a blocked play() muted
   breaks the original player's MediaSource invariants (it asserts the element
   is paused when a repeat-MediaSource opens). With same-document injection
   the Assistir click supplies user activation for the initial play; if a
   later play() is blocked, tapping the video (original behaviour) starts it. */
function tw5ШаблонПрокси() {
	const оПараметры = new URLSearchParams(location.search.slice(1));
	let сПрокси = оПараметры.get('proxy');
	if (сПрокси === null) {
		try {
			сПрокси = localStorage.getItem('tw5-proxy');
		} catch (_) {}
	}
	return сПрокси;
}
window.__tw5ВыбратьАдресUsher = async сАдрес => {
	const сШаблон = tw5ШаблонПрокси();
	if (сШаблон === 'off' || сШаблон === '') {
		window.__TW5_PROXY_TEMPLATE = '';
		window.__TW5_PROXY_LIST = [];
		return сАдрес;
	}
	if (сШаблон) {
		window.__TW5_PROXY_TEMPLATE = сШаблон;
		window.__TW5_PROXY_LIST = [];
		return сШаблон.includes('{url}') ? сШаблон.split('{url}').join(encodeURIComponent(сАдрес)) : сШаблон + encodeURIComponent(сАдрес);
	}
	const мВарианты = [];
	if (tw5UsherPreferred) {
		мВарианты.push(tw5UsherPreferred);
	}
	мВарианты.push('direct');
	for (const сПрокси of TW5_USHER_PROXIES) {
		if (!мВарианты.includes(сПрокси)) {
			мВарианты.push(сПрокси);
		}
	}
	const мПромисы = мВарианты.map(async сВариант => {
		const сПроверяемый = сВариант === 'direct' ? сАдрес : сВариант + (сВариант.includes('corsfix') || сВариант.includes('cors.dev') ? сАдрес : encodeURIComponent(сАдрес));
		try {
			const оКонтроллер = new AbortController();
			const чТаймер = setTimeout(() => оКонтроллер.abort(), 8000);
			let оОтвет;
			try {
				оОтвет = await fetch(сПроверяемый, {mode: 'cors', cache: 'no-store', signal: оКонтроллер.signal});
			} finally {
				clearTimeout(чТаймер);
			}
			if (оОтвет.ok) {
				try {
					await оОтвет.body.cancel();
				} catch (_) {}
				return {сВариант, сПроверяемый};
			}
		} catch (_) {}
		return null;
	});
	Promise.all(мПромисы).then(мРезультаты => {
		const мРабочие = мРезультаты.filter(Boolean);
		if (мРабочие.length) {
			window.__TW5_PROXY_LIST = мРабочие.map(оРезультат => оРезультат.сВариант === 'direct' ? '' : оРезультат.сВариант);
		}
	}).catch(() => {});
	const оПервый = await new Promise(фВыполнить => {
		let кОсталось = мПромисы.length;
		if (!кОсталось) {
			фВыполнить(null);
			return;
		}
		for (const оПромис of мПромисы) {
			оПромис.then(оРезультат => {
				if (оРезультат) {
					фВыполнить(оРезультат);
				} else if (--кОсталось === 0) {
					фВыполнить(null);
				}
			});
		}
	});
	if (оПервый) {
		tw5UsherPreferred = оПервый.сВариант;
		window.__TW5_PROXY_TEMPLATE = оПервый.сВариант === 'direct' ? '' : оПервый.сВариант;
		return оПервый.сПроверяемый;
	}
	window.__TW5_PROXY_LIST = [];
	return TW5_USHER_PROXIES[0] + encodeURIComponent(сАдрес);
};
let tw5ChatWs = null;
let tw5KickTimer = null;
function tw5ChatFechar() {
	if (tw5KickTimer) {
		clearInterval(tw5KickTimer);
		tw5KickTimer = null;
	}
	if (tw5ChatWs) {
		try {
			tw5ChatWs.onclose = null;
			tw5ChatWs.close();
		} catch (_) {}
		tw5ChatWs = null;
	}
}
window.__tw5ЗакрытьЧатIrc = tw5ChatFechar;
window.__tw5ЧатНуженСамодельный = () => true;
function tw5ChatTags(сСтрока) {
	const оТеги = {};
	if (!сСтрока) {
		return оТеги;
	}
	for (const сЧасть of сСтрока.split(';')) {
		const кРавно = сЧасть.indexOf('=');
		if (кРавно > 0) {
			оТеги[сЧасть.slice(0, кРавно)] = сЧасть.slice(кРавно + 1);
		} else if (сЧасть) {
			оТеги[сЧасть] = '';
		}
	}
	return оТеги;
}
function tw5ChatTexto(узРодитель, сТекст, оТеги) {
	const мСимволы = Array.from(сТекст);
	const мЭмоуты = [];
	if (оТеги.emotes) {
		for (const сЧасть of оТеги.emotes.split('/')) {
			const мП = сЧасть.split(':');
			for (const сДиапазон of (мП[1] || '').split(',')) {
				const мГраницы = сДиапазон.split('-').map(Number);
				if (Number.isFinite(мГраницы[0]) && Number.isFinite(мГраницы[1])) {
					мЭмоуты.push([мГраницы[0], мГраницы[1], мП[0]]);
				}
			}
		}
	}
	мЭмоуты.sort((оА, оБ) => оА[0] - оБ[0]);
	let кПозиция = 0;
	for (const [кНачало, кКонец, сИд] of мЭмоуты) {
		if (кНачало < кПозиция || кНачало >= мСимволы.length) {
			continue;
		}
		if (кНачало > кПозиция) {
			узРодитель.appendChild(document.createTextNode(мСимволы.slice(кПозиция, кНачало).join('')));
		}
		const узСмайл = document.createElement('img');
		узСмайл.src = 'https://static-cdn.jtvnw.net/emoticons/v2/' + сИд + '/default/dark/1.0';
		узСмайл.alt = мСимволы.slice(кНачало, кКонец + 1).join('');
		узСмайл.loading = 'lazy';
		узРодитель.appendChild(узСмайл);
		кПозиция = кКонец + 1;
	}
	if (кПозиция < мСимволы.length) {
		узРодитель.appendChild(document.createTextNode(мСимволы.slice(кПозиция).join('')));
	}
}
function tw5ChatEstavaNoFim(узКоробка) {
	return узКоробка.scrollHeight - узКоробка.scrollTop - узКоробка.clientHeight < 60;
}
function tw5ChatLimpar(узКоробка) {
	while (узКоробка.children.length > 300) {
		узКоробка.firstChild.remove();
	}
}
function tw5ChatLinhaUsuario(узКоробка, оТеги, сТекст) {
	const лБылВнизу = tw5ChatEstavaNoFim(узКоробка);
	const узСтрока = document.createElement('div');
	узСтрока.className = 'tw5-chat-line';
	узСтрока.dataset.user = (оТеги.login || '').toLowerCase();
	const узИмя = document.createElement('span');
	узИмя.className = 'tw5-chat-user';
	узИмя.textContent = оТеги['display-name'] || оТеги.login || 'anon';
	if (/^#[0-9a-f]{6}$/i.test(оТеги.color || '')) {
		узИмя.style.color = оТеги.color;
	}
	узСтрока.appendChild(узИмя);
	узСтрока.appendChild(document.createTextNode(': '));
	tw5ChatTexto(узСтрока, сТекст, оТеги);
	узКоробка.appendChild(узСтрока);
	tw5ChatLimpar(узКоробка);
	if (лБылВнизу) {
		узКоробка.scrollTop = узКоробка.scrollHeight;
	}
}
function tw5ChatLinhaSistema(узКоробка, оТеги, сТекст) {
	const лБылВнизу = tw5ChatEstavaNoFim(узКоробка);
	const узСтрока = document.createElement('div');
	узСтрока.className = 'tw5-chat-line tw5-chat-system';
	const сИмя = оТеги['display-name'] || '';
	const сСистемное = (оТеги['system-msg'] || '').replace(/\\s/g, ' ');
	узСтрока.textContent = сСистемное ? (сИмя ? сИмя + ': ' + сСистемное : сСистемное) : (сИмя + (сТекст ? ' ' + сТекст : ''));
	узКоробка.appendChild(узСтрока);
	tw5ChatLimpar(узКоробка);
	if (лБылВнизу) {
		узКоробка.scrollTop = узКоробка.scrollHeight;
	}
}
function tw5ChatProcessarLinha(узКоробка, сСырая) {
	let сОстаток = сСырая;
	let оТеги = {};
	if (сОстаток.startsWith('@')) {
		const кПробел = сОстаток.indexOf(' ');
		if (кПробел < 0) {
			return;
		}
		оТеги = tw5ChatTags(сОстаток.slice(1, кПробел));
		сОстаток = сОстаток.slice(кПробел + 1);
	}
	if (сОстаток.startsWith(':')) {
		const кПробел = сОстаток.indexOf(' ');
		if (кПробел < 0) {
			return;
		}
		сОстаток = сОстаток.slice(кПробел + 1);
	}
	const кПробел2 = сОстаток.indexOf(' ');
	const сКоманда = кПробел2 >= 0 ? сОстаток.slice(0, кПробел2) : сОстаток;
	const кДвоеточие = сОстаток.indexOf(' :');
	const сХвост = кДвоеточие >= 0 ? сОстаток.slice(кДвоеточие + 2) : '';
	if (сКоманда === 'PRIVMSG') {
		tw5ChatLinhaUsuario(узКоробка, оТеги, сХвост);
	} else if (сКоманда === 'USERNOTICE') {
		tw5ChatLinhaSistema(узКоробка, оТеги, сХвост);
	} else if (сКоманда === 'CLEARCHAT') {
		const сЦель = сХвост.trim().toLowerCase();
		if (!сЦель) {
			узКоробка.textContent = '';
		} else {
			for (const узСтрока of узКоробка.querySelectorAll('[data-user]')) {
				if (узСтрока.dataset.user === сЦель) {
					узСтрока.remove();
				}
			}
		}
	}
}
window.__tw5СоздатьЧатIrc = (чШирина, чВысота) => {
	const узОбертка = document.createElement('div');
	узОбертка.id = 'чат';
	узОбертка.className = 'tw5-chat';
	Object.defineProperties(узОбертка, {
		width: {
			get: () => узОбертка.style.getPropertyValue('--tw5-chat-w'),
			set: значение => узОбертка.style.setProperty('--tw5-chat-w', (Number.isFinite(+значение) ? +значение : 340) + 'px')
		},
		height: {
			get: () => узОбертка.style.getPropertyValue('--tw5-chat-h'),
			set: значение => узОбертка.style.setProperty('--tw5-chat-h', (Number.isFinite(+значение) ? +значение : 250) + 'px')
		}
	});
	узОбертка.width = чШирина;
	узОбертка.height = чВысота;
	const узКоробка = document.createElement('div');
	узКоробка.className = 'tw5-chat-box';
	узКоробка.tabIndex = 0;
	const узСтатус = document.createElement('div');
	узСтатус.className = 'tw5-chat-status';
	узСтатус.textContent = 'Conectando ao chat…';
	узОбертка.appendChild(узКоробка);
	узОбертка.appendChild(узСтатус);
	const сКанал = (window.__tw5КаналВыбран || window.__tw5ПолучитьКаналИзАдреса() || '').toLowerCase();
	if (window.__tw5Platform && window.__tw5Platform() === 'kick') {
		window.__tw5СоздатьЧатKick(узОбертка, узКоробка, узСтатус, сКанал);
		return узОбертка;
	}
	function tw5Подключить() {
		tw5ChatFechar();
		let узСокет;
		try {
			узСокет = new WebSocket('wss://irc-ws.chat.twitch.tv:443');
		} catch (_) {
			узСтатус.textContent = 'WebSocket indisponível neste navegador.';
			return;
		}
		tw5ChatWs = узСокет;
		let лВходВыполнен = false;
		function tw5Войти() {
			if (лВходВыполнен) {
				return;
			}
			лВходВыполнен = true;
			try {
				узСокет.send('JOIN #' + сКанал + '\r\n');
			} catch (_) {}
			узСтатус.textContent = 'Chat (somente leitura, sem login) — #' + сКанал;
		}
		узСокет.onopen = () => {
			const сНик = 'justinfan' + Math.floor(10000 + Math.random() * 89999);
			try {
				узСокет.send('PASS SCHMOOPIIE\r\n');
				узСокет.send('CAP REQ :twitch.tv/tags twitch.tv/commands\r\n');
				узСокет.send('NICK ' + сНик + '\r\n');
			} catch (_) {}
			setTimeout(tw5Войти, 3000);
		};
		узСокет.onmessage = оСобытие => {
			for (const сСырая of String(оСобытие.data).split('\r\n')) {
				if (сСырая.includes(' CAP * ACK ') || сСырая.includes(' 001 ')) {
					tw5Войти();
				}
				if (!сСырая) {
					continue;
				}
				if (сСырая.startsWith('PING')) {
					try {
						узСокет.send('PONG :tmi.twitch.tv');
					} catch (_) {}
					continue;
				}
				try {
					tw5ChatProcessarLinha(узКоробка, сСырая);
				} catch (_) {}
			}
		};
		узСокет.onclose = () => {
			if (tw5ChatWs === узСокет) {
				tw5ChatWs = null;
				узСтатус.textContent = 'Chat desconectado — reconectando…';
				setTimeout(() => {
					if (document.body.contains(узОбертка)) {
						tw5Подключить();
					}
				}, 3000);
			}
		};
		узСокет.onerror = () => {
			try {
				узСокет.close();
			} catch (_) {}
		};
	}
	tw5Подключить();
	return узОбертка;
};
async function tw5KickJson(сСлаг) {
	const оОтвет = await fetch('https://kick.com/api/v1/channels/' + encodeURIComponent(сСлаг), {cache: 'no-store'});
	if (!оОтвет.ok) {
		throw 'kick api ' + оОтвет.status;
	}
	return оОтвет.json();
}
function tw5KickIso(сДата) {
	if (!сДата) {
		return null;
	}
	const сСтрока = String(сДата);
	const оДата = new Date(сСтрока.replace(' ', 'T') + (/Z$|[+-]\d{2}:?\d{2}$/.test(сСтрока) ? '' : 'Z'));
	return isNaN(оДата) ? null : оДата.toISOString();
}
window.__tw5KickPlayback = async сСлаг => {
	const оДанные = await tw5KickJson(сСлаг);
	const оСтрим = оДанные.livestream || {};
	if (!оСтрим.is_live || !оДанные.playback_url) {
		const оОшибка = new Error('offline');
		оОшибка.tw5Offline = true;
		throw оОшибка;
	}
	return {сАдрес: оДанные.playback_url, сИдКанала: String(оДанные.id)};
};
window.__tw5KickSyntheticGql = async (сНазвание, сКодКанала) => {
	if (сНазвание === 'метаданные канала' || сНазвание === 'метаданные трансляции') {
		const оДанные = await tw5KickJson(сКодКанала);
		const оСтрим = оДанные.livestream || {};
		const оКатегория = (оСтрим.categories || [])[0] || null;
		if (сНазвание === 'метаданные канала') {
			return {data: {user: {
				id: String(оДанные.id),
				displayName: (оДанные.user || {}).username || сКодКанала,
				profileImageURL: (оДанные.user || {}).profile_pic || '',
				description: (оДанные.user || {}).bio || '',
				broadcastSettings: {language: null},
				createdAt: (оДанные.user || {}).created_at || null,
				followers: {totalCount: оДанные.followersCount || 0},
				primaryTeam: null,
				self: null
			}}};
		}
		return {data: {user: {
			login: оДанные.slug || сКодКанала,
			broadcastSettings: {
				title: оСтрим.session_title || null,
				game: оКатегория ? {displayName: оКатегория.name || null, slug: оКатегория.slug || null} : null
			},
			stream: оСтрим.is_live ? {
				id: String(оСтрим.id),
				createdAt: tw5KickIso(оСтрим.created_at),
				type: 'live',
				viewersCount: оСтрим.viewer_count || 0,
				archiveVideo: null
			} : null
		}}};
	}
	throw 'kick-unsupported';
};
function tw5KickAppendContent(узРодитель, сТекст) {
	const мЧасти = String(сТекст).split(/(\[emote:\d+:[^\]]*\])/g);
	for (const сЧасть of мЧасти) {
		const мМатч = сЧасть.match(/^\[emote:(\d+):([^\]]*)\]$/);
		if (мМатч) {
			const узСмайл = document.createElement('img');
			узСмайл.src = 'https://files.kick.com/emotes/' + мМатч[1] + '/fullsize';
			узСмайл.alt = мМатч[2];
			узСмайл.loading = 'lazy';
			узРодитель.appendChild(узСмайл);
		} else if (сЧасть) {
			узРодитель.appendChild(document.createTextNode(сЧасть));
		}
	}
}
function tw5KickRenderMessage(узКоробка, оСообщение) {
	if (!оСообщение || typeof оСообщение.content !== 'string') {
		return;
	}
	const лБылВнизу = tw5ChatEstavaNoFim(узКоробка);
	const узСтрока = document.createElement('div');
	узСтрока.className = 'tw5-chat-line';
	const оОтправитель = оСообщение.sender || {};
	const оЛичность = оОтправитель.identity || {};
	узСтрока.dataset.user = (оОтправитель.slug || '').toLowerCase();
	for (const оБейдж of (оЛичность.badges_v2 || [])) {
		if (оБейдж.selected === false || !оБейдж.image_url) {
			continue;
		}
		const узБейдж = document.createElement('img');
		узБейдж.src = оБейдж.image_url;
		узБейдж.className = 'tw5-chat-badge';
		узБейдж.alt = '';
		узСтрока.appendChild(узБейдж);
	}
	const узИмя = document.createElement('span');
	узИмя.className = 'tw5-chat-user';
	узИмя.textContent = оОтправитель.username || 'anon';
	if (/^#[0-9a-f]{6}$/i.test(оЛичность.color || '')) {
		узИмя.style.color = оЛичность.color;
	}
	узСтрока.appendChild(узИмя);
	узСтрока.appendChild(document.createTextNode(': '));
	tw5KickAppendContent(узСтрока, оСообщение.content);
	узКоробка.appendChild(узСтрока);
	tw5ChatLimpar(узКоробка);
	if (лБылВнизу) {
		узКоробка.scrollTop = узКоробка.scrollHeight;
	}
}
let tw5KickHistoryPrefix = null;
function tw5KickRenderBatch(узКоробка, мСообщения, мВиденные) {
	const мНовые = мСообщения.filter(оМ => оМ && оМ.id && !мВиденные.has(оМ.id)).sort((оА, оБ) => String(оА.created_at).localeCompare(String(оБ.created_at)));
	for (const оМ of мНовые) {
		мВиденные.add(оМ.id);
		tw5KickRenderMessage(узКоробка, оМ);
	}
	return мНовые.length;
}
async function tw5KickHistoryFetch(сЧатId) {
	const сАдрес = 'https://web.kick.com/api/v1/chat/' + encodeURIComponent(сЧатId) + '/history';
	const мВарианты = [];
	if (tw5KickHistoryPrefix) {
		мВарианты.push(tw5KickHistoryPrefix);
	}
	for (const сВариант of [сАдрес, 'https://proxy.cors.dev/' + сАдрес, 'https://proxy.corsfix.com/?' + сАдрес]) {
		if (!мВарианты.includes(сВариант)) {
			мВарианты.push(сВариант);
		}
	}
	for (const сВариант of мВарианты) {
		try {
			const оКонтроллер = new AbortController();
			const чТаймер = setTimeout(() => оКонтроллер.abort(), 8000);
			let оОтвет;
			try {
				оОтвет = await fetch(сВариант, {cache: 'no-store', signal: оКонтроллер.signal});
			} finally {
				clearTimeout(чТаймер);
			}
			if (оОтвет.ok) {
				const оДанные = await оОтвет.json();
				const мСообщения = ((оДанные.data || {}).messages) || [];
				if (мСообщения.length) {
					tw5KickHistoryPrefix = сВариант;
					return мСообщения;
				}
			}
		} catch (_) {}
	}
	return null;
}
function tw5KickPolling(узОбертка, узКоробка, узСтатус, сЧатId, мВиденные) {
	узСтатус.textContent = 'Chat (somente leitura) — atualizando…';
	let кНеудач = 0;
	async function tw5Тик() {
		if (!document.body.contains(узОбертка)) {
			return;
		}
		const мСообщения = await tw5KickHistoryFetch(сЧатId).catch(() => null);
		if (мСообщения) {
			кНеудач = 0;
			if (tw5KickRenderBatch(узКоробка, мСообщения, мВиденные)) {
				узСтатус.textContent = 'Chat (somente leitura) — atualizando…';
			}
		} else if (++кНеудач >= 3) {
			узСтатус.textContent = 'Sem conexão com o chat da Kick — tentando de novo…';
		}
	}
	tw5Тик();
	tw5KickTimer = setInterval(tw5Тик, 3000);
}
async function tw5KickToken() {
	const сЮИД = crypto.randomUUID ? crypto.randomUUID() : 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, сСимвол => {
		const кСлучай = Math.random() * 16 | 0;
		return (сСимвол === 'x' ? кСлучай : (кСлучай & 3 | 8)).toString(16);
	});
	const сТело = JSON.stringify({client_id: сЮИД});
	const мВарианты = [
		'https://proxy.corsfix.com/?https://web.kick.com/api/v1/realtime/auth/connection',
		'https://web.kick.com/api/v1/realtime/auth/connection'
	];
	for (const сАдрес of мВарианты) {
		try {
			const оОтвет = await fetch(сАдрес, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: сТело, cache: 'no-store'});
			if (оОтвет.ok) {
				const оДанные = await оОтвет.json();
				if (оДанные.data && оДанные.data.token) {
					return оДанные.data.token;
				}
			}
		} catch (_) {}
	}
	return null;
}
function tw5KickCentrifugo(узОбертка, узКоробка, узСтатус, сСлаг, сЧатId, мВиденные, фПриНеудаче) {
	(async () => {
		const сТокен = await tw5KickToken().catch(() => null);
		if (!сТокен) {
			фПриНеудаче();
			return;
		}
		const мАдреса = [
			'wss://realtime.us-east-1.platform.kick.com/connection/websocket',
			'wss://realtime.us-west-2.platform.kick.com/connection/websocket'
		];
		let кПопытка = 0;
		function tw5ПодключитьKick() {
			if (!document.body.contains(узОбертка)) {
				return;
			}
			if (кПопытка >= мАдреса.length) {
				фПриНеудаче();
				return;
			}
			let узСокет;
			try {
				узСокет = new WebSocket(мАдреса[кПопытка++]);
			} catch (_) {
				tw5ПодключитьKick();
				return;
			}
			tw5ChatWs = узСокет;
			let лПодписка = false;
			const чТаймаут = setTimeout(() => {
				try {
					узСокет.close();
				} catch (_) {}
			}, 9000);
			узСокет.onopen = () => {
				try {
					узСокет.send(JSON.stringify({connect: {token: сТокен, name: 'js'}, id: 1}));
				} catch (_) {}
			};
			узСокет.onmessage = оСобытие => {
				let оКадр;
				try {
					оКадр = JSON.parse(String(оСобытие.data));
				} catch (_) {
					return;
				}
				if (оКадр.ping) {
					try {
						узСокет.send(JSON.stringify({pong: {}}));
					} catch (_) {}
					return;
				}
				if (оКадр.connect && !лПодписка) {
					лПодписка = true;
					clearTimeout(чТаймаут);
					try {
						узСокет.send(JSON.stringify({subscribe: {channel: 'chatrooms.' + сЧатId + '.v2'}, id: 2}));
					} catch (_) {}
					узСтатус.textContent = 'Chat (somente leitura, sem login) — #' + сСлаг;
				}
				if (оКадр.push && оКадр.push.pub && оКадр.push.pub.data && typeof оКадр.push.pub.data.data === 'string') {
					try {
						const оСообщение = JSON.parse(оКадр.push.pub.data.data);
						if (оСообщение && оСообщение.id && !мВиденные.has(оСообщение.id)) {
							мВиденные.add(оСообщение.id);
							tw5KickRenderMessage(узКоробка, оСообщение);
						}
					} catch (_) {}
				}
			};
			узСокет.onclose = () => {
				clearTimeout(чТаймаут);
				if (tw5ChatWs === узСокет) {
					tw5ChatWs = null;
				}
				if (document.body.contains(узОбертка)) {
					if (!лПодписка) {
						tw5ПодключитьKick();
					} else {
						setTimeout(tw5ПодключитьKick, 3000);
					}
				}
			};
			узСокет.onerror = () => {
				try {
					узСокет.close();
				} catch (_) {}
			};
		}
		tw5ПодключитьKick();
	})();
}
function tw5KickPusher(узОбертка, узКоробка, узСтатус, сСлаг, сЧатId, мВиденные, фПриНеудаче) {
	let лПодписка = false;
	let узСокет;
	try {
		узСокет = new WebSocket('wss://ws-us2.pusher.com/app/34bf7a0ff419a2a775b9?protocol=7&client=js&version=8.4.0-rc2&flash=false');
	} catch (_) {
		фПриНеудаче();
		return;
	}
	tw5ChatWs = узСокет;
	const чТаймаут = setTimeout(() => {
		if (!лПодписка) {
			try {
				узСокет.close();
			} catch (_) {}
		}
	}, 10000);
	tw5KickTimer = setInterval(() => {
		try {
			if (узСокет.readyState === 1) {
				узСокет.send(JSON.stringify({event: 'pusher:ping', data: {}}));
			}
		} catch (_) {}
	}, 50000);
	узСокет.onmessage = оСобытие => {
		let оКадр;
		try {
			оКадр = JSON.parse(String(оСобытие.data));
		} catch (_) {
			return;
		}
		if (оКадр.event === 'pusher:ping') {
			try {
				узСокет.send(JSON.stringify({event: 'pusher:pong', data: {}}));
			} catch (_) {}
			return;
		}
		if (оКадр.event === 'pusher:connection_established') {
			try {
				узСокет.send(JSON.stringify({event: 'pusher:subscribe', data: {channel: 'chatrooms.' + сЧатId + '.v2'}}));
			} catch (_) {}
			return;
		}
		if (оКадр.event === 'pusher_internal:subscription_succeeded') {
			лПодписка = true;
			clearTimeout(чТаймаут);
			узСтатус.textContent = 'Chat (somente leitura, sem login) — #' + сСлаг;
			return;
		}
		if (String(оКадр.event || '').includes('ChatMessageEvent') && typeof оКадр.data === 'string') {
			try {
				const оСообщение = JSON.parse(оКадр.data);
				if (оСообщение && оСообщение.id && !мВиденные.has(оСообщение.id)) {
					мВиденные.add(оСообщение.id);
					tw5KickRenderMessage(узКоробка, оСообщение);
				}
			} catch (_) {}
		}
	};
	узСокет.onclose = () => {
		clearTimeout(чТаймаут);
		if (tw5ChatWs === узСокет) {
			tw5ChatWs = null;
		}
		if (document.body.contains(узОбертка)) {
			if (!лПодписка) {
				фПриНеудаче();
			} else {
				setTimeout(() => {
					if (document.body.contains(узОбертка)) {
						tw5KickPusher(узОбертка, узКоробка, узСтатус, сСлаг, сЧатId, мВиденные, фПриНеудаче);
					}
				}, 3000);
			}
		}
	};
	узСокет.onerror = () => {
		try {
			узСокет.close();
		} catch (_) {}
	};
}
window.__tw5СоздатьЧатKick = (узОбертка, узКоробка, узСтатус, сСлаг) => {
	const мВиденные = new Set();
	tw5KickJson(сСлаг).then(async оДанные => {
		const сЧатId = (оДанные.chatroom && оДанные.chatroom.id) || оДанные.id;
		try {
			const мНачальные = await tw5KickHistoryFetch(сЧатId);
			if (мНачальные && document.body.contains(узОбертка)) {
				tw5KickRenderBatch(узКоробка, мНачальные, мВиденные);
			}
		} catch (_) {}
		if (!document.body.contains(узОбертка)) {
			return;
		}
		const фПоллинг = () => tw5KickPolling(узОбертка, узКоробка, узСтатус, сЧатId, мВиденные);
		tw5KickPusher(узОбертка, узКоробка, узСтатус, сСлаг, сЧатId, мВиденные, фПоллинг);
	}).catch(() => {
		узСтатус.textContent = 'Não foi possível carregar o chat da Kick.';
	});
};
function tw5AbrirCanal(сПлатформа, сКанал) {
	window.__tw5ПлатформаВыбрана = сПлатформа;
	window.__tw5КаналВыбран = сКанал;
	try {
		const оАдрес = new URL(location.href);
		оАдрес.searchParams.set('channel', сКанал);
		if (сПлатформа === 'kick') {
			оАдрес.searchParams.set('platform', 'kick');
		} else {
			оАдрес.searchParams.delete('platform');
		}
		оАдрес.hash = '';
		history.pushState(null, '', оАдрес.toString());
	} catch (_) {}
	const узСтарт = document.getElementById('tw5-старт');
	if (узСтарт) {
		узСтарт.hidden = true;
	}
	const узБаннер = document.getElementById('tw5-banner-ao-vivo');
	if (узБаннер) {
		узБаннер.hidden = true;
	}
	if (window.__tw5ЗапуститьПлеер) {
		window.__tw5ЗапуститьПлеер();
	}
	if (window.__tw5AtualizarBotaoEstrela) {
		window.__tw5AtualizarBotaoEstrela();
	}
}
const TW5_FAV_KEY = 'tw5-favorites';
window.__tw5FavMem = [];
function tw5FavLer() {
	try {
		const мСписок = JSON.parse(localStorage.getItem(TW5_FAV_KEY) || '[]');
		if (Array.isArray(мСписок)) {
			return мСписок.filter(оФ => оФ && (оФ.p === 'twitch' || оФ.p === 'kick') && typeof оФ.c === 'string' && /^[a-z0-9_]{1,25}$/.test(оФ.c));
		}
	} catch (_) {}
	return window.__tw5FavMem;
}
function tw5FavSalvar(мСписок) {
	window.__tw5FavMem = мСписок;
	try {
		localStorage.setItem(TW5_FAV_KEY, JSON.stringify(мСписок));
	} catch (_) {}
}
function tw5FavChave(оФ) {
	return оФ.p + ':' + оФ.c;
}
window.__tw5EhFavorito = (сПлатформа, сКанал) => tw5FavLer().some(оФ => оФ.p === сПлатформа && оФ.c === сКанал);
window.__tw5AlternarFavorito = (сПлатформа, сКанал) => {
	const мСписок = tw5FavLer();
	const кИндекс = мСписок.findIndex(оФ => оФ.p === сПлатформа && оФ.c === сКанал);
	let лNowFavorito;
	if (кИндекс >= 0) {
		мСписок.splice(кИндекс, 1);
		лNowFavorito = false;
	} else {
		мСписок.push({p: сПлатформа, c: сКанал});
		лNowFavorito = true;
	}
	tw5FavSalvar(мСписок);
	if (window.__tw5RenderFavoritos) {
		window.__tw5RenderFavoritos();
	}
	if (window.__tw5AtualizarBotaoEstrela) {
		window.__tw5AtualizarBotaoEstrela();
	}
	return лNowFavorito;
};
window.__tw5AtualizarBotaoEstrela = () => {
	const узEstrela = document.getElementById('tw5-fav');
	if (!узEstrela) {
		return;
	}
	const сПлатформа = window.__tw5Platform ? window.__tw5Platform() : 'twitch';
	const сКанал = (window.__tw5КаналВыбран || window.__tw5ПолучитьКаналИзАдреса() || '').toLowerCase();
	const лФав = сКанал && window.__tw5EhFavorito(сПлатформа, сКанал);
	узEstrela.classList.toggle('favoritado', Boolean(лФав));
	узEstrela.title = лФав ? 'Remover dos favoritos' : 'Favoritar canal';
};
window.__tw5RenderFavoritos = () => {
	const узCaixa = document.getElementById('tw5-favoritos-box');
	const узLista = document.getElementById('tw5-favoritos');
	if (!узCaixa || !узLista) {
		return;
	}
	const мСписок = tw5FavLer();
	узCaixa.hidden = !мСписок.length;
	узLista.textContent = '';
	for (const оФ of мСписок) {
		const узItem = document.createElement('span');
		узItem.className = 'tw5-fav-item';
		узItem.dataset.p = оФ.p;
		узItem.dataset.c = оФ.c;
		const узAoVivo = document.createElement('span');
		узAoVivo.className = 'tw5-fav-live';
		узAoVivo.hidden = true;
		узAoVivo.textContent = '● AO VIVO';
		const узAbrir = document.createElement('button');
		узAbrir.type = 'button';
		узAbrir.className = 'tw5-fav-open';
		узAbrir.textContent = (оФ.p === 'kick' ? '🎬 ' : '📺 ') + '@' + оФ.c;
		узAbrir.addEventListener('click', () => tw5AbrirCanal(оФ.p, оФ.c));
		const узRemover = document.createElement('button');
		узRemover.type = 'button';
		узRemover.className = 'tw5-fav-remove';
		узRemover.title = 'Remover dos favoritos';
		узRemover.textContent = '×';
		узRemover.addEventListener('click', () => {
			window.__tw5AlternarFavorito(оФ.p, оФ.c);
		});
		узItem.appendChild(узAoVivo);
		узItem.appendChild(узAbrir);
		узItem.appendChild(узRemover);
		узLista.appendChild(узItem);
	}
};
async function tw5StatusTwitch(сСлаг) {
	const сЗапрос = 'query($l:String!){user(login:$l){displayName stream{viewersCount createdAt}}}';
	const оОтвет = await fetch('https://gql.twitch.tv/gql', {
		method: 'POST',
		headers: {'Client-ID': 'kimne78kx3ncx6brgo4mv6wki5h1ko', 'Content-Type': 'text/plain;charset=UTF-8'},
		body: JSON.stringify({query: сЗапрос, variables: {l: сСлаг}}),
		cache: 'no-store'
	});
	if (!оОтвет.ok) {
		throw 'twitch status';
	}
	const оДанные = await оОтвет.json();
	const оЮзер = ((оДанные.data || {}).user) || {};
	const оСтрим = оЮзер.stream || null;
	return {live: Boolean(оСтрим), viewers: оСтрим ? оСтрим.viewersCount || 0 : 0, name: оЮзер.displayName || сСлаг, id: оСтрим ? String(оСтрим.createdAt) : ''};
}
async function tw5StatusKick(сСлаг) {
	const оДанные = await tw5KickJson(сСлаг);
	const оСтрим = оДанные.livestream || {};
	return {live: Boolean(оСтрим.is_live), viewers: оСтрим.viewer_count || 0, name: (оДанные.user || {}).username || сСлаг, id: String(оСтрим.id || '')};
}
const tw5FavEstado = {};
const tw5FavDispensados = new Set();
function tw5MostrarBanner(оФ, оСтатус) {
	const узБаннер = document.getElementById('tw5-banner-ao-vivo');
	const узBtn = document.getElementById('tw5-banner-btn');
	if (!узБаннер || !узBtn) {
		return;
	}
	узBtn.textContent = '🔴 ' + оСтатус.name + ' está ao vivo na ' + (оФ.p === 'kick' ? 'Kick' : 'Twitch') + ' · ' + Number(оСтатус.viewers || 0).toLocaleString('pt-BR') + ' assistindo — Assistir';
	узБаннер.dataset.chave = tw5FavChave(оФ) + ':' + оСтатус.id;
	узBtn.onclick = () => {
		tw5FavDispensados.add(узБаннер.dataset.chave);
		узБаннер.hidden = true;
		tw5AbrirCanal(оФ.p, оФ.c);
	};
	узБаннер.hidden = false;
}
window.__tw5DispensarBanner = () => {
	const узБаннер = document.getElementById('tw5-banner-ao-vivo');
	if (узБаннер) {
		if (узБаннер.dataset.chave) {
			tw5FavDispensados.add(узБаннер.dataset.chave);
		}
		узБаннер.hidden = true;
	}
};
async function tw5MonitorTick() {
	const мСписок = tw5FavLer();
	for (const оФ of мСписок) {
		try {
			const оСтатус = оФ.p === 'kick' ? await tw5StatusKick(оФ.c) : await tw5StatusTwitch(оФ.c);
			const сChave = tw5FavChave(оФ);
			const узAoVivo = document.querySelector('.tw5-fav-item[data-p="' + оФ.p + '"][data-c="' + оФ.c + '"] .tw5-fav-live');
			if (узAoVivo) {
				узAoVivo.hidden = !оСтатус.live;
				if (оСтатус.live) {
					узAoVivo.textContent = '● AO VIVO · ' + Number(оСтатус.viewers || 0).toLocaleString('pt-BR');
				}
			}
			const оEstava = tw5FavEstado[сChave];
			tw5FavEstado[сChave] = оСтатус;
			if (оСтатус.live && (!оEstava || !оEstava.live) && !tw5FavDispensados.has(сChave + ':' + оСтатус.id)) {
				tw5MostrarBanner(оФ, оСтатус);
			}
		} catch (_) {}
	}
}
let tw5FavTimer = null;
window.__tw5IniciarMonitorFavoritos = () => {
	if (tw5FavTimer) {
		return;
	}
	tw5MonitorTick();
	tw5FavTimer = setInterval(tw5MonitorTick, 30000);
};
</script>'''

SHIM = SHIM.replace('__I18N_EN__', js_string(I18N_EN))
SHIM = SHIM.replace('__I18N_RU__', js_string(I18N_RU))
SHIM = SHIM.replace('__REPORT_HTML__', js_string(report_html))
SHIM = SHIM.replace('__REPORT_CSS__', js_string(REPORT_CSS))
SHIM = SHIM.replace('__WORKER_SRC__', js_string(WORKER_SRC))
assert '__I18N_' not in SHIM and '__WORKER_SRC__' not in SHIM

# ---------------------------------------------------------------- html assembly
html = read('player.html')
html = patch(html, 'href=manifest.svg', 'href="%s"' % MANIFEST_SVG, 'html: favicon data URI')
html = patch(html,
    '<script src=common.js defer></script><script src=player.js defer></script>'
    '<link rel=stylesheet href=common.css><link rel=stylesheet href=player.css>',
    '<style>' + START_CSS + '</style><style>' + common_css + '</style><style>' + player_css + '</style>\n' + SHIM,
    'html: inline CSS + shim (scripts moved to end of body)')
html = patch(html, 'xlink:href=player.svg#svg-help',
    'xlink:href=#svg-help', 'html: help icon inline (Chrome blocks <use> to data: SVG)')
_m_help = re.search(r'<symbol id="svg-help"[^>]*>.*?</symbol>', read('player.svg'), flags=re.S)
assert _m_help, 'svg-help symbol not found in player.svg'
_idx = html.rfind('</svg>')
html = html[:_idx] + _m_help.group(0) + html[_idx:]
print('patch ok: html: inline svg-help symbol into sprite defs')
html = patch(html, '<body hidden>', '<body hidden>' + START_HTML, 'html: start screen markup')
HOME_BUTTON = ('<button id=tw5-home class="кнопка элементпанели можнотыкать" type=button title="Página inicial">'
    '<svg xmlns=http://www.w3.org/2000/svg viewBox="0 0 24 24" width="18" height="18" fill="currentColor" aria-hidden="true"><path d="M12 3l9 8h-3v9h-5v-6h-2v6H6v-9H3z"/></svg></button>')
html = patch(html, '<a id=названиетрансляции', HOME_BUTTON + '<a id=названиетрансляции', 'html: Home button in top bar')
FS_BUTTON = ('<button id=tw5-fs class="кнопка элементпанели можнотыкать" type=button title="Tela cheia">'
    '<svg xmlns=http://www.w3.org/2000/svg viewBox="0 0 24 24" width="18" height="18" fill="currentColor" aria-hidden="true"><path d="M4 4h6v2H6v4H4zM14 4h6v6h-2V6h-4zM4 14h2v4h4v2H4zM18 14h2v6h-6v-2h4z"/></svg></button>')
html = patch(html, '<button id=tw5-home', FS_BUTTON + '<button id=tw5-home', 'html: Fullscreen button in top bar')
STAR_BUTTON = ('<button id=tw5-fav class="кнопка элементпанели можнотыкать" type=button title="Favoritar canal">'
    '<svg xmlns=http://www.w3.org/2000/svg viewBox="0 0 24 24" width="18" height="18" fill="currentColor" aria-hidden="true"><path d="M12 2.5l2.9 6 6.6.9-4.8 4.6 1.2 6.5L12 17.4l-5.9 3.1 1.2-6.5L2.5 9.4l6.6-.9z"/></svg></button>')
html = patch(html, '<button id=tw5-fs', STAR_BUTTON + '<button id=tw5-fs', 'html: Favorite star button in top bar')
assert '</script' not in common.lower() and '</script' not in player.lower()
BOOTSTRAP = (
    '<script type="text/plain" id=tw5-src-common>\n' + common + '\n</script>\n'
    '<script type="text/plain" id=tw5-src-player>\n' + player + '\n</script>\n'
    '<script>\n'
    '(function () {\n'
    '\tfunction tw5Внедрить(сИд) {\n'
    "\t\tconst узБлок = document.getElementById(сИд);\n"
    '\t\tif (!узБлок || узБлок.dataset.tw5Внедрен) {\n'
    '\t\t\treturn;\n'
    '\t\t}\n'
    "\t\tузБлок.dataset.tw5Внедрен = '1';\n"
    "\t\tconst узСкрипт = document.createElement('script');\n"
    '\t\tузСкрипт.textContent = узБлок.textContent;\n'
    '\t\tdocument.body.appendChild(узСкрипт);\n'
    '\t}\n'
    '\twindow.__tw5ЗапуститьПлеер = function () {\n'
    "\t\tdocument.body.removeAttribute('hidden');\n"
    "\t\tconst узИгрок = document.getElementById('проигрывательичат');\n"
    '\t\tif (узИгрок) {\n'
    '\t\t\tузИгрок.hidden = false;\n'
    '\t\t}\n'
    "\t\tconst узСтарт = document.getElementById('tw5-старт');\n"
    '\t\tif (узСтарт) {\n'
    '\t\t\tузСтарт.hidden = true;\n'
    '\t\t}\n'
    "\t\ttw5Внедрить('tw5-src-common');\n"
    "\t\ttw5Внедрить('tw5-src-player');\n"
    '\t};\n'
    '\tif (window.__tw5ПолучитьКаналИзАдреса()) {\n'
    '\t\twindow.__tw5ЗапуститьПлеер();\n'
    '\t} else if (window.__tw5ПоказатьСтарт) {\n'
    '\t\twindow.__tw5ПоказатьСтарт();\n'
    '\t}\n'
    "\tconst узДомой = document.getElementById('tw5-home');\n"
    '\tif (узДомой) {\n'
    "\t\tузДомой.addEventListener('click', () => {\n"
    '\t\t\ttry {\n'
    '\t\t\t\tconst оАдрес = new URL(location.href);\n'
    "\t\t\t\toАдрес.searchParams.delete('channel');\n"
    "\t\t\t\toАдрес.searchParams.delete('platform');\n"
    "\t\t\t\toАдрес.hash = '';\n"
    "\t\t\t\thistory.pushState(null, '', оАдрес.toString());\n"
    '\t\t\t\tlocation.reload();\n'
    '\t\t\t} catch (_) {\n'
    '\t\t\t\ttry {\n'
    '\t\t\t\t\tlocation.href = location.pathname;\n'
    '\t\t\t\t} catch (_) {}\n'
    '\t\t\t}\n'
    '\t\t});\n'
    '\t}\n'
    "\tconst узФс = document.getElementById('tw5-fs');\n"
    '\tif (узФс) {\n'
    "\t\tузФс.addEventListener('click', () => {\n"
    '\t\t\tif (window.Tw5Fullscreen && window.Tw5Fullscreen.setFullscreen) {\n'
    '\t\t\t\twindow.__tw5Фулскрин = !window.__tw5Фулскрин;\n'
    '\t\t\t\ttry {\n'
    '\t\t\t\t\twindow.Tw5Fullscreen.setFullscreen(Boolean(window.__tw5Фулскрин));\n'
    '\t\t\t\t} catch (_) {}\n'
    '\t\t\t}\n'
    '\t\t\ttry {\n'
    '\t\t\t\tif (!document.fullscreenElement && document.documentElement.requestFullscreen) {\n'
    '\t\t\t\t\tconst оПромисФс = document.documentElement.requestFullscreen();\n'
    '\t\t\t\t\tif (оПромисФс && оПромисФс.catch) {\n'
    '\t\t\t\t\t\toПромисФс.catch(() => {});\n'
    '\t\t\t\t\t}\n'
    '\t\t\t\t} else if (document.fullscreenElement && document.exitFullscreen) {\n'
    '\t\t\t\t\tconst оПромисВыхода = document.exitFullscreen();\n'
    '\t\t\t\t\tif (оПромисВыхода && оПромисВыхода.catch) {\n'
    '\t\t\t\t\t\toПромисВыхода.catch(() => {});\n'
    '\t\t\t\t\t}\n'
    '\t\t\t\t}\n'
    '\t\t\t} catch (_) {}\n'
    '\t\t});\n'
    "\t\tdocument.addEventListener('fullscreenchange', () => {\n"
    '\t\t\tif (!document.fullscreenElement && window.__tw5Фулскрин && window.Tw5Fullscreen) {\n'
    '\t\t\t\twindow.__tw5Фулскрин = false;\n'
    '\t\t\t\ttry {\n'
    '\t\t\t\t\twindow.Tw5Fullscreen.setFullscreen(false);\n'
    '\t\t\t\t} catch (_) {}\n'
    '\t\t\t}\n'
    '\t\t});\n'
    '\t}\n'
    "\tconst узEstrela = document.getElementById('tw5-fav');\n"
    '\tif (узEstrela) {\n'
    "\t\tузEstrela.addEventListener('click', () => {\n"
    "\t\t\tconst сПлатформа = window.__tw5Platform ? window.__tw5Platform() : 'twitch';\n"
    "\t\t\tconst сКаналФав = (window.__tw5КаналВыбран || window.__tw5ПолучитьКаналИзАдреса() || '').toLowerCase();\n"
    '\t\t\tif (сКаналФав && window.__tw5AlternarFavorito) {\n'
    '\t\t\t\twindow.__tw5AlternarFavorito(сПлатформа, сКаналФав);\n'
    '\t\t\t}\n'
    '\t\t});\n'
    '\t}\n'
    "\tconst узБаннерX = document.getElementById('tw5-banner-x');\n"
    '\tif (узБаннерX) {\n'
    "\t\tузБаннерX.addEventListener('click', () => {\n"
    "\t\t\tconst узБаннер = document.getElementById('tw5-banner-ao-vivo');\n"
    '\t\t\tif (узБаннер) {\n'
    '\t\t\t\tif (window.__tw5DispensarBanner) {\n'
    '\t\t\t\t\twindow.__tw5DispensarBanner();\n'
    '\t\t\t\t} else {\n'
    '\t\t\t\t\tузБаннер.hidden = true;\n'
    '\t\t\t\t}\n'
    '\t\t\t}\n'
    '\t\t});\n'
    '\t}\n'
    '\tif (window.__tw5RenderFavoritos) {\n'
    '\t\twindow.__tw5RenderFavoritos();\n'
    '\t}\n'
    '\tif (window.__tw5IniciarMonitorFavoritos) {\n'
    '\t\twindow.__tw5IniciarMonitorFavoritos();\n'
    '\t}\n'
    '\tif (window.__tw5AtualizarBotaoEstrela) {\n'
    '\t\twindow.__tw5AtualizarBotaoEstrela();\n'
    '\t}\n'
    '\tfunction tw5Focussaveis() {\n'
    "\t\treturn Array.from(document.querySelectorAll('button:not([disabled]),a[href],input,select,textarea,[tabindex=\"0\"]')).filter(узEl => {\n"
    '\t\t\tif (узEl.hidden) {\n'
    '\t\t\t\treturn false;\n'
    '\t\t\t}\n'
    '\t\t\tconst оRet = узEl.getBoundingClientRect();\n'
    "\t\t\tconst оStyle = getComputedStyle(узEl);\n"
    "\t\t\treturn оRet.width > 0 && оRet.height > 0 && оStyle.visibility !== 'hidden' && оStyle.display !== 'none';\n"
    '\t\t});\n'
    '\t}\n'
    '\tfunction tw5MoverFoco(кDx, кDy) {\n'
    '\t\tconst мEls = tw5Focussaveis();\n'
    '\t\tif (!мEls.length) {\n'
    '\t\t\treturn false;\n'
    '\t\t}\n'
    '\t\tconst узАт = document.activeElement;\n'
    '\t\tif (!узАт || узАт === document.body || !мEls.includes(узАт)) {\n'
    '\t\t\tconst узПервый = мEls[0];\n'
    '\t\t\tif (узПервый) {\n'
    '\t\t\t\tузПервый.focus();\n'
    '\t\t\t\treturn true;\n'
    '\t\t\t}\n'
    '\t\t\treturn false;\n'
    '\t\t}\n'
    '\t\tconst оR1 = узАт.getBoundingClientRect();\n'
    '\t\tconst кCx1 = оR1.left + оR1.width / 2;\n'
    '\t\tconst кCy1 = оR1.top + оR1.height / 2;\n'
    '\t\tlet узЛучший = null;\n'
    '\t\tlet кЛучший = Infinity;\n'
    '\t\tfor (const узEl of мEls) {\n'
    '\t\t\tif (узEl === узАт) {\n'
    '\t\t\t\tcontinue;\n'
    '\t\t\t}\n'
    '\t\t\tconst оR = узEl.getBoundingClientRect();\n'
    '\t\t\tconst кDx2 = (оR.left + оR.width / 2) - кCx1;\n'
    '\t\t\tconst кDy2 = (оR.top + оR.height / 2) - кCy1;\n'
    '\t\t\tif (кDx > 0 && кDx2 <= 4) continue;\n'
    '\t\t\tif (кDx < 0 && кDx2 >= -4) continue;\n'
    '\t\t\tif (кDy > 0 && кDy2 <= 4) continue;\n'
    '\t\t\tif (кDy < 0 && кDy2 >= -4) continue;\n'
    '\t\t\tconst кПрим = Math.abs(кDx > 0 ? кDx2 : кDx < 0 ? -кDx2 : кDy > 0 ? кDy2 : -кDy2);\n'
    '\t\t\tconst кПерп = Math.abs(кDx !== 0 ? кDy2 : кDx2);\n'
    '\t\t\tconst кPont = кПрим + кПерп * 3;\n'
    '\t\t\tif (кPont < кЛучший) {\n'
    '\t\t\t\tкЛучший = кPont;\n'
    '\t\t\t\tузЛучший = узEl;\n'
    '\t\t\t}\n'
    '\t\t}\n'
    '\t\tif (узЛучший) {\n'
    '\t\t\tузЛучший.focus();\n'
    '\t\t\treturn true;\n'
    '\t\t}\n'
    '\t\treturn false;\n'
    '\t}\n'
    "\tdocument.addEventListener('keydown', оСобытие => {\n"
    '\t\tconst сКлавиша = оСобытие.key;\n'
    "\t\tconst лСтрела = сКлавиша === 'ArrowUp' || сКлавиша === 'ArrowDown' || сКлавиша === 'ArrowLeft' || сКлавиша === 'ArrowRight';\n"
    '\t\tif (лСтрела || сКлавиша === \'Enter\') {\n'
    '\t\t\ttry {\n'
    "\t\t\t\tdocument.dispatchEvent(new PointerEvent('pointermove', {bubbles: true, clientX: innerWidth / 2, clientY: innerHeight / 2}));\n"
    '\t\t\t} catch (_) {}\n'
    '\t\t}\n'
    '\t\tconst узАт = document.activeElement;\n'
    "\t\tif (узАт && узАт.classList && узАт.classList.contains('tw5-chat-box')) {\n"
    "\t\t\tif (сКлавиша === 'ArrowDown') {\n"
    '\t\t\t\tузАт.scrollTop += 90;\n'
    '\t\t\t\tоСобытие.preventDefault();\n'
    '\t\t\t\treturn;\n'
    '\t\t\t}\n'
    "\t\t\tif (сКлавиша === 'ArrowUp') {\n"
    '\t\t\t\tузАт.scrollTop -= 90;\n'
    '\t\t\t\tоСобытие.preventDefault();\n'
    '\t\t\t\treturn;\n'
    '\t\t\t}\n'
    '\t\t}\n'
    '\t\tif (лСтрела) {\n'
    "\t\t\tconst кDx = сКлавиша === 'ArrowRight' ? 1 : сКлавиша === 'ArrowLeft' ? -1 : 0;\n"
    "\t\t\tconst кDy = сКлавиша === 'ArrowDown' ? 1 : сКлавиша === 'ArrowUp' ? -1 : 0;\n"
    '\t\t\tif (tw5MoverFoco(кDx, кDy)) {\n'
    '\t\t\t\tоСобытие.preventDefault();\n'
    '\t\t\t}\n'
    "\t\t} else if (сКлавиша === 'Escape' || сКлавиша === 'BrowserBack' || оСобытие.keyCode === 461 || оСобытие.keyCode === 10009) {\n"
    "\t\t\tconst сТекущий = window.__tw5КаналВыбран || (window.__tw5ПолучитьКаналИзАдреса && window.__tw5ПолучитьКаналИзАдреса());\n"
    '\t\t\tif (сТекущий) {\n'
    "\t\t\t\tconst узДомой2 = document.getElementById('tw5-home');\n"
    '\t\t\t\tif (узДомой2) {\n'
    '\t\t\t\t\tоСобытие.preventDefault();\n'
    '\t\t\t\t\tузДомой2.click();\n'
    '\t\t\t\t}\n'
    '\t\t\t}\n'
    '\t\t}\n'
    '\t});\n'
    '})();\n'
    '</script>\n</body></html>\n'
)
html = html + '\n' + BOOTSTRAP

OUT.write_text(html, encoding='utf-8')
print('written:', OUT, len(html.encode('utf-8')), 'bytes')
