import json,math,struct,sys
if len(sys.argv) != 3: raise SystemExit('usage: project_sky_pillar_banner.py INPUT.glb OUTPUT.glb')
src, dst = sys.argv[1:]
data=open(src,'rb').read();magic,ver,total=struct.unpack_from('<4sII',data);assert (magic,ver)==(b'glTF',2)
n,t=struct.unpack_from('<I4s',data,12);assert t==b'JSON';doc=json.loads(data[20:20+n]);off=20+n;bn,bt=struct.unpack_from('<I4s',data,off);assert bt==b'BIN\0';buf=bytearray(data[off+8:off+8+bn])
# Blender's preview camera is orthographic with 23-unit width and sits at
# (1.5,-30,38), tilted towards the scene. glTF converts Blender's Z-up axes.
c=0.7048;s=0.7095;length=math.hypot(c,s);c/=length;s/=length
xy=1.45;depth=0.5;camera_up=(-30.0*s+38.0*c);depth_center=0.7095*9.44
positions=set();normals=set()
for mesh in doc['meshes']:
 for p in mesh['primitives']:
  positions.add(p['attributes']['POSITION']);normals.add(p['attributes']['NORMAL'])
def mapped(index,fn,update_bounds):
 a=doc['accessors'][index];v=doc['bufferViews'][a['bufferView']];assert a['componentType']==5126 and a['type']=='VEC3' and v.get('buffer',0)==0
 start=v.get('byteOffset',0)+a.get('byteOffset',0);stride=v.get('byteStride',12); values=[]
 for i in range(a['count']):
  pos=start+i*stride;x,y,z=struct.unpack_from('<fff',buf,pos); out=fn(x,y,z);struct.pack_into('<fff',buf,pos,*out);values.append(out)
 if update_bounds:
  a['min']=[min(v[k] for v in values) for k in range(3)];a['max']=[max(v[k] for v in values) for k in range(3)]
for ix in positions:
 mapped(ix,lambda x,y,z:(xy*(x-1.5),1+xy*(c*y-s*z-camera_up),depth*(s*y+c*z-depth_center)),True)
def norm(x,y,z):
 v=(x/xy,(c*y-s*z)/xy,(s*y+c*z)/depth);l=math.sqrt(sum(q*q for q in v));return tuple(q/l for q in v)
for ix in normals:mapped(ix,norm,False)
j=json.dumps(doc,separators=(',',':'),ensure_ascii=True).encode();j+=b' '*(-len(j)%4)
open(dst,'wb').write(struct.pack('<4sII',b'glTF',2,20+len(j)+8+len(buf))+struct.pack('<I4s',len(j),b'JSON')+j+struct.pack('<I4s',len(buf),b'BIN\0')+buf)
print('Converted',len(positions),'position and',len(normals),'normal accessors')
for x in doc['meshes']:
 for p in x['primitives']:
  a=doc['accessors'][p['attributes']['POSITION']];print(x['name'],[round(y,2) for y in a['min']],[round(y,2) for y in a['max']])
