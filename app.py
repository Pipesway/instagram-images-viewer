import os, html, re
import urllib.request, urllib.error
import psycopg2
from flask import Flask, request, Response, abort, jsonify

app = Flask(__name__)
HANDLE_RE = re.compile(r"^[a-z0-9._]{1,30}$")

def conn():
    return psycopg2.connect(os.environ["DATABASE_URL"])

def ensure_registry():
    with conn() as c, c.cursor() as cur:
        cur.execute("""create table if not exists cuentas(handle text primary key,
            estado text not null default 'pendiente', mensaje text,
            creada timestamptz default now(), escaneada timestamptz)""")
        cur.execute("""insert into cuentas(handle,estado)
            select table_name,'lista' from information_schema.columns
            where table_schema='public' and column_name='imagen' on conflict do nothing""")

def tables():
    with conn() as c, c.cursor() as cur:
        cur.execute("""select table_name from information_schema.columns
                       where table_schema='public' and column_name='imagen' order by 1""")
        return [r[0] for r in cur.fetchall()]

def estados():
    ensure_registry()
    with conn() as c, c.cursor() as cur:
        cur.execute("select handle, estado, coalesce(mensaje,'') from cuentas")
        return {h: (e, m) for h, e, m in cur.fetchall()}

PAGE = """<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>TrendHunter</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Playfair+Display:wght@600&display=swap" rel="stylesheet">
<style>
:root{--bg:#0f0f12;--panel:#17171c;--line:#2a2a33;--text:#ececf1;--muted:#9a9aa8;--accent:#d4b483}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font-family:Inter,system-ui,sans-serif;-webkit-font-smoothing:antialiased}
a{color:var(--accent);text-decoration:none}a:hover{text-decoration:underline}
header{position:sticky;top:0;z-index:5;background:rgba(15,15,18,.88);backdrop-filter:blur(10px);border-bottom:1px solid var(--line)}
.bar{max-width:1280px;margin:0 auto;padding:14px 24px;display:flex;align-items:center;gap:16px;flex-wrap:wrap}
.brand{font-family:"Playfair Display",serif;font-size:22px;letter-spacing:.3px;margin-right:auto}
.brand small{display:block;font-family:Inter,sans-serif;font-size:11px;color:var(--muted);letter-spacing:1.5px;text-transform:uppercase}
.picker{display:flex;align-items:stretch;gap:8px}
.picker select,.picker #plus{box-sizing:border-box;height:44px;margin:0}
#plus{width:44px;padding:0;justify-content:center;font-size:22px;font-weight:500;line-height:1;flex:none}
select{appearance:none;background:var(--panel) url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='8'%3E%3Cpath d='M1 1l5 5 5-5' fill='none' stroke='%239a9aa8' stroke-width='1.5'/%3E%3C/svg%3E") no-repeat right 14px center;color:var(--text);border:1px solid var(--line);border-radius:10px;padding:10px 38px 10px 14px;font:500 14px Inter,sans-serif;cursor:pointer;min-width:220px}
select:focus,input:focus{outline:2px solid var(--accent);outline-offset:1px}
.btn{background:var(--accent);color:#1a1409;border:0;border-radius:10px;padding:10px 16px;font:600 14px Inter,sans-serif;cursor:pointer;display:inline-flex;align-items:center;gap:6px}
.btn:hover{filter:brightness(1.08)}.btn.ghost{background:transparent;color:var(--text);border:1px solid var(--line)}
main{max-width:1280px;margin:0 auto;padding:28px 24px 64px}
.summary{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:28px}
.stat{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:14px 18px;min-width:140px}
.stat b{display:block;font-size:22px;font-weight:600}.stat span{font-size:12px;color:var(--muted);text-transform:uppercase;letter-spacing:1px}
.badge{display:inline-block;font-size:12px;padding:4px 10px;border-radius:99px;background:#3a2f12;color:#f2d28a;margin-left:8px;vertical-align:middle}
.badge.bad{background:#3a1616;color:#f5a3a3}
.banner{background:var(--panel);border:1px solid var(--line);border-left:3px solid var(--accent);border-radius:10px;padding:14px 18px;margin-bottom:28px;color:var(--muted)}
.banner.bad{border-left-color:#e57373}
.post{margin-bottom:36px}.post h2{display:flex;align-items:baseline;gap:12px;font-size:15px;font-weight:600;margin:0 0 12px;padding-bottom:10px;border-bottom:1px solid var(--line)}
.post h2 .n{color:var(--muted);font-weight:400;font-size:13px}.post h2 a{margin-left:auto;font-size:13px;font-weight:500}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:14px}
.card{position:relative;margin:0;border-radius:12px;overflow:hidden;background:var(--panel);border:1px solid var(--line);aspect-ratio:4/5;cursor:zoom-in;transition:transform .15s,border-color .15s}
.pill{position:absolute;bottom:8px;right:8px;background:#a78bfa;color:#fff;font:600 11px/1 Inter,sans-serif;padding:5px 11px;border-radius:99px;letter-spacing:.4px;pointer-events:none;box-shadow:0 1px 4px rgba(0,0,0,.45)}
.card:hover{transform:translateY(-3px);border-color:var(--accent)}.card img{width:100%;height:100%;object-fit:cover;display:block}
h3.day{font:600 18px "Playfair Display",serif;margin:30px 0 14px;display:flex;align-items:baseline;gap:12px}h3.day .n{font:400 13px Inter,sans-serif;color:var(--muted)}
.empty{text-align:center;color:var(--muted);padding:80px 0}
dialog{background:var(--panel);color:var(--text);border:1px solid var(--line);border-radius:16px;padding:26px;width:min(420px,92vw)}
dialog::backdrop{background:rgba(0,0,0,.6);backdrop-filter:blur(3px)}dialog h3{margin:0 0 6px;font-family:"Playfair Display",serif;font-size:22px}
dialog p{color:var(--muted);font-size:14px;margin:0 0 16px}
input{width:100%;background:var(--bg);color:var(--text);border:1px solid var(--line);border-radius:10px;padding:12px 14px;font:500 15px Inter,sans-serif}
#msg{min-height:20px;font-size:13px;margin:12px 0;color:var(--accent)}.row{display:flex;gap:8px;justify-content:flex-end}
#lb{background:transparent;border:0;padding:0;max-width:96vw;max-height:96vh;width:auto}#lb::backdrop{background:rgba(0,0,0,.9)}
#lb img{max-width:94vw;max-height:92vh;border-radius:8px;display:block}
#nav{z-index:9;position:absolute;top:100%;left:24px;background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:6px;min-width:200px;box-shadow:0 8px 24px rgba(0,0,0,.5)}
#nav[hidden]{display:none}#nav a{display:block;padding:11px 14px;border-radius:8px;color:var(--text);font-weight:500;font-size:14px}#nav a:hover{background:#22222a;text-decoration:none}#nav a.on{color:var(--accent)}
.pc{background:var(--panel);border:1px solid var(--line);border-radius:12px;overflow:hidden;display:flex;flex-direction:column}
.pc .im{position:relative;aspect-ratio:4/5;cursor:zoom-in}.pc img{width:100%;height:100%;object-fit:cover;display:block}
.pc .tag{position:absolute;top:8px;left:8px;font:600 11px/1 Inter,sans-serif;padding:5px 10px;border-radius:99px;background:#a78bfa;color:#fff}.pc .tag.n{background:#4ade80;color:#06240f}
.pc .t{padding:10px 12px 12px;font-size:13px}.pc .t b{display:block;font-weight:600;margin-bottom:3px}.pc .t span{color:var(--muted)}.pc .t a{display:block;margin-top:6px;font-size:12px}
@media(max-width:600px){.bar{padding:12px 14px}main{padding:18px 14px}.grid{grid-template-columns:repeat(2,1fr);gap:8px}select{min-width:0;width:100%}.picker{width:100%}}
</style></head><body>
<header><div class="bar"><button type="button" class="btn ghost" id="menu" aria-label="Menú" title="Menú" style="width:44px;height:44px;padding:0;justify-content:center;font-size:20px">&#9776;</button><div class="brand">TrendHunter</div>
<nav id="nav" hidden><a href="/" class="__A1__">Instagram</a><a href="/newsoon" class="__A2__">New &amp; Soon</a><a href="/trends" class="__A3__">Trends</a></nav>
<form class="picker" method="get" action="__ACTION__"><select name="__PARAM__" aria-label="Selector" onchange="this.form.submit()">__OPTS__</select>
<button type="button" class="btn" id="plus" aria-label="Añadir" title="Añadir">+</button></form></div></header>
<main>__BODY__</main>
<dialog id="dlg"><form id="f"><h3>__DT__</h3><p>__DP__</p>
<input id="h" placeholder="__PH__" autocomplete="off" required><div id="msg"></div>
<div class="row"><button type="button" class="btn ghost" id="cancel">Cancelar</button><button class="btn" id="go">Añadir</button></div></form></dialog>
<dialog id="lb"><img id="lbi" alt=""></dialog>
<script>
const MODE='__MODE__';
const nav=document.getElementById('nav');document.getElementById('menu').onclick=e=>{e.stopPropagation();nav.hidden=!nav.hidden};document.addEventListener('click',e=>{if(!nav.contains(e.target))nav.hidden=true});
const d=document.getElementById('dlg'),m=document.getElementById('msg'),lb=document.getElementById('lb');
document.getElementById('plus').onclick=()=>{m.textContent='';d.showModal();document.getElementById('h').focus()};
document.getElementById('cancel').onclick=()=>d.close();
document.querySelectorAll('.card,.im').forEach(c=>c.onclick=()=>{document.getElementById('lbi').src=c.dataset.src;lb.showModal()});
lb.onclick=()=>lb.close();
const mas=document.getElementById('mas');
if(mas)mas.onclick=async()=>{mas.disabled=true;mas.textContent='Cargando...';
const j=await (await fetch('/mas?antes='+encodeURIComponent(mas.dataset.antes))).json();
const x=document.getElementById('extra');x.insertAdjacentHTML('beforeend',j.html);
x.querySelectorAll('.card').forEach(c=>c.onclick=()=>{document.getElementById('lbi').src=c.dataset.src;lb.showModal()});
if(j.antes){mas.dataset.antes=j.antes;mas.disabled=false;mas.textContent='Mostrar 5 días más'}else{mas.parentNode.remove()}};
document.getElementById('f').onsubmit=async e=>{e.preventDefault();m.textContent='Comprobando...';
const ns=MODE==='ns',base=ns?'/newsoon':'/';
const r=await fetch(ns?'/ns/add':'/add',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(ns?{url:document.getElementById('h').value}:{handle:document.getElementById('h').value})});
const j=await r.json();m.textContent=j.message;
if(!j.ok)return;
for(let i=0;i<60;i++){await new Promise(r=>setTimeout(r,5000));
const s=await (await fetch((ns?'/ns/estado/':'/estado/')+encodeURIComponent(j.handle))).json();
if(s.estado==='rechazada'){m.textContent='Rechazada: '+s.mensaje;return}
if(s.estado!=='pendiente'){location.href=base+'?'+(ns?'tienda':'cuenta')+'='+encodeURIComponent(j.handle);return}
m.textContent='Verificando... ('+(i+1)*5+' s)'}
location.href=base+'?'+(ns?'tienda':'cuenta')+'='+encodeURIComponent(j.handle)};
</script></body></html>"""

