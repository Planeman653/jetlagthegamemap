import pickle, json, math, re, collections
from shapely.geometry import box, Polygon, MultiPolygon, LineString, MultiLineString, Point, GeometryCollection
from shapely.ops import unary_union, linemerge, polygonize, nearest_points
import shapely
out,routes,stops,admin=pickle.load(open('raw.pkl','rb'))
rels=pickle.load(open('rels.pkl','rb'))
W,S,E,N=150.83,-34.06,151.33,-33.68
BB=box(W,S,E,N)
LAT0=-33.87; KX=111320*math.cos(math.radians(LAT0)); KY=110574
def m2deg(m): return m/KY
def area_m2(g): return g.area*KX*KY

# ---------- encoding: delta ints 1e5
def enc_ring(coords):
    r=[];px=py=0
    for x,y in coords:
        X=round(x*1e5);Y=round(y*1e5); r+= [X-px,Y-py]; px,py=X,Y
    return r
def polys(g):
    if g.is_empty: return []
    if isinstance(g,Polygon): return [g]
    if hasattr(g,'geoms'): return [p for x in g.geoms for p in polys(x)]
    return []
def lines(g):
    if g.is_empty: return []
    if isinstance(g,LineString): return [g]
    if hasattr(g,'geoms'): return [l for x in g.geoms for l in lines(x)]
    return []
def enc_poly(g,tol):
    res=[]
    for p in polys(g.simplify(tol,preserve_topology=True)):
        if p.is_empty: continue
        rings=[enc_ring(p.exterior.coords)]+[enc_ring(i.coords) for i in p.interiors if Polygon(i).area*KX*KY>4000]
        res.append(rings)
    return res
def enc_lines(g,tol):
    return [enc_ring(l.coords) for l in lines(g.simplify(tol)) if len(l.coords)>1]

# ---------- land from coastline
coast=linemerge(unary_union(out['coast']))
coast_c=coast.intersection(BB)
edges=unary_union([coast_c, BB.exterior])
faces=list(polygonize(edges))
segs=[]
for l in lines(coast):
    c=list(l.coords)
    for a,b in zip(c,c[1:]): segs.append((a,b))
import numpy as np
A=np.array([s[0] for s in segs]);B=np.array([s[1] for s in segs])
def is_land(face):
    p=face.representative_point(); P=np.array([p.x,p.y])
    d=B-A; t=np.clip(((P-A)*d).sum(1)/np.maximum((d*d).sum(1),1e-18),0,1)
    q=A+d*t[:,None]; dist=((q-P)**2).sum(1); i=dist.argmin()
    cr=d[i,0]*(P[1]-A[i,1])-d[i,1]*(P[0]-A[i,0])
    return cr>0  # land on left
land=unary_union([f for f in faces if is_land(f)])
_w=unary_union([g.buffer(0).intersection(BB) for n,g in out['water'] if area_m2(g)>20000])
land=land.difference(_w).buffer(0)
print('land area km2',area_m2(land)/1e6, 'bbox', area_m2(BB)/1e6)

# ---------- water bodies
water=_w
# ---------- parks
parks_all=[(n,g.intersection(BB)) for n,g in out['parks'] if g.is_valid or True]
parks_all=[(n,g.buffer(0)) for n,g in parks_all]
parks_draw=unary_union([g for n,g in parks_all if area_m2(g)>5000])
# named parks >= 1ha for questions, merge same name overlapping
pq=[(n,g) for n,g in parks_all if n and area_m2(g)>=10000]
print('parks for questions',len(pq))
# ---------- admin
lga={};sub={}
for n,g in out['lga']:
    if 'Council' in n or n=='City of Sydney': lga[n]=g
for n,g in out['suburb']: sub[n]=g
for lv,n,g in rels:
    if lv=='6': lga[n]=g
    elif n: sub[n]=g
