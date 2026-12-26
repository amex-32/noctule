"""Captures de la doc (docs/images) avec des données fictives, dans une base temporaire : jamais Data/ ni Reports/ réels.
Usage (Windows, écran d'au moins 1150 px de large) : python docs/make_screenshots.py launcher docs/images"""
import ctypes, datetime, os, re, sqlite3, sys, tempfile, time
from ctypes import wintypes

LAUNCHER, OUT = sys.argv[1], sys.argv[2]
sys.path.insert(0, LAUNCHER)
os.chdir(LAUNCHER)
os.environ['NOCTULE_LANG'] = 'fr'
ctypes.windll.shcore.SetProcessDpiAwareness(2)

from PIL import Image, ImageGrab  # noqa: E402
import store  # noqa: E402

tmp = tempfile.mkdtemp(prefix='noctule-shots-')
store.DATA_DIR = tmp
store.DB_FILE = os.path.join(tmp, 'noctule.db')
store.REPORT_DIR = os.path.join(tmp, 'Reports')
os.makedirs(store.REPORT_DIR)
import osint_launcher as L  # noqa: E402
L.LOG_FILE = os.path.join(tmp, 'logs', 'noctule.log')
assert store.DB_FILE.startswith(tmp)

# --- données fictives (RFC 2606 / 5737)
db = store.Store()
soc = db.create('Exemple Société', 'example.com', scope='Audit autorisé (démo)')
pse = db.create('Pseudo demo_user', 'demo_user', scope='Démo')
srv = db.create('Serveur de test', '203.0.113.7', scope='Démo')
for inv, tool, vals in [
    (soc, 'Holehe', ['https://example.org/u/contact', 'https://example.net/profile/contact', 'https://example.com/team']),
    (soc, 'Sherlock', ['https://example.org/demo_user', 'https://example.net/@demo_user', 'https://example.com/~demo']),
    (soc, 'Maigret', [f'https://site{i}.example/demo_user' for i in range(5)]),
    (pse, 'Maigret', [f'https://forum{i}.example/u/demo_user' for i in range(5)]),
    (pse, 'Sherlock', [f'https://social{i}.example/demo_user' for i in range(4)]),
    (srv, 'Nmap', ['203.0.113.7:22', '203.0.113.7:443'])]:
    db.add_results(inv, tool, vals)
    db.event(inv, 'fin', tool, f'Code 0, {len(vals)} lien(s)')
ids = {}
for kind, val, conf in [('domaine', 'example.com', 'vérifié'), ('domaine', 'ns1.example.net', 'vérifié'),
                        ('ip', '203.0.113.7', 'vérifié'), ('ip', '203.0.113.20', 'possible'),
                        ('email', 'contact@example.com', 'possible'), ('pseudo', 'demo_user', 'possible'),
                        ('profil', 'https://example.org/demo_user', 'possible'),
                        ('organisation', 'Exemple Société', 'hypothèse')]:
    ids[val] = db.add_entity(soc, kind, val, confidence=conf, source='démo')
for a, b, rel, conf in [('example.com', 'ns1.example.net', 'serveur DNS', 'vérifié'),
                        ('example.com', '203.0.113.7', 'résout vers', 'vérifié'),
                        ('203.0.113.7', '203.0.113.20', 'même réseau', 'possible'),
                        ('example.com', 'contact@example.com', 'adresse du domaine', 'possible'),
                        ('contact@example.com', 'demo_user', 'même personne ?', 'possible'),
                        ('demo_user', 'https://example.org/demo_user', 'profil', 'possible'),
                        ('Exemple Société', 'example.com', 'propriétaire', 'hypothèse')]:
    db.link(soc, ids[a], ids[b], rel, confidence=conf, source='démo', reason='démo')
for inv, name in [(soc, 'example.com'), (pse, 'demo_user')]:
    for tool in ('Holehe', 'Maigret', 'Synthèse'):
        d = os.path.join(store.REPORT_DIR, name)
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, f'2026-12-05_18-00-00_{tool}.pdf')
        open(p, 'wb').write(b'%PDF-1.4\n%demo\n')
        db.add_report(inv, tool, p)