def render(opts, body, mode):
    ns = mode == "ns"
    if mode == "tr":
        body = "<style>.picker{display:none}</style>" + body
    return (PAGE.replace("__OPTS__", opts).replace("__BODY__", body).replace("__MODE__", mode)
        .replace("__ACTION__", "/newsoon" if ns else "/").replace("__PARAM__", "tienda" if ns else "cuenta")
        .replace("__A3__", "on" if mode == "tr" else "").replace("__A1__", "" if (ns or mode == "tr") else "on").replace("__A2__", "on" if ns and mode != "tr" else "")
        .replace("__DT__", "Añadir tienda" if ns else "Añadir cuenta")
        .replace("__DP__", "Pega la web de una tienda (por ejemplo https://www.zara.com/es). Busco si tiene bolsos en una sección de novedades o próximamente; si los hay, los añado y se revisan cada día." if ns else "Escribe el usuario de una cuenta pública de Instagram. La reviso y descargo las imágenes con bolso de los últimos dos meses.")
        .replace("__PH__", "https://www.tienda.com" if ns else "@usuario"))

PILL = '<span class="pill">Reel</span>'
def pill(c):
    return PILL if c == 'reel' else ''
MESES = ["enero","febrero","marzo","abril","mayo","junio","julio","agosto","septiembre","octubre","noviembre","diciembre"]


