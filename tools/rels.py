import osmium, glob, pickle
from shapely import wkb
fab=osmium.geom.WKBFactory()
res=[]
class A(osmium.SimpleHandler):
    def area(s,a):
        t=a.tags
        if t.get('boundary')=='administrative' and not a.from_way():
            try: res.append((t.get('admin_level'),t.get('name'),wkb.loads(fab.create_multipolygon(a),hex=True)))
            except Exception as e: print('fail',t.get('name'),e)
for f in glob.glob('rel/*.osm'):
    A().apply_file(f, locations=True)
pickle.dump(res,open('rels.pkl','wb'))
print(len(res), [(l,n,round(g.area,4)) for l,n,g in res if l=='6'])
