import osmium, json, sys
from shapely import wkb
from shapely.geometry import mapping, Point, LineString
from shapely.ops import unary_union, linemerge
import shapely
fab = osmium.geom.WKBFactory()
stops={}
admin=[]
PBF = sys.argv[1]

out = {k: [] for k in ['stations','poi','coast','rail','roads','parks','water','lga','suburb']}

POI = {
 ('tourism','theme_park'):'amusement', ('tourism','zoo'):'zoo', ('tourism','aquarium'):'aquarium',
 ('leisure','golf_course'):'golf', ('tourism','museum'):'museum', ('amenity','cinema'):'cinema',
 ('amenity','hospital'):'hospital', ('amenity','library'):'library', ('natural','peak'):'mountain',
 ('aeroway','aerodrome'):'airport',
}
def poitype(t):
    for (k,v),c in POI.items():
        if t.get(k)==v: return c
    if t.get('diplomatic') in ('consulate','consulate_general','embassy') or (t.get('office')=='diplomatic'): return 'consulate'
    return None

class H(osmium.SimpleHandler):
    def __init__(s):
        super().__init__(); s.routes=[]
    def node(s, n):
        t=n.tags; name=t.get('name')
        st=None
        if t.get('railway') in ('station','halt'):
            st = 'metro' if t.get('station')=='subway' else ('lightrail' if t.get('station')=='light_rail' else 'train')
        elif t.get('railway')=='tram_stop': st='lightrail'
        elif t.get('amenity')=='ferry_terminal': st='ferry'
        if not st and t.get('public_transport')=='station':
            st = 'metro' if t.get('subway')=='yes' else ('lightrail' if t.get('light_rail')=='yes' or t.get('tram')=='yes' else ('train' if t.get('train')=='yes' else ('ferry' if t.get('ferry')=='yes' else None)))
        if (t.get('public_transport')=='stop_position' or t.get('railway') in ('stop','tram_stop')) and name:
            stops[n.id]=dict(name=name,lat=n.location.lat,lon=n.location.lon)
        if st and name:
            out['stations'].append(dict(id=n.id,name=name,t=st,lat=n.location.lat,lon=n.location.lon,net=t.get('network','')))
        pt=poitype(t)
        if pt and name:
            out['poi'].append(dict(c=pt,name=name,lat=n.location.lat,lon=n.location.lon,iata=t.get('iata','')))
    def way(s, w):
        t=w.tags
        try:
            if t.get('natural')=='coastline':
                out['coast'].append(wkb.loads(fab.create_linestring(w),hex=True))
            r=t.get('railway')
            if r in ('rail','subway','light_rail') and t.get('service') is None and t.get('usage') in (None,'main','branch'):
                out['rail'].append((r, wkb.loads(fab.create_linestring(w),hex=True)))
            hw=t.get('highway')
            if hw in ('motorway','trunk','primary'):
                out['roads'].append((hw, wkb.loads(fab.create_linestring(w),hex=True)))
        except Exception as e: pass
    def area(s, a):
        t=a.tags
        try:
            pt=poitype(t); name=t.get('name')
            st=None
            if t.get('railway')=='station' or t.get('public_transport')=='station':
                st = 'metro' if (t.get('station')=='subway' or t.get('subway')=='yes') else ('lightrail' if t.get('station')=='light_rail' else 'train')
                if t.get('amenity')=='ferry_terminal': st='ferry'
                if name:
                    g0=wkb.loads(fab.create_multipolygon(a),hex=True); c=g0.representative_point()
                    out['stations'].append(dict(id=-a.id,name=name,t=st,lat=c.y,lon=c.x,net=t.get('network','')))
            if pt or t.get('leisure')=='park' or t.get('natural')=='water' or t.get('boundary')=='administrative' or t.get('aeroway')=='aerodrome':
                g=wkb.loads(fab.create_multipolygon(a),hex=True)
            else: return
            if pt and name:
                c=g.representative_point()
                out['poi'].append(dict(c=pt,name=name,lat=c.y,lon=c.x,iata=t.get('iata',''),area=g.area))
            if t.get('leisure')=='park':
                out['parks'].append((name,g))
            if t.get('natural')=='water':
                out['water'].append((name,g))
            if t.get('boundary')=='administrative' and name and a.from_way()==False:
                lv=t.get('admin_level')
                if lv=='6': out['lga'].append((name,g))
                if lv in ('9','10'): out['suburb'].append((name,g))
        except Exception as e: pass
    def relation(s, r):
        t=r.tags
        if t.get('boundary')=='administrative' and t.get('admin_level') in ('6','9','10'):
            admin.append(dict(id=r.id,name=t.get('name'),lv=t.get('admin_level')))
        if t.get('type')=='route' and t.get('route') in ('train','subway','light_rail','ferry'):
            s.routes.append(dict(route=t.get('route'),ref=t.get('ref',''),name=t.get('name',''),colour=t.get('colour',''),
                network=t.get('network',''),members=[(m.type,m.ref,m.role) for m in r.members]))

h=H(); h.apply_file(PBF, locations=True)
import pickle
pickle.dump((out,h.routes,stops,admin),open('/home/claude/build/raw.pkl','wb'))
print({k:len(v) for k,v in out.items()}, len(h.routes))