def days_html(days, hoy):
    import datetime
    td = datetime.timedelta
    def fmt(x): return f"{x.day} de {MESES[x.month-1]} de {x.year}"
    def nombre(x):
        return "Hoy" if x == hoy else "Ayer" if x == hoy - td(days=1) else fmt(x)
    body = ""
    for f in sorted(days, reverse=True):
        body += f'<h3 class="day">{nombre(f)}<span class="n">{fmt(f) if nombre(f) in ("Hoy","Ayer") else ""}</span></h3>'
        for t, posts in days[f].items():
            n = sum(len(v) for v in posts.values())
            cards = "".join(f'<figure class="card" data-src="/img/{html.escape(t)}/{i_}"><img loading="lazy" src="/img/{html.escape(t)}/{i_}" alt="Imagen de @{html.escape(t)}">{pill(cat)}</figure>' for ids in posts.values() for i_, cat in ids)
            link = next(iter(posts))
            body += (f'<section class="post"><h2><a href="/?cuenta={html.escape(t)}" style="margin:0;font-size:15px">@{html.escape(t)}</a>'
                     f'<span class="n">{n} {"imagen" if n==1 else "imágenes"}</span>'
                     f'<a href="{html.escape(link)}" target="_blank" rel="noopener">Ver post &#8599;</a></h2><div class="grid">{cards}</div></section>')
    return body

