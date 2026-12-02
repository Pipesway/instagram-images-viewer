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

@app.route("/")
def index():
    ts = tables()
    est = estados()
    sel = request.args.get("cuenta") or (ts[0] if ts else "")
    if sel and sel not in ts:
        abort(404)
    def label(t):
        e = est.get(t, ("lista", ""))[0]
        return f"@{t}" + ("" if e == "lista" else f" ({e})")
    opts = "".join(f'<option value="{html.escape(t)}"{" selected" if t==sel else ""}>{html.escape(label(t))}</option>' for t in ts)
    items = ""; n = 0; banner = ""
    if sel:
        e, m = est.get(sel, ("lista", ""))
        if e != "lista":
            banner = f'<p class="banner">Estado de @{html.escape(sel)}: {html.escape(e)}. {html.escape(m)}</p>'
        with conn() as c, c.cursor() as cur:
            cur.execute(f'select id, fecha, post_url from "{sel}" order by fecha, id')
            for id_, fecha, post in cur.fetchall():
                n += 1
                items += (f'<figure><a href="{html.escape(post)}" target="_blank" rel="noopener">'
                          f'<img loading="lazy" src="/img/{html.escape(sel)}/{id_}" alt="{fecha}"></a>'
                          f'<figcaption>{fecha} · <a href="{html.escape(post)}" target="_blank" rel="noopener">ver post</a></figcaption></figure>')
    return f"""<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Imágenes</title>
<style>body{{font-family:system-ui,sans-serif;margin:0;background:#111;color:#eee}}
header{{position:sticky;top:0;background:#000;padding:12px 16px;display:flex;gap:12px;align-items:center;z-index:2}}
select,input,button{{font-size:16px;padding:6px}}#plus{{font-size:20px;line-height:1;padding:4px 12px;cursor:pointer}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:12px;padding:16px}}
figure{{margin:0;background:#1c1c1c;border-radius:8px;overflow:hidden}}img{{width:100%;display:block}}
figcaption{{padding:8px;font-size:13px}}a{{color:#8ab4f8}}.banner{{margin:16px;padding:10px;background:#332b00;border-radius:6px}}
dialog{{background:#1c1c1c;color:#eee;border:1px solid #444;border-radius:8px}}#msg{{min-height:1.2em;font-size:14px}}</style></head><body>
<header><form method="get"><label>Cuenta: <select name="cuenta" onchange="this.form.submit()">{opts}</select></label></form>
<button id="plus" title="Añadir cuenta">+</button><span>{n} imágenes</span></header>{banner}<div class="grid">{items}</div>
<dialog id="dlg"><form id="f" method="dialog"><p>Cuenta de Instagram (pública):</p>
<input id="h" placeholder="@usuario" autocomplete="off" required>
<p id="msg"></p><button value="ok" id="go">Añadir</button> <button type="button" id="cancel">Cancelar</button></form></dialog>
<script>
const d=document.getElementById('dlg'),m=document.getElementById('msg');
document.getElementById('plus').onclick=()=>{{m.textContent='';d.showModal()}};
document.getElementById('cancel').onclick=()=>d.close();
document.getElementById('f').onsubmit=async e=>{{e.preventDefault();m.textContent='Comprobando...';
const r=await fetch('/add',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{handle:document.getElementById('h').value}})}});
const j=await r.json();m.textContent=j.message;
if(!j.ok)return;
for(let i=0;i<36;i++){{await new Promise(r=>setTimeout(r,5000));
const s=await (await fetch('/estado/'+encodeURIComponent(j.handle))).json();
if(s.estado==='rechazada'){{m.textContent='Rechazada: '+s.mensaje;return}}
if(s.estado!=='pendiente'){{location.href='/?cuenta='+encodeURIComponent(j.handle);return}}
m.textContent='Verificando la cuenta... ('+(i+1)*5+' s)'}}
location.href='/?cuenta='+encodeURIComponent(j.handle)}};
</script></body></html>"""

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
            added_at timestamptz default now(), unique(post_url,imagen_url))''')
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