# résultats étalés sur 14 jours pour l'histogramme
con = sqlite3.connect(store.DB_FILE)
rows = con.execute('SELECT id FROM results ORDER BY id').fetchall()
today = datetime.date.today()
for n, (rid,) in enumerate(rows):
    day = today - datetime.timedelta(days=[12, 11, 11, 9, 7, 7, 6, 4, 3, 3, 2, 0, 0, 0][n % 14])
    con.execute('UPDATE results SET first_seen = ? WHERE id = ?', (day.isoformat() + 'T10:00:00', rid))
con.commit(); con.close()

# --- capture
app = L.App()
assert app.winfo_screenwidth() >= 1150, 'écran trop petit : captures coupées à droite'
app.update_startup = lambda: None
app.geometry('1100x760+40+40')
app.attributes('-topmost', True)
app.set_active(soc)


def mask_user(widget):
    """Masque le nom du compte Windows dans les chemins affichés (C:\\Users\\nom) : les captures sont publiques."""
    for w in widget.winfo_children():
        if w.winfo_class() in ('Label', 'TLabel'):
            old = str(w.cget('text'))
            new = re.sub(r'(?i)([a-z]:[\\/]users[\\/])[^\\/]+', r'\1utilisateur', old)
            if new != old:
                w.configure(text=new)
        mask_user(w)


def grab(name):
    for _ in range(15):
        app.update(); time.sleep(0.1)
    mask_user(app); app.update()
    r = wintypes.RECT()
    hwnd = ctypes.windll.user32.GetParent(app.winfo_id())
    ctypes.windll.dwmapi.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(r), ctypes.sizeof(r))
    w, h = r.right - r.left, r.bottom - r.top
    wr = wintypes.RECT(); ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(wr))
    fw, fh = wr.right - wr.left, wr.bottom - wr.top
    u, g = ctypes.windll.user32, ctypes.windll.gdi32
    hdc = u.GetWindowDC(hwnd); mdc = g.CreateCompatibleDC(hdc); bmp = g.CreateCompatibleBitmap(hdc, fw, fh)
    g.SelectObject(mdc, bmp); u.PrintWindow(hwnd, mdc, 2)
    class BIH(ctypes.Structure):
        _fields_ = [('a', ctypes.c_uint32), ('w', ctypes.c_int32), ('h', ctypes.c_int32), ('p', ctypes.c_uint16),
                    ('b', ctypes.c_uint16), ('c', ctypes.c_uint32), ('rest', ctypes.c_uint32 * 6)]
    bi = BIH(ctypes.sizeof(BIH), fw, -fh, 1, 32, 0)
    buf = ctypes.create_string_buffer(fw * fh * 4)
    g.GetDIBits(mdc, bmp, 0, fh, buf, ctypes.byref(bi), 0)
    g.DeleteObject(bmp); g.DeleteDC(mdc); u.ReleaseDC(hwnd, hdc)
    img = Image.frombuffer('RGB', (fw, fh), buf, 'raw', 'BGRX', 0, 1)
    ox, oy = r.left - wr.left, r.top - wr.top
    img = img.crop((ox, oy, ox + w, oy + h))
    if name:
        img.save(os.path.join(OUT, name + '.png'), optimize=True)
    return img


frames = []
for page, name in [('dashboard', 'dashboard'), ('investigations', 'investigations'), ('graph', 'graph'),
                   ('reports', 'reports'), ('localai', 'local-ai')]:
    app.show(page)
    if page == 'graph':
        g = app.pages['graph']
        if hasattr(g, 'relayout'):
            g.relayout(); app.update(); g.fit()
    frames.append(grab(name))
app.show('dashboard'); app.quick_var.set('contact@example.com'); app.quick_search(); app.show('search')
frames.insert(1, grab('search'))
app.destroy()

w = 900
small = [f.convert('RGB').resize((w, round(f.height * w / f.width)), Image.LANCZOS) for f in frames]
pal = [s.quantize(colors=128, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE) for s in small]
pal[0].save(os.path.join(OUT, 'demo.gif'), save_all=True, append_images=pal[1:], duration=1800, loop=0, optimize=True)
print('ok', tmp)