def fetch_days(ts, ini, fin):
    days = {}
    with conn() as c, c.cursor() as cur:
        for t in ts:
            cur.execute(f'select id, fecha, post_url, categoria from "{t}" where fecha between %s and %s order by fecha desc, post_url, id', (ini, fin))
            for id_, f, p, cat in cur.fetchall():
                days.setdefault(f, {}).setdefault(t, {}).setdefault(p, []).append((id_, cat))
    return days

@app.route("/mas")
def mas():
    import datetime, zoneinfo
    td = datetime.timedelta
    ts = tables()
    hoy = datetime.datetime.now(zoneinfo.ZoneInfo("Europe/Madrid")).date()
    try:
        fin = datetime.date.fromisoformat(request.args.get("antes", ""))
    except ValueError:
        return jsonify(html="", antes="")
    ini = fin - td(days=4)
    with conn() as c, c.cursor() as cur:
        cur.execute(" union all ".join(f'select min(fecha) from "{t}"' for t in ts))
        mind = min([r[0] for r in cur.fetchall() if r[0]] or [fin])
    h = days_html(fetch_days(ts, ini, fin), hoy)
    if not h:
        h = '<div class="empty" style="padding:24px 0">Sin imágenes en estos 5 días.</div>'
    return jsonify(html=h, antes=(ini - td(days=1)).isoformat() if ini > mind else "")

def feed(ts, hasta):
    import datetime, zoneinfo
    td = datetime.timedelta
    hoy = datetime.datetime.now(zoneinfo.ZoneInfo("Europe/Madrid")).date()
    if not ts:
        return '<div class="empty">Aún no hay cuentas. Pulsa "+".</div>'
    with conn() as c, c.cursor() as cur:
        cur.execute(" union all ".join(f'select max(fecha), min(fecha) from "{t}"' for t in ts))
        mm = [r for r in cur.fetchall() if r[0]]
        if not mm:
            return '<div class="empty">Aún no hay imágenes.</div>'
        maxd = max(r[0] for r in mm); mind = min(r[1] for r in mm)
        try:
            fin = datetime.date.fromisoformat(hasta) if hasta else None
        except ValueError:
            fin = None
        fin = min(fin, hoy) if fin else hoy
        hoy_vacio = False
        ini = fin - td(days=4)
        if not hasta:
            cur.execute(" union all ".join(f'select count(*) from "{t}" where fecha between %s and %s' for t in ts), [ini, fin] * len(ts))
            if sum(r[0] for r in cur.fetchall()) == 0:
                hoy_vacio = True
                fin = maxd; ini = fin - td(days=4)
        days = {}
        for t in ts:
            cur.execute(f'select id, fecha, post_url, categoria from "{t}" where fecha between %s and %s order by fecha desc, post_url, id', (ini, fin))
            for id_, f, p, cat in cur.fetchall():
                days.setdefault(f, {}).setdefault(t, {}).setdefault(p, []).append((id_, cat))
    def fmt(x): return f"{x.day} de {MESES[x.month-1]} de {x.year}"
    def nombre(x):
        return "Hoy" if x == hoy else "Ayer" if x == hoy - td(days=1) else fmt(x)
    total = sum(len(i) for d in days.values() for t in d.values() for i in t.values())
    ncuentas = len({t for d in days.values() for t in d})
    body = (f'<div class="summary"><div class="stat"><b>Últimos 5 días</b><span>{ini.day} {MESES[ini.month-1][:3]} - {fin.day} {MESES[fin.month-1][:3]}</span></div>'
            f'<div class="stat"><b>{total}</b><span>Imágenes</span></div><div class="stat"><b>{ncuentas}</b><span>Cuentas</span></div></div>')
    if hoy_vacio:
        body += '<div class="banner">Sin novedades en los últimos 5 días. Te muestro los 5 días anteriores con contenido.</div>'
    elif not any(d >= hoy for d in days):
        body += '<div class="banner">Sin novedades hoy todavía.</div>'
    if not days:
        body += '<div class="empty">Sin novedades en estos días.</div>'
    body += days_html(days, hoy)
    sig = (ini - td(days=1)).isoformat() if ini > mind else ""
    btn = f'<div id="mas-wrap" style="text-align:center;margin-top:12px"><button type="button" class="btn ghost" id="mas" data-antes="{sig}" style="border-radius:99px;padding:12px 28px">Mostrar 5 días más</button></div>' if sig else ""
    return body + '<div id="extra"></div>' + btn

