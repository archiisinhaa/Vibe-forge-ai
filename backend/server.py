from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse
from pathlib import Path
import json, sqlite3, os, sys, time, random, math, io, re
from datetime import datetime
import warnings
warnings.filterwarnings("ignore", category=DeprecationWarning)
try:
    from PIL import Image
except Exception:
    Image = None

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / 'data' / 'vibeforge.db'

TREND_KEYWORDS = {
    'old-money':['old money','quiet luxury','linen','loafers','trench','camel','cream','marina','heritage','classic'],
    'coquette':['coquette','bow','ribbon','ballet','floral','rose','pink','soft girl','romantic','lace','cafe','café'],
    'streetwear-y2k':['streetwear','y2k','graphic','cargo','chain','sneaker','oversized','urban','print','funky','jersey'],
    'desi-elegance':['kurta','kurti','sherwani','lehenga','dupatta','jutti','indian','indo','ethnic','wedding','heritage'],
    'resort-core':['resort','vacation','marina','beach','linen','crochet','tropical','palm','straw','pool','coastal'],
    'night-luxe':['night','rooftop','satin','dress','cocktail','club','evening','luxury','black blazer','champagne'],
    'japanese-minimal':['minimal','korean','japanese','wide trouser','clean','monochrome','taupe','black','quiet'],
    'boho-market':['boho','market','funky','print','pottery','fringe','artisan','vintage','handmade','terracotta'],
    'athleisure-prep':['tennis','polo','prep','athleisure','pleated','court','sweater','white sneaker','sporty'],
    'monochrome-edge':['monochrome','industrial','leather','metallic','silver','black','edge','futuristic','graphic']
}


def parse_multipart(headers, rfile):
    ctype=headers.get('Content-Type','')
    if 'multipart/form-data' not in ctype or 'boundary=' not in ctype:
        return {}, {}
    boundary=ctype.split('boundary=',1)[1].strip().strip('"')
    length=int(headers.get('Content-Length','0'))
    raw=rfile.read(length)
    parts=raw.split(('--'+boundary).encode())
    fields={}; files={}
    for part in parts:
        if not part or part in (b'--\r\n', b'--'):
            continue
        if part.startswith(b'\r\n'):
            part=part[2:]
        if part.endswith(b'\r\n'):
            part=part[:-2]
        if part.endswith(b'--'):
            part=part[:-2]
        if b'\r\n\r\n' not in part:
            continue
        header_blob, body = part.split(b'\r\n\r\n',1)
        header_text=header_blob.decode('utf-8','ignore')
        disp=''
        for line in header_text.split('\r\n'):
            if line.lower().startswith('content-disposition:'):
                disp=line
        name_match=re.search(r'name="([^"]+)"', disp)
        if not name_match:
            continue
        name=name_match.group(1)
        file_match=re.search(r'filename="([^"]*)"', disp)
        if file_match:
            files[name]={'filename':file_match.group(1) or 'upload.jpg','data':body}
        else:
            fields[name]=body.decode('utf-8','ignore')
    return fields, files

def connect():
    conn=sqlite3.connect(DB)
    conn.row_factory=sqlite3.Row
    return conn

def rows(q,args=()):
    con=connect(); cur=con.execute(q,args); out=[dict(r) for r in cur.fetchall()]; con.close(); return out

def row(q,args=()):
    con=connect(); cur=con.execute(q,args); r=cur.fetchone(); con.close(); return dict(r) if r else None

def hist_distance(a,b):
    return math.sqrt(sum((float(x)-float(y))**2 for x,y in zip(a,b)))

def hamming(a,b):
    return sum(x!=y for x,y in zip(a,b))/max(1,len(a))

