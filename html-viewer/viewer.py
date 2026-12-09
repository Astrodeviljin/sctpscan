#!/usr/bin/env python3
"""
Lecteur HTML local
------------------
Ouvre un dossier contenant des pages .html (avec leurs photos, CSS, etc.)
et les affiche dans ton navigateur, avec :
  - la liste de toutes les pages HTML du dossier (et sous-dossiers) + recherche
  - un onglet "Photos" : galerie de toutes les images, avec agrandissement

Utilisation :
    python viewer.py                 -> utilise le dossier courant
    python viewer.py C:\\chemin\\dossier
    python viewer.py dossier --port 8080

Aucune installation nécessaire (Python 3.7+ seulement).
Tout reste sur ton ordinateur : le serveur n'écoute que sur 127.0.0.1.
"""
import argparse
import functools
import html
import json
import os
import sys
import threading
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import quote

HTML_EXT = {".html", ".htm", ".xhtml"}
IMG_EXT = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".svg", ".avif", ".ico"}
SKIP_DIRS = {".git", "node_modules", "__pycache__"}


def scan(root):
    pages, images = [], []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith("."))
        for name in sorted(filenames, key=str.lower):
            ext = os.path.splitext(name)[1].lower()
            rel = os.path.relpath(os.path.join(dirpath, name), root).replace(os.sep, "/")
            if ext in HTML_EXT:
                pages.append(rel)
            elif ext in IMG_EXT:
                images.append(rel)
    return pages, images