@app.route("/")
def index():
    ts = tables()
    est = estados()
    sel = request.args.get("cuenta") or ""
    if sel and sel not in ts:
        abort(404)
    def label(t):
        e = est.get(t, ("lista", ""))[0]
        return f"@{t}" + ("" if e == "lista" else f" ({e})")
    opts = f'<option value=""{"" if sel else " selected"}>Lo nuevo (todas)</option>' + "".join(f'<option value="{html.escape(t)}"{" selected" if t==sel else ""}>{html.escape(label(t))}</option>' for t in ts)
    body = ""
    if not sel:
        body = feed(ts, request.args.get("hasta"))
    else:
        e, m = est.get(sel, ("lista", ""))
        with conn() as c, c.cursor() as cur:
            cur.execute(f'select id, fecha, post_url, categoria from "{sel}" order by fecha desc, post_url, id')
            rows = cur.fetchall()
        posts = {}
        for id_, fecha, post, cat in rows:
            posts.setdefault((fecha, post), []).append((id_, cat))
        fechas = [r[1] for r in rows]
        rango = f"{fechas[-1].day} {MESES[fechas[-1].month-1][:3]} - {fechas[0].day} {MESES[fechas[0].month-1][:3]} {fechas[0].year}" if fechas else "-"
        badge = "" if e == "lista" else f'<span class="badge{" bad" if e=="rechazada" else ""}">{html.escape(e)}</span>'
        body += (f'<div class="summary"><div class="stat"><b>@{html.escape(sel)}{badge}</b><span>Cuenta</span></div>'
                 f'<div class="stat"><b>{len(rows)}</b><span>Imágenes</span></div>'
                 f'<div class="stat"><b>{len(posts)}</b><span>Posts</span></div>'
                 f'<div class="stat"><b>{rango}</b><span>Periodo</span></div></div>')
        if e != "lista":
            body += f'<div class="banner{" bad" if e=="rechazada" else ""}">{html.escape(m) or "En proceso."}</div>'
        if not rows and e == "lista":
            body += '<div class="empty">No hay imágenes en esta cuenta todavía.</div>'
        for (fecha, post), ids in posts.items():
            cards = "".join(f'<figure class="card" data-src="/img/{html.escape(sel)}/{i}"><img loading="lazy" src="/img/{html.escape(sel)}/{i}" alt="Imagen de {fecha}">{pill(cat)}</figure>' for i, cat in ids)
            body += (f'<section class="post"><h2>{fecha.day} de {MESES[fecha.month-1]} de {fecha.year}'
                     f'<span class="n">{len(ids)} {"imagen" if len(ids)==1 else "imágenes"}</span>'
                     f'<a href="{html.escape(post)}" target="_blank" rel="noopener">Ver post &#8599;</a></h2><div class="grid">{cards}</div></section>')
    return render(opts, body, "ig")

def ig_exists(h):
    """True/False when Instagram answers clearly, None when unsure (blocked)."""
    try:
        req = urllib.request.Request(f"https://www.instagram.com/{h}/", headers={"User-Agent": "Mozilla/5.0"})
        urllib.request.urlopen(req, timeout=8)
        return True
    except urllib.error.HTTPError as e:
        return False if e.code == 404 else None
    except Exception:
        return None

