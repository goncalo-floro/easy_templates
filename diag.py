import http.server,threading,functools,json,time
from playwright.sync_api import sync_playwright
class H(http.server.SimpleHTTPRequestHandler):
    def log_message(s,*a): pass
s=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(H,directory='docs')); threading.Thread(target=s.serve_forever,daemon=True).start(); u=f'http://127.0.0.1:{s.server_port}/'
tools=json.dumps({"tools":[{"id":i,"name":i,"repo":"goncalo-floro/easytp-"+i,"description":"x","version":"1.0.0"} for i in("platformer","sites")]})
V={'tudo':'','sem papeis':"addEventListener('DOMContentLoaded',()=>{});window.__p=1",'sem transicao':"delete Document.prototype.startViewTransition"}
with sync_playwright() as p:
    b=p.webkit.launch()
    for name,js in V.items():
        g=b.new_page(); g.on('pageerror',lambda e:print('ERRO',e))
        if js: g.add_init_script(js)
        g.route('**/raw.githubusercontent.com/**',lambda r:r.fulfill(body=tools,content_type='application/json',headers={'access-control-allow-origin':'*'}))
        for w,h in ((320,568),(1366,768),(2560,1440)):
            g.set_viewport_size({'width':w,'height':h})
            for pg in ('novo','creator','meus','ferramentas','detetar'):
                t=time.time(); g.goto(u+'#'+pg)
                if name=='sem papeis': g.evaluate("document.querySelector('#papers')?.remove()")
                try: g.wait_for_function("h=>document.querySelector('nav a[aria-current]')?.hash===h",arg='#'+pg,timeout=9000); r=f'{time.time()-t:.2f}s'
                except Exception: r='PRESO '+str(g.evaluate("[location.hash,document.querySelector('nav a[aria-current]')?.hash,document.body.dataset.page]"))
                f=g.evaluate("new Promise(r=>{let n=0,a=performance.now();const k=()=>{n++;performance.now()-a<1000?requestAnimationFrame(k):r(n)};requestAnimationFrame(k);setTimeout(()=>r('t'+n),4000)})")
                print(name,w,pg,r,'fps',f,flush=True)
        g.close()
