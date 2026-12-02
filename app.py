import os, html
import psycopg2
from flask import Flask, request, Response, abort

app = Flask(__name__)

def conn():
    return psycopg2.connect(os.environ["DATABASE_URL"])

def tables():
    with conn() as c, c.cursor() as cur:
        cur.execute("""select table_name from information_schema.columns
                       where table_schema='public' and column_name='imagen' order by 1""")
        return [r[0] for r in cur.fetchall()]

@app.route("/")
def index():
    ts = tables()
    sel = request.args.get("cuenta") or (ts[0] if ts else "")
    if sel and sel not in ts:
        abort(404)
    opts = "".join(f'<option value="{html.escape(t)}"{" selected" if t==sel else ""}>@{html.escape(t)}</option>' for t in ts)
    items = ""
    n = 0
    if sel:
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
header{{position:sticky;top:0;background:#000;padding:12px 16px;display:flex;gap:12px;align-items:center}}
select{{font-size:16px;padding:6px}}.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:12px;padding:16px}}
figure{{margin:0;background:#1c1c1c;border-radius:8px;overflow:hidden}}img{{width:100%;display:block}}
figcaption{{padding:8px;font-size:13px}}a{{color:#8ab4f8}}</style></head><body>
<header><form method="get"><label>Cuenta: <select name="cuenta" onchange="this.form.submit()">{opts}</select></label></form>
<span>{n} imágenes</span></header><div class="grid">{items}</div></body></html>"""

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