@app.route("/add", methods=["POST"])
def add():
    h = ((request.get_json(silent=True) or {}).get("handle") or "").strip().lstrip("@").lower()
    if not HANDLE_RE.match(h) or h.startswith(".") or h.endswith("."):
        return jsonify(ok=False, message="Nombre de usuario no válido.")
    if h in tables():
        return jsonify(ok=False, message="Esa cuenta ya existe.")
    if ig_exists(h) is False:
        return jsonify(ok=False, message="No existe esa cuenta de Instagram.")
    ensure_registry()
    with conn() as c, c.cursor() as cur:
        cur.execute(f'''create table if not exists "{h}"(id serial primary key, fecha date not null,
            post_url text not null, imagen_url text not null, imagen bytea, mime_type text,
            added_at timestamptz default now(), hash text unique, unique(post_url,imagen_url),
            categoria text not null default 'post')''')
        cur.execute("insert into cuentas(handle,estado,mensaje) values(%s,'pendiente','Pendiente de verificar y escanear.') on conflict (handle) do update set estado='pendiente', mensaje='Pendiente de verificar y escanear.'", (h,))
    return jsonify(ok=True, handle=h, message="Añadida. Se verifica que sea pública y se escanea en segundo plano; si no vale, aparecerá como rechazada.")

@app.route("/estado/<h>")
def estado(h):
    e = estados().get(h)
    return jsonify(estado=e[0] if e else "desconocida", mensaje=e[1] if e else "")

@app.route("/img/<t>/<int:i>")
def img(t, i):
    if t not in tables():
        abort(404)
    with conn() as c, c.cursor() as cur:
        cur.execute(f'select imagen, mime_type from "{t}" where id=%s', (i,))
        r = cur.fetchone()
    if not r or r[0] is None:
        abort(404)
    return Response(bytes(r[0]), mimetype=r[1] or "image/jpeg", headers={"Cache-Control": "public, max-age=86400"})


# ---------- New & Soon ----------
def ensure_ns():
    with conn() as c, c.cursor() as cur:
        cur.execute("""create table if not exists tiendas(slug text primary key, nombre text, url text not null,
            estado text not null default 'pendiente', mensaje text, creada timestamptz default now(),
            escaneada timestamptz, categoria_url text)""")
        cur.execute("""create table if not exists productos_tienda(id serial primary key, tienda text not null,
            ref text not null, nombre text, precio text, estado text not null default 'nuevo',
            url text, imagen_url text, foto bytea, mime_type text,
            primera_vez timestamptz default now(), ultima_vez timestamptz default now(),
            activo boolean default true, unique(tienda, ref))""")

