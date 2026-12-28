import http.server,threading,functools,json,time
from playwright.sync_api import sync_playwright
class H(http.server.SimpleHTTPRequestHandler):
    def log_message(s,*a): pass
s=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(H,directory='docs')); threading.Thread(target=s.serve_forever,daemon=True).start(); u=f'http://127.0.0.1:{s.server_port}/'
tools=json.dumps({"tools":[{"id":i,"name":i,"repo":"goncalo-floro/easytp-"+i,"description":"x","version":"1.0.0"} for i in("platformer","sites")]})
css=lambda c:("css",c)
V={'tudo':None,'sem transicao':("js","delete Document.prototype.startViewTransition"),'sem 3d':css('.drawers{perspective:none!important}.drawers>li{transform:none!important}'),
 'sem overflow':css('.drawers>li{overflow:visible!important}'),'sem canvas':("js","HTMLCanvasElement.prototype.getContext=()=>new Proxy({},{get:()=>()=>({addColorStop(){}}),set:()=>true})"),
 'canvas escondido':css('.scene{display:none!important}'),'sem nomes':css('header,nav a{view-transition-name:none!important}'),'sem papeis':css('#papers{display:none!important}'),'sem anim raiz':css('::view-transition-old(root),::view-transition-new(root){animation:none!important}')}
with sync_playwright() as p:
    for name,v in V.items():
        out=[]
        for turn in range(2):
            b=p.webkit.launch(); g=b.new_page(viewport={'width':320,'height':568}); g.set_default_timeout(6000)
            if v and v[0]=='js': g.add_init_script(v[1])
            g.route('**/raw.githubusercontent.com/**',lambda r:r.fulfill(body=tools,content_type='application/json',headers={'access-control-allow-origin':'*'}))
            r='ok'
            try:
                g.goto(u)
                if v and v[0]=='css': g.add_style_tag(content=v[1]) if False else g.evaluate("c=>{const s=new CSSStyleSheet();s.replaceSync(c);document.adoptedStyleSheets=[s]}",v[1])
                for n in range(3):
                    for pg in ('novo','creator','meus','ferramentas','detetar'):
                        r=f'{n} {pg}'; g.goto(u+'#'+pg); g.wait_for_function("h=>document.querySelector('nav a[aria-current]')?.hash===h",arg='#'+pg); g.wait_for_timeout(500)
                r='ok'
            except Exception as e: r+=' '+str(e).splitlines()[0][:70]
            out.append(r)
            try: b.close()
            except Exception: pass
        print('fps',name,out,flush=True)