def clipland(g): return g.buffer(0).intersection(BB).intersection(land)
lga={k:clipland(v) for k,v in lga.items()}; lga={k:v for k,v in lga.items() if area_m2(v)>1e6}
sub={k:clipland(v) for k,v in sub.items()}; sub={k:v for k,v in sub.items() if area_m2(v)>5e4}
def nice_lga(n):
    n=re.sub(r'^The Council of the (Shire|Municipality) of ','',n); n=re.sub(r'^Council of the City of ','',n)
    n=re.sub(r' (City |Municipal |Shire )?Council$','',n); n=n.replace('City of ','')
    return {'Hornsby':'Hornsby Shire','Sydney':'City of Sydney'}.get(n,n)
print(sorted(nice_lga(k) for k in lga))
# ---------- routes -> lines
LINES={}
for r in routes:
    ref=r['ref'].strip(); 
    if r['route']=='train' and not re.match(r'^(T\d|BMT|CCN|SCO)$',ref): continue
    if r['route']=='subway' and ref!='M1': continue
    if r['route']=='light_rail' and not re.match(r'^L\d$',ref): continue
    if r['route']=='ferry' and not ref: continue
    mode={'train':'train','subway':'metro','light_rail':'lightrail','ferry':'ferry'}[r['route']]
    L=LINES.setdefault(ref,dict(ref=ref,mode=mode,name=re.sub(r'^Ferry: ','',r['name']),colour=r['colour'] or '#555',stops=[]))
    if r['route']=='ferry': L['name']=ref+' ferry'
    for ty,mid,role in r['members']:
        if ty=='n' and role.startswith('stop') and mid in stops: L['stops'].append(stops[mid])
        elif ty=='n' and mid in stops and role in ('platform',''): L['stops'].append(stops[mid])
# ---------- stations: cluster same-type
def clean(n,t):
    n=re.sub(r' (Station|Light Rail|Light Rail Stop|Metro Station)$','',n)
    if t=='ferry':
        n=re.sub(r'^Manly Fast Ferry terminal.*','Circular Quay',n)
        n=re.sub(r',.*$','',n); n=re.sub(r' (Public )?(Ferry )?Wharf.*$','',n); n=re.sub(r' \d+[AB]?$','',n); n=re.sub(r' Wharf$','',n)
    return n.strip()
st=[dict(s,name=clean(s['name'],s['t'])) for s in out['stations']]
def dm(a,b): return math.hypot((a['lon']-b['lon'])*KX,(a['lat']-b['lat'])*KY)
clusters=[]
for s in st:
    for c in clusters:
        if c['t']==s['t'] and dm(c['m'][0],s)<350 and (c['name']==s['name'] or s['t']=='ferry' or dm(c['m'][0],s)<120):
            c['m'].append(s); break
    else: clusters.append(dict(t=s['t'],name=s['name'],m=[s]))
stations=[]
for c in clusters:
    lat=sum(x['lat'] for x in c['m'])/len(c['m']); lon=sum(x['lon'] for x in c['m'])/len(c['m'])
    # prefer node position (icon) of first non-area member
    nodes=[x for x in c['m'] if x['id']>0]
    if nodes: lat,lon=nodes[0]['lat'],nodes[0]['lon']
    name=min((x['name'] for x in c['m']),key=len)
    stations.append(dict(n=name,t=c['t'],lat=lat,lon=lon,l=set()))
for ref,L in LINES.items():
    for sp in L['stops']:
        best=None;bd=400 if L['mode']=='ferry' else 300
        for s in stations:
            rail={'train','metro'}
            if s['t']!=L['mode'] and not (s['t'] in rail and L['mode'] in rail): continue
            d=dm(s,sp)+(0 if s['t']==L['mode'] else 120)
            if d<bd: best,bd=s,d
        if best: best['l'].add(ref); best.setdefault('m',{best['t']}).add(L['mode'])
BADF={'White Bay Cruise Terminal','Ferry to La Perouse','Riverview College','Casino','Garden Island'}
BADL={'Tramway Museum','Waratah Loop (Sutherland)','Loftus Oval'}
def ok(s):
    if s['t']=='ferry': return s['n'] not in BADF
    if s['t']=='lightrail': return s['n'] not in BADL
    return bool(s['l'])