@app.route("/newsoon")
def newsoon():
    ensure_ns()
    sel = request.args.get("tienda") or ""
    with conn() as c, c.cursor() as cur:
        cur.execute("select slug, coalesce(nombre,slug), estado, coalesce(mensaje,''), url, escaneada from tiendas order by 2")
        ts = cur.fetchall()
        slugs = [t[0] for t in ts]
        if sel and sel not in slugs:
            abort(404)
        if sel:
            cur.execute("select id, tienda, nombre, precio, estado, url, activo, primera_vez from productos_tienda where tienda=%s order by activo desc, case estado when 'proximamente' then 0 else 1 end, primera_vez desc, id", (sel,))
        else:
            cur.execute("select id, tienda, nombre, precio, estado, url, activo, primera_vez from productos_tienda where activo order by case estado when 'proximamente' then 0 else 1 end, primera_vez desc, id")
        rows = cur.fetchall()
    nombres = {t[0]: t[1] for t in ts}
    opts = f'<option value=""{"" if sel else " selected"}>Todas las tiendas</option>' + "".join(
        f'<option value="{html.escape(t[0])}"{" selected" if t[0]==sel else ""}>{html.escape(t[1])}{"" if t[2]=="lista" else " ("+t[2]+")"}</option>' for t in ts)
    body = ""
    if not ts:
        body = '<div class="empty">Aún no hay tiendas. Pulsa "+".</div>'
    else:
        npro = sum(1 for r in rows if r[4] == "proximamente" and r[6]); nnew = sum(1 for r in rows if r[4] == "nuevo" and r[6])
        body += (f'<div class="summary"><div class="stat"><b>{html.escape(nombres[sel]) if sel else "Todas"}</b><span>Tienda</span></div>'
                 f'<div class="stat"><b>{npro}</b><span>Próximamente</span></div><div class="stat"><b>{nnew}</b><span>Nuevos</span></div></div>')
        if sel:
            t = next(x for x in ts if x[0] == sel)
            if t[2] != "lista":
                body += f'<div class="banner{" bad" if t[2]=="rechazada" else ""}">{html.escape(t[3]) or "En proceso."}</div>'
            elif not rows:
                body += '<div class="banner">No hay productos nuevos o lanzamientos de momento.</div>'
            if t[3] and t[2] == "lista" and rows:
                body += f'<div class="banner">{html.escape(t[3])}</div>'
        elif not rows:
            body += '<div class="banner">No hay productos nuevos o lanzamientos de momento.</div>'
        for estado_, titulo in (("proximamente", "Próximamente"), ("nuevo", "Nuevos lanzamientos")):
            rs = [r for r in rows if r[4] == estado_]
            if not rs:
                continue
            body += f'<h3 class="day">{titulo}<span class="n">{len(rs)}</span></h3><div class="grid">'
            for id_, tienda, nombre, precio, est, url, activo, pv in rs:
                tag = "Próximamente" if est == "proximamente" else "Nuevo"
                gone = "" if activo else " · ya no aparece como novedad"
                link = f'<a href="{html.escape(url)}" target="_blank" rel="noopener">Ver en la web &#8599;</a>' if url else ""
                body += (f'<div class="pc"><div class="im" data-src="/ns/img/{id_}"><img loading="lazy" src="/ns/img/{id_}" alt="{html.escape(nombre or "")}"><span class="tag{" n" if est=="nuevo" else ""}">{tag}</span></div>'
                         f'<div class="t"><b>{html.escape(nombre or "")}</b><span>{html.escape(precio or "")} · {html.escape(nombres.get(tienda, tienda))}{gone}</span>{link}</div></div>')
            body += "</div>"
    return render(opts, body, "ns")

@app.route("/ns/img/<int:i>")
def ns_img(i):
    with conn() as c, c.cursor() as cur:
        cur.execute("select foto, mime_type from productos_tienda where id=%s", (i,))
        r = cur.fetchone()
    if not r or r[0] is None:
        abort(404)
    return Response(bytes(r[0]), mimetype=r[1] or "image/jpeg", headers={"Cache-Control": "public, max-age=86400"})

@app.route("/ns/add", methods=["POST"])
def ns_add():
    from urllib.parse import urlparse
    u = ((request.get_json(silent=True) or {}).get("url") or "").strip()
    if u and "://" not in u:
        u = "https://" + u
    p = urlparse(u)
    host = (p.hostname or "").lower()
    if p.scheme not in ("http", "https") or "." not in host or len(u) > 300:
        return jsonify(ok=False, message="Dirección web no válida.")
    slug = re.sub(r"[^a-z0-9]+", "-", re.sub(r"^www\.", "", host).rsplit(".", 1)[0]).strip("-")
    if not slug:
        return jsonify(ok=False, message="Dirección web no válida.")
    ensure_ns()
    with conn() as c, c.cursor() as cur:
        cur.execute("select 1 from tiendas where slug=%s", (slug,))
        if cur.fetchone():
            return jsonify(ok=False, message="Esa tienda ya existe.")
        cur.execute("insert into tiendas(slug,nombre,url,estado,mensaje) values(%s,%s,%s,'pendiente','Pendiente de verificar y escanear.')", (slug, slug.replace("-", " ").title(), u))
    return jsonify(ok=True, handle=slug, message="Añadida. Se busca si tiene bolsos nuevos o próximamente; si no hay sección, lo indicará.")

@app.route("/ns/estado/<s>")
def ns_estado(s):
    ensure_ns()
    with conn() as c, c.cursor() as cur:
        cur.execute("select estado, coalesce(mensaje,'') from tiendas where slug=%s", (s,))
        r = cur.fetchone()
    return jsonify(estado=r[0] if r else "desconocida", mensaje=r[1] if r else "")