APP_PAGE = r"""<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Lecteur HTML — __TITLE__</title>
<style>
  :root { --bg:#f6f6f4; --panel:#fff; --line:#e2e2de; --text:#1d1d1b; --muted:#6b6b66; --accent:#2f5fd0; }
  @media (prefers-color-scheme: dark) {
    :root { --bg:#161616; --panel:#1f1f1f; --line:#333; --text:#eee; --muted:#9a9a9a; --accent:#7aa2ff; }
  }
  * { box-sizing:border-box; }
  [hidden] { display:none !important; }
  body { margin:0; font:14px/1.4 system-ui, sans-serif; background:var(--bg); color:var(--text);
         display:grid; grid-template-columns:300px 1fr; height:100vh; }
  aside { background:var(--panel); border-right:1px solid var(--line); display:flex; flex-direction:column; min-height:0; }
  header { padding:12px; border-bottom:1px solid var(--line); }
  header h1 { font-size:15px; margin:0 0 2px; }
  header .path { color:var(--muted); font-size:12px; word-break:break-all; }
  .tabs { display:flex; gap:4px; margin-top:10px; }
  .tabs button { flex:1; padding:6px; border:1px solid var(--line); background:transparent; color:var(--text);
                 border-radius:6px; cursor:pointer; font:inherit; }
  .tabs button.on { background:var(--accent); color:#fff; border-color:var(--accent); }
  input[type=search] { width:100%; margin-top:10px; padding:7px 9px; border:1px solid var(--line);
                       border-radius:6px; background:var(--bg); color:var(--text); font:inherit; }
  ul { list-style:none; margin:0; padding:6px; overflow:auto; flex:1; }
  li a { display:block; padding:6px 8px; border-radius:6px; color:var(--text); text-decoration:none; word-break:break-all; }
  li a:hover { background:var(--bg); }
  li a.on { background:var(--accent); color:#fff; }
  li .dir { color:var(--muted); font-size:12px; }
  li a.on .dir { color:#dde; }
  main { display:flex; flex-direction:column; min-width:0; min-height:0; }
  .bar { display:flex; gap:8px; align-items:center; padding:8px 12px; border-bottom:1px solid var(--line); background:var(--panel); }
  .bar .cur { flex:1; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; color:var(--muted); }
  .bar a { color:var(--accent); text-decoration:none; }
  iframe { flex:1; border:0; background:#fff; width:100%; }
  .gallery { flex:1; overflow:auto; padding:12px; display:grid; gap:10px;
             grid-template-columns:repeat(auto-fill, minmax(180px, 1fr)); align-content:start; }
  .gallery figure { margin:0; background:var(--panel); border:1px solid var(--line); border-radius:8px; overflow:hidden; cursor:zoom-in; }
  .gallery img { width:100%; height:160px; object-fit:cover; display:block; background:var(--bg); }
  .gallery figcaption { padding:5px 7px; font-size:12px; color:var(--muted); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
  .empty { padding:40px; color:var(--muted); text-align:center; }
  #lb { position:fixed; inset:0; background:rgba(0,0,0,.9); display:none; align-items:center; justify-content:center; z-index:9; }
  #lb.on { display:flex; }
  #lb img { max-width:92vw; max-height:86vh; }
  #lb .cap { position:absolute; bottom:14px; left:0; right:0; text-align:center; color:#ccc; }
  #lb button { position:absolute; top:50%; transform:translateY(-50%); background:none; border:0; color:#fff;
               font-size:44px; cursor:pointer; padding:20px; }
  #lb .prev { left:0 } #lb .next { right:0 }
  #lb .close { top:30px; right:0; transform:none; font-size:32px; }
  @media (max-width:700px) { body { grid-template-columns:1fr; grid-template-rows:40vh 1fr; } }
</style></head>
<body>
<aside>
  <header>
    <h1>Lecteur HTML</h1>
    <div class="path">__ROOT__</div>
    <div class="tabs">
      <button id="tPages" class="on">Pages (<span id="nP"></span>)</button>
      <button id="tPhotos">Photos (<span id="nI"></span>)</button>
    </div>
    <input type="search" id="q" placeholder="Rechercher…" autofocus>
  </header>
  <ul id="list"></ul>
</aside>
<main>
  <div class="bar"><span class="cur" id="cur">Choisis une page à gauche</span>
    <a id="open" href="#" target="_blank" hidden>Ouvrir dans un onglet ↗</a></div>
  <iframe id="frame" title="Page"></iframe>
  <div class="gallery" id="gal" hidden></div>
</main>
<div id="lb"><button class="close" title="Fermer (Échap)">✕</button><button class="prev">‹</button>
  <img alt=""><button class="next">›</button><div class="cap"></div></div>
<script>
const DATA = __DATA__;
const enc = p => '/files/' + p.split('/').map(encodeURIComponent).join('/');
let mode = 'pages', current = null, shown = [];
const $ = id => document.getElementById(id);
$('nP').textContent = DATA.pages.length; $('nI').textContent = DATA.images.length;

function split(p){ const i = p.lastIndexOf('/'); return i < 0 ? ['', p] : [p.slice(0, i), p.slice(i + 1)]; }
function render(){
  const q = $('q').value.toLowerCase();
  const items = (mode === 'pages' ? DATA.pages : DATA.images).filter(p => p.toLowerCase().includes(q));
  $('list').innerHTML = '';
  if (mode === 'pages') {
    if (!items.length) $('list').innerHTML = '<li class="empty">Aucune page HTML</li>';
    for (const p of items) {
      const [d, f] = split(p), li = document.createElement('li'), a = document.createElement('a');
      a.href = '#' + encodeURIComponent(p); a.className = p === current ? 'on' : '';
      a.innerHTML = '<div></div>' + (d ? '<div class="dir"></div>' : '');
      a.firstChild.textContent = f; if (d) a.lastChild.textContent = d;
      li.appendChild(a); $('list').appendChild(li);
    }
  } else {
    shown = items; $('gal').innerHTML = '';
    if (!items.length) $('gal').innerHTML = '<div class="empty">Aucune image</div>';
    items.forEach((p, i) => {
      const fig = document.createElement('figure'), img = document.createElement('img'), cap = document.createElement('figcaption');
      img.loading = 'lazy'; img.src = enc(p); img.alt = p; cap.textContent = p; cap.title = p;
      fig.append(img, cap); fig.onclick = () => lightbox(i); $('gal').appendChild(fig);
    });
  }
}
function setMode(m){
  mode = m; $('tPages').classList.toggle('on', m === 'pages'); $('tPhotos').classList.toggle('on', m === 'photos');
  $('frame').hidden = m !== 'pages'; $('gal').hidden = m !== 'photos';
  $('list').hidden = m !== 'pages';
  $('cur').textContent = m === 'photos' ? shown.length + ' image(s)' : (current || 'Choisis une page à gauche');
  $('open').hidden = m !== 'pages' || !current;
  render(); if (m === 'photos') $('cur').textContent = shown.length + ' image(s)';
}
function openPage(p){
  current = p; $('frame').src = enc(p); $('cur').textContent = p;
  $('open').href = enc(p); $('open').hidden = false; render();
}
let li = 0;
function lightbox(i){ li = (i + shown.length) % shown.length; const p = shown[li];
  $('lb').querySelector('img').src = enc(p); $('lb').querySelector('.cap').textContent = (li+1) + ' / ' + shown.length + ' — ' + p;
  $('lb').classList.add('on'); }
$('lb').querySelector('.prev').onclick = e => { e.stopPropagation(); lightbox(li - 1); };
$('lb').querySelector('.next').onclick = e => { e.stopPropagation(); lightbox(li + 1); };
$('lb').onclick = e => { if (e.target.tagName !== 'IMG') $('lb').classList.remove('on'); };
document.addEventListener('keydown', e => {
  if (!$('lb').classList.contains('on')) return;
  if (e.key === 'Escape') $('lb').classList.remove('on');
  if (e.key === 'ArrowLeft') lightbox(li - 1);
  if (e.key === 'ArrowRight') lightbox(li + 1);
});
$('tPages').onclick = () => setMode('pages'); $('tPhotos').onclick = () => setMode('photos');
$('q').oninput = () => { render(); if (mode === 'photos') $('cur').textContent = shown.length + ' image(s)'; };
window.onhashchange = () => { const p = decodeURIComponent(location.hash.slice(1)); if (p) { if (mode !== 'pages') setMode('pages'); openPage(p); } };
render();
if (location.hash) window.onhashchange();
else if (DATA.pages.length === 1) location.hash = encodeURIComponent(DATA.pages[0]);
</script></body></html>"""