def color_hist(img,bins=4):
    im=img.resize((40,50)).convert('RGB')
    h=[0]*(bins*bins*bins)
    for r,g,b in im.getdata():
        h[(r*bins//256)*bins*bins+(g*bins//256)*bins+(b*bins//256)] += 1
    norm=math.sqrt(sum(x*x for x in h)) or 1
    return [round(x/norm,6) for x in h]

def avg_hash(img,size=8):
    im=img.convert('L').resize((size,size))
    vals=list(im.getdata()); avg=sum(vals)/len(vals)
    return ''.join('1' if v>avg else '0' for v in vals)

def hsv_features(img):
    im=img.resize((30,40)).convert('HSV')
    pix=list(im.getdata())
    return [round(sum(p[i] for p in pix)/len(pix)/255,4) for i in range(3)]

def dominant_colors(img,n=6):
    im=img.resize((36,45)).convert('RGB')
    cnt={}
    for r,g,b in im.getdata():
        k=(r//32*32,g//32*32,b//32*32); cnt[k]=cnt.get(k,0)+1
    top=sorted(cnt.items(), key=lambda x:x[1], reverse=True)[:n]
    return ['#%02x%02x%02x'%k for k,v in top]

def keyword_scores(text):
    t=(text or '').lower(); scores={k:0 for k in TREND_KEYWORDS}
    for tid,kws in TREND_KEYWORDS.items():
        for kw in kws:
            if kw in t: scores[tid]+=1
    return scores

def score_caption(text):
    text=text or ''; t=text.lower()
    forced=['slay','periodt','no cap','fr fr','lit','vibe check','main character','serving','ate','rizz','bestie']
    corporate=['elevate','unlock','seamless','synergy','premium experience','revolutionary','curated for your lifestyle','disrupt']
    aiish=['in today','look no further','game-changer','transform your','embrace the future','designed to help you']
    emoji=sum(1 for ch in text if ord(ch)>10000)
    fh=[w for w in forced if w in t]; ch=[w for w in corporate if w in t]; ah=[w for w in aiish if w in t]
    cringe=min(100,18+len(fh)*11+len(ch)*12+len(ah)*14+emoji*3+max(0,(len(text)-160)//12))
    issues=[]
    if fh: issues.append('Remove forced slang: '+', '.join(fh[:4])+'.')
    if ch: issues.append('Replace corporate wording with creator-style specifics.')
    if ah: issues.append('Cut generic AI phrasing and add a real context detail.')
    if emoji>3: issues.append('Use 0–2 emojis max; let the image carry the mood.')
    if not issues: issues.append('Caption is clean. Add one concrete styling detail to improve saves.')
    return {'cringe_risk':cringe,'authenticity':max(0,100-cringe),'issues':issues,'rewritten_hook':'POV: you found the outfit before the algorithm made it obvious.' if cringe>55 else 'One outfit, three signals: silhouette, texture, timing.'}

def nearest_assets(hist, ah, limit=8):
    out=[]
    for a in rows('SELECT * FROM assets'):
        h=json.loads(a['histogram']); d=hist_distance(hist,h); ham=hamming(ah,a['ahash'])
        sim=max(1,int(100-d*50-ham*20))
        a['similarity']=sim; a['colors']=json.loads(a['colors']); out.append(a)
    out.sort(key=lambda x:x['similarity'], reverse=True)
    return out[:limit]

def analyze_image_bytes(data, filename='upload.jpg', caption=''):
    if Image is None: raise RuntimeError('Pillow is required. Run python -m pip install -r requirements.txt')
    img=Image.open(io.BytesIO(data)).convert('RGB')
    hist=color_hist(img); ah=avg_hash(img); hsv=hsv_features(img); palette=dominant_colors(img)
    sims=nearest_assets(hist,ah,10)
    votes={}
    for s in sims: votes[s['trend_id']]=votes.get(s['trend_id'],0)+s['similarity']
    for tid,val in keyword_scores(filename+' '+caption).items(): votes[tid]=votes.get(tid,0)+val*35
    top=max(votes, key=votes.get); tr=row('SELECT * FROM trends WHERE id=?',(top,)); cap=score_caption(caption)
    outfit={'desi-elegance':'Modern Indo-fusion / occasionwear','streetwear-y2k':'Streetwear / graphic-led outfit','monochrome-edge':'Streetwear / graphic-led outfit','night-luxe':'Eveningwear / rooftop luxe','resort-core':'Resortwear / vacation set','old-money':'Soft tailoring / quiet luxury','japanese-minimal':'Soft tailoring / quiet luxury','coquette':'Romantic mini dress / soft feminine styling','athleisure-prep':'Sporty prep / court-coded styling'}.get(top,'Mixed editorial outfit')
    ratio=votes[top]/max(1,sum(votes.values()))
    trend_match=min(97,int(62+ratio*35)); authenticity=min(98,max(20,int(tr['authenticity']-cap['cringe_risk']*.18+hsv[1]*10-(8 if hsv[2]>.88 else 0))))
    resale=min(98,max(10,int(tr['resale']+(trend_match-70)*.18+(12 if top in ['streetwear-y2k','boho-market'] else 0))))
    virality=min(98,max(10,int(tr['virality']+(trend_match-75)*.22-max(0,cap['cringe_risk']-60)*.1)))
    return {'file':filename,'aesthetic_category':tr['name'],'trend_id':top,'stage':tr['stage'],'outfit_type':outfit,'trend_match':trend_match,'gen_z_authenticity':authenticity,'resale_potential':resale,'virality_probability':virality,'cringe_risk':cap['cringe_risk'],'palette':palette,'caption_suggestion':f"{tr['name']} works when the first visual signal is specific: {tr['signals'].split(',')[0].strip()}. Keep the caption human and concrete.",'similar_assets':sims[:6],'trend_summary':tr['summary'],'recommended_platform':'Instagram Reels + Pinterest saves','action':'Use as carousel cover if authenticity > 70; use as resale listing lead if resale > 75.'}

def creator_pack(tid):
    tr=row('SELECT * FROM trends WHERE id=?',(tid,)) or rows('SELECT * FROM trends ORDER BY momentum DESC LIMIT 1')[0]
    first=tr['signals'].split(',')[0].strip(); name=tr['name']
    return {'trend':name,'reel_hook':f'Why {name} is showing up everywhere — and how to wear it without looking copied.','thumbnail_text':name.upper()+' BEFORE IT PEAKS','caption':f'{name} works because the signal is clear: {first}. Keep it styled, not over-explained.','carousel':[f'What {name} actually is','The 3 visual signals','How Gen Z is remixing it','Best items to thrift or buy','Brand angle + caption formula'],'hashtags':['#GenZStyle','#TrendRadar','#OutfitInspo','#StreetStyle','#VibeForgeAI'],'brand_angle':f"Build a recurring series around '{first}' instead of a one-off trend-jacking post."}

def resale_radar(text):
    scores=keyword_scores(text); tid=max(scores,key=scores.get) if max(scores.values()) else 'streetwear-y2k'; tr=row('SELECT * FROM trends WHERE id=?',(tid,))
    match=min(96,tr['resale']+(12 if scores.get(tid,0)>0 else 4)); title=(text or tr['name']).strip()[:80]
    return {'item':title,'trend':tr['name'],'trend_match':match,'demand':'High' if match>78 else 'Medium' if match>58 else 'Niche','sell_window':'2–4 weeks' if match>78 else '4–8 weeks','listing_title':title.title()+f' · {tr["name"]} · Pinterest-coded street style','price_confidence':'Strong' if match>78 else 'Moderate','urgency':'List now' if tr['stage'] in ['Rising','Viral','Early Viral'] else 'Bundle with a stronger trend item','notes':f"Use tags around {tr['signals'].split(',')[0].strip()} and include close-up proof images."}

def brand_plan(brand_type, tid=None):
    tid=tid or {'thrift page':'boho-market','streetwear brand':'streetwear-y2k','sneaker store':'streetwear-y2k','creator page':'coquette','café':'coquette','cafe':'coquette','gymwear brand':'athleisure-prep','college fest page':'desi-elegance','skincare brand':'coquette'}.get((brand_type or '').lower(),'old-money')
    tr=row('SELECT * FROM trends WHERE id=?',(tid,)); avoid=rows('SELECT name FROM trends ORDER BY cringe DESC LIMIT 3')
    return {'brand_type':brand_type,'best_trends':[tr['name'],'Boho Market / Funky Prints','Japanese / Korean Minimal'],'avoid':[x['name'] for x in avoid],'tone':'Specific, human, low-polish premium. Avoid pretending to be 19.','visual_language':f"{tr['palette']} with {tr['signals'].split(',')[0].strip()} as the first-frame signal.",'campaign':f"Found before it peaked: a 5-part series around {tr['name']}",'content_ideas':[creator_pack(tid)['reel_hook'],'Before/after styling reel','Three price tiers: thrift, mid, premium','Audience poll: wear or skip?'],'caption_formula':'Observation → specific styling detail → soft CTA. No forced slang.'}

def graph():
    nodes=[]; links=[]
    for t in rows('SELECT * FROM trends ORDER BY momentum DESC'):
        nodes.append({'id':t['id'],'label':t['name'],'type':'trend','score':t['momentum']})
        for sig in [s.strip() for s in t['signals'].split(',')[:4]]:
            sid=t['id']+'-'+sig.replace(' ','-')[:18]
            nodes.append({'id':sid,'label':sig,'type':'signal','score':t['virality']}); links.append({'source':t['id'],'target':sid,'strength':random.randint(2,8)})
    return {'nodes':nodes,'links':links}

class Handler(SimpleHTTPRequestHandler):
    def log_message(self, fmt,*args): sys.stderr.write('[VibeForge] '+fmt%args+'\n')
    def send_json(self,obj,status=200):
        data=json.dumps(obj,ensure_ascii=False).encode(); self.send_response(status); self.send_header('Content-Type','application/json; charset=utf-8'); self.send_header('Content-Length',str(len(data))); self.send_header('Access-Control-Allow-Origin','*'); self.end_headers(); self.wfile.write(data)
    def do_GET(self):
        p=urlparse(self.path).path
        if p=='/': self.path='/frontend/index.html'; return SimpleHTTPRequestHandler.do_GET(self)
        if p=='/api/bootstrap':
            assets=rows('SELECT id,trend_id,trend_name,filename,variant,image_url,thumb_url,colors,tags,caption FROM assets ORDER BY id LIMIT 240')
            for a in assets: a['colors']=json.loads(a['colors'])
            return self.send_json({'trends':rows('SELECT * FROM trends ORDER BY momentum DESC'),'assets':assets,'personas':rows('SELECT * FROM personas'),'sources':rows('SELECT * FROM research_sources'),'graph':graph(),'counts':{'assets':len(assets)}})
        if p=='/api/events':
            self.send_response(200); self.send_header('Content-Type','text/event-stream'); self.send_header('Cache-Control','no-cache'); self.send_header('Connection','keep-alive'); self.end_headers()
            stages=['Hidden Gem','Rising','Viral','Oversaturated','Nostalgia Comeback']
            for i in range(40):
                top=rows('SELECT name FROM trends ORDER BY RANDOM() LIMIT 1')[0]
                evt={'time':datetime.now().strftime('%H:%M:%S'),'active_trend':top['name'],'live_mentions':random.randint(1200,9800),'auth_signal':random.randint(61,94),'resale_spike':random.randint(22,89),'stage':random.choice(stages),'delta':random.choice(['+3.2%','+5.8%','-1.1%','+8.7%'])}
                self.wfile.write(f'data: {json.dumps(evt)}\n\n'.encode()); self.wfile.flush(); time.sleep(2)
            return
        return SimpleHTTPRequestHandler.do_GET(self)
    def do_POST(self):
        p=urlparse(self.path).path
        try:
            if p=='/api/analyze-image':
                fields, files = parse_multipart(self.headers, self.rfile)
                f = files.get('image'); caption = fields.get('caption','')
                if not f: return self.send_json({'error':'Upload an image file named image.'},400)
                res=analyze_image_bytes(f['data'], f.get('filename','upload.jpg'), caption)
                con=connect(); con.execute('INSERT INTO analyses(kind,input_summary,result_json,created_at) VALUES(?,?,?,?)',('image',res['file'],json.dumps(res),datetime.now().isoformat())); con.commit(); con.close()
                return self.send_json(res)
            length=int(self.headers.get('Content-Length','0')); payload=json.loads(self.rfile.read(length).decode() if length else '{}')
            if p=='/api/analyze-caption': return self.send_json(score_caption(payload.get('text','')))
            if p=='/api/creator-pack': return self.send_json(creator_pack(payload.get('trend_id') or 'streetwear-y2k'))
            if p=='/api/resale': return self.send_json(resale_radar(payload.get('item','')))
            if p=='/api/brand-plan': return self.send_json(brand_plan(payload.get('brand_type','Creator Page'), payload.get('trend_id')))
            if p=='/api/report':
                trends=rows('SELECT * FROM trends ORDER BY momentum DESC LIMIT 10')
                return self.send_json({'title':'VibeForge AI Trend Intelligence Report','date':datetime.now().strftime('%d %b %Y'),'summary':'Offline report generated from the local visual asset library, trend database, caption analysis and resale scoring.','top_trends':trends,'creator_packs':[creator_pack(t['id']) for t in trends[:4]],'brand_plan':brand_plan(payload.get('brand_type','Creator Page'), trends[0]['id']),'personas':rows('SELECT * FROM personas LIMIT 6')})
            return self.send_json({'error':'Unknown endpoint'},404)
        except Exception as e:
            return self.send_json({'error':str(e)},500)

if __name__=='__main__':
    import argparse
    ap=argparse.ArgumentParser(); ap.add_argument('--port',type=int,default=8000); args=ap.parse_args()
    os.chdir(ROOT); print(f'VibeForge AI Max running at http://127.0.0.1:{args.port}')
    ThreadingHTTPServer(('127.0.0.1',args.port),Handler).serve_forever()