TR_CSS = """<style>
.tgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:16px}
.tc{background:var(--panel);border:1px solid var(--line);border-radius:14px;overflow:hidden;display:flex;flex-direction:column}
.tc.st{border-color:var(--accent)}
.tc .im{position:relative;aspect-ratio:16/10;background:#202028;cursor:zoom-in}.tc .im img{width:100%;height:100%;object-fit:cover;display:block}
.tc .im .ph{display:flex;width:100%;height:100%;align-items:center;justify-content:center;color:var(--muted);font:600 13px Inter,sans-serif;letter-spacing:1px;text-transform:uppercase}
.tc .pin{position:absolute;top:10px;left:10px;background:var(--accent);color:#1a1409;font:600 11px/1 Inter,sans-serif;padding:6px 10px;border-radius:99px}
.tc .b{padding:14px 16px 16px;display:flex;flex-direction:column;gap:8px;flex:1}
.tc .k{font:600 12px Inter,sans-serif;letter-spacing:1px;text-transform:uppercase;color:var(--accent)}
.tc h4{margin:0;font:600 17px "Playfair Display",serif;line-height:1.3}
.tc p{margin:0;font-size:13px;color:var(--muted);line-height:1.5}
.tc .m{font-size:12px;color:var(--muted)}.tc .btn{margin-top:auto;align-self:flex-start;text-decoration:none}
</style>"""

def ensure_tr():
    with conn() as c, c.cursor() as cur:
        cur.execute("""create table if not exists tendencias(id text primary key, trend text, category text,
            brands text, source text, title text, url text, image_url text, summary_es text,
            first_seen date, days_seen int default 1, recurring boolean default false,
            gaining_strength boolean default false, fecha date, foto bytea, mime_type text,
            creada timestamptz default now(), actualizada timestamptz default now())""")

@app.route("/trends")
def trends():
    ensure_tr()
    with conn() as c, c.cursor() as cur:
        cur.execute("""select id, trend, category, brands, source, title, url, image_url, summary_es, first_seen, days_seen,
            (recurring and gaining_strength) as st, fecha from tendencias
            order by (recurring and gaining_strength) desc, days_seen desc, fecha desc nulls last, creada desc""")
        rows = cur.fetchall()
    nst = sum(1 for r in rows if r[11])
    body = TR_CSS + f'<div class="summary"><div class="stat"><b>{len(rows)}</b><span>Tendencias</span></div><div class="stat"><b>{nst}</b><span>Ganando fuerza</span></div></div>'
    if not rows:
        body += '<div class="empty">Aún no hay tendencias.</div>'
    else:
        body += '<div class="tgrid">'
        for id_, trend, cat, brands, src, title, url, img, summ, fs, ds, st, fecha in rows:
            im = (f'<img loading="lazy" src="/tr/img/{html.escape(id_)}" alt="{html.escape(title or "")}" onerror="this.outerHTML=\'<div class=ph>Sin imagen</div>\'">')
            pin = '<span class="pin">&#128204; Ganando fuerza</span>' if st else ''
            meta = " · ".join(x for x in [html.escape(src or ""), str(fecha) if fecha else "", f"{ds} días en prensa" if ds and ds > 1 else ""] if x)
            btn = f'<a class="btn" href="{html.escape(url)}" target="_blank" rel="noopener">Leer artículo &#8599;</a>' if url and url.startswith("http") else ""
            body += (f'<div class="tc{" st" if st else ""}"><div class="im" data-src="/tr/img/{html.escape(id_)}">{im}{pin}</div>'
                     f'<div class="b"><div class="k">{html.escape(trend or cat or "")}</div><h4>{html.escape(title or "")}</h4>'
                     f'<p>{html.escape(summ or "")}</p><div class="m">{html.escape(brands or "")}</div><div class="m">Fuente: {meta}</div>{btn}</div></div>')
        body += "</div>"
    return render("", body, "tr")

@app.route("/tr/img/<id_>")
def tr_img(id_):
    ensure_tr()
    with conn() as c, c.cursor() as cur:
        cur.execute("select foto, mime_type, image_url from tendencias where id=%s", (id_,))
        r = cur.fetchone()
        if not r:
            abort(404)
        foto, mt, iu = r
        if foto is None and iu and iu.startswith("http"):
            try:
                req = urllib.request.Request(iu, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36", "Referer": iu})
                with urllib.request.urlopen(req, timeout=15) as resp:
                    data = resp.read(6_000_000); mt = resp.headers.get_content_type()
                if mt and mt.startswith("image/") and len(data) > 500:
                    cur.execute("update tendencias set foto=%s, mime_type=%s where id=%s", (data, mt, id_))
                    foto = data
            except Exception:
                pass
    if foto is None:
        abort(404)
    return Response(bytes(foto), mimetype=mt or "image/jpeg", headers={"Cache-Control": "public, max-age=86400"})