class Handler(SimpleHTTPRequestHandler):
    root = "."

    def log_message(self, *a):
        pass  # silencieux

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path in ("/", "/index"):
            pages, images = scan(self.root)
            data = json.dumps({"pages": pages, "images": images}).replace("</", "<\\/")
            body = (APP_PAGE.replace("__DATA__", data)
                    .replace("__ROOT__", html.escape(self.root))
                    .replace("__TITLE__", html.escape(os.path.basename(self.root) or self.root))).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return
        if path.startswith("/files/"):
            self.path = self.path[len("/files"):]
            return super().do_GET()
        # Les pages utilisent parfois des liens absolus ("/images/a.jpg") : on les sert aussi.
        return super().do_GET()


def main():
    ap = argparse.ArgumentParser(description="Lecteur local de pages HTML et de photos.")
    ap.add_argument("dossier", nargs="?", default=".", help="dossier à ouvrir (défaut : dossier courant)")
    ap.add_argument("--port", type=int, default=0, help="port (défaut : un port libre)")
    ap.add_argument("--no-browser", action="store_true", help="ne pas ouvrir le navigateur")
    args = ap.parse_args()

    root = os.path.abspath(os.path.expanduser(args.dossier))
    if os.path.isfile(root):  # on a donné directement un fichier .html
        start = os.path.basename(root)
        root = os.path.dirname(root)
    else:
        start = None
    if not os.path.isdir(root):
        sys.exit(f"Dossier introuvable : {root}")

    Handler.root = root
    server = ThreadingHTTPServer(("127.0.0.1", args.port), functools.partial(Handler, directory=root))
    url = f"http://127.0.0.1:{server.server_address[1]}/"
    if start:
        url += "#" + quote(start)
    pages, images = scan(root)
    print(f"Dossier : {root}")
    print(f"{len(pages)} page(s) HTML, {len(images)} image(s)")
    print(f"Ouvre : {url}")
    print("Ctrl+C pour arrêter.")
    if not args.no_browser:
        threading.Timer(0.5, webbrowser.open, [url]).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nArrêté.")


if __name__ == "__main__":
    main()