keep=[s for s in stations if ok(s) and BB.contains(Point(s['lon'],s['lat']))]
drop=[s['n']+'/'+s['t'] for s in stations if not s['l']]
print('stations kept',len(keep),collections.Counter(s['t'] for s in keep)); print('dropped',drop)
# ---------- POIs dedupe
POI=collections.defaultdict(list)
for p in out['poi']:
    if not BB.contains(Point(p['lon'],p['lat'])): continue
    c=p['c']
    if c=='airport' and not p['iata']: continue
    if c=='airport' and p['iata']=='RSE': continue
    L=POI[c]
    if any(q['name']==p['name'] and dm(q,p)<800 for q in L) or any(dm(q,p)<60 for q in L): continue
    L.append(p)
print({k:len(v) for k,v in POI.items()})
# ---------- sampled features
def sample(geoms,step):
    pts=[]
    for l in geoms:
        L=l.length*KX
        n=max(1,int(L/step))
        for i in range(n+1):
            p=l.interpolate(i/n,normalized=True); pts.append((round(p.y,5),round(p.x,5)))
    return pts
coast_lines=lines(coast_c)
coast_pts=sample(coast_lines,50)
water_b=[l for p in polys(water) for l in [p.exterior]+list(p.interiors)]
water_pts=sample(water_b,60)
lga_b=unary_union([v.boundary for v in lga.values()]).difference(land.boundary.buffer(0.0003))
lgab_pts=sample(lines(lga_b),60)
print('samples',len(coast_pts),len(water_pts),len(lgab_pts))
# parks for questions
park_items=[]
for n,g in pq:
    s=g.simplify(0.00006,preserve_topology=True)
    park_items.append(dict(n=n,p=enc_poly(s,0.00006)))
base=dict(bbox=[W,S,E,N],
  land=enc_poly(land,0.00006), water=enc_poly(water,0.00008), parks=enc_poly(parks_draw,0.0001),
  roads={k:enc_lines(unary_union([g.intersection(BB) for t,g in out['roads'] if t==k]),0.0001) for k in ('motorway','trunk','primary')},
  rail={k:enc_lines(unary_union([g.intersection(BB) for t,g in out['rail'] if t==k]),0.00006) for k in ('rail','subway','light_rail')})
feat=dict(
  stations=[dict(n=s['n'],t=s['t'],m=sorted(s.get('m',{s['t']})),lat=round(s['lat'],6),lon=round(s['lon'],6),l=sorted(s['l'])) for s in keep],
  lines=[dict(ref=L['ref'],mode=L['mode'],name=L['name'],colour=L['colour']) for L in LINES.values()],
  poi={k:[dict(n=p['name'],lat=round(p['lat'],6),lon=round(p['lon'],6)) for p in v] for k,v in POI.items()},
  coast=[x for p in coast_pts for x in p], water=[x for p in water_pts for x in p], lgab=[x for p in lgab_pts for x in p],
  parks=park_items,
  lga=[dict(n=nice_lga(k),p=enc_poly(v,0.0001)) for k,v in sorted(lga.items(),key=lambda kv:nice_lga(kv[0]))],
  suburb=[dict(n=k,p=enc_poly(v,0.0001)) for k,v in sorted(sub.items())])
import os; os.makedirs('../app/data',exist_ok=True)
json.dump(base,open('../app/data/base.json','w'),separators=(',',':'))
json.dump(feat,open('../app/data/features.json','w'),separators=(',',':'),ensure_ascii=False)
for f in ('base','features'): print(f, os.path.getsize(f'../app/data/{f}.json')//1024,'KB')
for k in ('land','water','parks','roads','rail'): print(k,len(json.dumps(base[k]))//1024)
for k in ('stations','poi','coast','water','lgab','parks','lga','suburb'): print(k,len(json.dumps(feat[k]))//1024)
