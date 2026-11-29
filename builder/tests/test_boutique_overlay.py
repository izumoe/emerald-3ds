"""Authored map overlay through source and ROM-reconstructed builder trees."""
from __future__ import annotations
import argparse
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'builder')]
import vtree_manifest as manifest
from emerald3ds_builder import recipe,vtree,voxel

TREE=Path(os.environ.get('EMERALD_BOUTIQUE_TREE',ROOT if (ROOT/'data/layouts/layouts.json').is_file() else ROOT/'build/production'))
ROM=Path(os.environ['EMERALD_TEST_ROM']) if os.environ.get('EMERALD_TEST_ROM') else None
PREVIEW=None

def load_generator():
    spec=importlib.util.spec_from_file_location('boutique_overlay_generator',ROOT/'3ds_port/scripts/gen_boutique_maps.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module

def occurrences(data,pattern):
    start=0
    while True:
        at=data.find(pattern,start)
        if at<0:return
        yield at;start=at+1

def find_layout(rom,tree,entry):
    raw=(tree/entry['blockdata_filepath']).read_bytes();block=rom.find(raw)
    if block<0:raise AssertionError('Source blockdata not present in clean ROM: '+entry['id'])
    matches=[p-12 for p in occurrences(rom,struct.pack('<I',0x08000000+block)) if p>=12
             and struct.unpack_from('<II',rom,p-12)==(entry['width'],entry['height'])]
    if len(matches)!=1:raise AssertionError('Ambiguous original layout: '+entry['id'])
    return matches[0]

class BoutiqueOverlayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (TREE/'data/maps/OldaleTown_Boutique/map.json').is_file():raise unittest.SkipTest('Generate an applied boutique tree and pass --tree')

    def test_manifest_only_exempts_declared_authored_data(self):
        layouts=json.loads((TREE/'data/layouts/layouts.json').read_text())['layouts']
        groups=json.loads((TREE/'data/maps/map_groups.json').read_text())
        names={entry['name']:1 for entry in layouts if 'name'in entry}
        for group in groups['group_order']:
            for folder in groups[group]:names[json.loads((TREE/f'data/maps/{folder}/map.json').read_text())['name']]=1
        meta=manifest.metadata(TREE,names);manifest.validate_rom_symbols(meta)
        self.assertEqual(meta['layouts'][441:443],[{'id':'LAYOUT_OLDALE_TOWN_MART_BOUTIQUE'},{'id':'LAYOUT_OLDALE_TOWN_BOUTIQUE'}])
        self.assertNotIn('OldaleTown_Boutique',[m['folder']for m in meta['maps']])
        inputs=manifest.binary_inputs(TREE)
        self.assertFalse(any('/OldaleTown_Boutique/'in p or '/OldaleTown_MartBoutique/'in p for p in inputs))
        self.assertIn('data/layouts/Mart/map.bin',inputs)
        del names['Mart_Layout']
        with self.assertRaisesRegex(ValueError,'LAYOUT_MART'):manifest.validate_rom_symbols(manifest.metadata(TREE,names))

    def test_partial_moved_duplicate_or_misgrouped_overlays_refused(self):
        layouts=json.loads((TREE/'data/layouts/layouts.json').read_text());groups=json.loads((TREE/'data/maps/map_groups.json').read_text())
        record=json.loads((TREE/'data/maps/OldaleTown_Boutique/map.json').read_text())
        changes=[]
        bad=copy.deepcopy(layouts);bad['layouts'].pop();changes.append((bad,groups,record))
        bad=copy.deepcopy(layouts);bad['layouts'].append(bad['layouts'][441]);changes.append((bad,groups,record))
        bad=copy.deepcopy(layouts);bad['layouts'][441],bad['layouts'][440]=bad['layouts'][440],bad['layouts'][441];changes.append((bad,groups,record))
        bad=copy.deepcopy(groups);bad[bad['group_order'][2]].append('OldaleTown_Boutique');changes.append((layouts,bad,record))
        bad=copy.deepcopy(groups);bad['group_order'].remove('gMapGroup_IndoorBoutiques');bad[bad['group_order'][2]].append('OldaleTown_Boutique')
        old=copy.deepcopy(layouts);old['layouts']=old['layouts'][:441];changes.append((old,bad,record))
        bad=copy.deepcopy(record);bad['name']='AnotherRoom';changes.append((layouts,groups,bad))
        for ls,gs,mj in changes:
            with tempfile.TemporaryDirectory(prefix='boutique-invalid-') as temporary:
                root=Path(temporary);g=load_generator()
                for name,value in [('data/layouts/layouts.json',ls),('data/maps/map_groups.json',gs),('data/maps/OldaleTown_Boutique/map.json',mj)]:g.json_write(root/name,value)
                with self.assertRaises(ValueError):manifest.validate_generated_overlays(root)

    def test_real_rom_recipe_reconstructs_maps_art_and_authored_mesh(self):
        if ROM is None:self.skipTest('Pass --rom or EMERALD_TEST_ROM for the real clean-ROM recipe check')
        rom=ROM.read_bytes();self.assertEqual(hashlib.sha1(rom).hexdigest(),'f3ae088181bf583e55daf962a92bb46f4f1d07b7')
        layouts=json.loads((TREE/'data/layouts/layouts.json').read_text())['layouts'];mart=layouts[62]
        lo=find_layout(rom,TREE,mart)
        self.assertEqual(lo,0x427150)
        warps=struct.pack('<hhBBBBhhBBBB',3,7,0,3,10,0,4,7,0,3,10,0);wo=rom.find(warps);self.assertGreater(wo,0)
        events=[p-8 for p in occurrences(rom,struct.pack('<I',0x08000000+wo)) if p>=8 and rom[p-8:p-4]==b'\3\2\0\0'];self.assertEqual(len(events),1)
        headers=[p-4 for p in occurrences(rom,struct.pack('<I',0x08000000+events[0])) if p>=4
                 and struct.unpack_from('<I',rom,p-4)[0]==0x08000000+lo and struct.unpack_from('<H',rom,p-4+18)[0]==63]
        self.assertEqual(headers,[0x482bf0]);header=headers[0]
        town_map=json.loads((TREE/'data/maps/OldaleTown/map.json').read_text());town_index=next(i+1 for i,e in enumerate(layouts)if e['id']==town_map['layout'])
        town_lo=find_layout(rom,TREE,layouts[town_index-1])
        town_headers=[p for p in occurrences(rom,struct.pack('<I',0x08000000+town_lo)) if p+28<len(rom)
                      and struct.unpack_from('<H',rom,p+18)[0]==town_index and rom[p+23]==1]
        self.assertEqual(len(town_headers),1)
        primary,secondary=struct.unpack_from('<II',rom,lo+16)
        all_meta=manifest.metadata(TREE,{})
        paths=['data/layouts/Mart/map.bin','data/layouts/Mart/border.bin']
        paths += ['graphics/object_events/palettes/brendan.gbapal','graphics/object_events/palettes/may.gbapal']
        for folder in ('primary/building','secondary/shop'):
            base=TREE/'data/tilesets'/folder
            paths += [(base/name).relative_to(TREE).as_posix() for name in ('metatiles.bin','metatile_attributes.bin','tiles.4bpp')]
            paths += [p.relative_to(TREE).as_posix() for p in sorted((base/'palettes').glob('*.gbapal'))]
        inputs=[]
        for path in paths:
            data=(TREE/path).read_bytes();off=rom.find(data)
            if off>=0:ops=[['C',off,len(data)]]
            else:
                packed=Path(str(TREE/path)+'.lz').read_bytes();off=rom.find(packed);self.assertGreaterEqual(off,0,path)
                self.assertEqual(recipe.lz77_decompress(rom,off),data);ops=[['Z',off]]
            inputs.append(dict(path=path,size=len(data),crc=zlib.crc32(data)&0xffffffff,ops=ops))
        minimal=[{'id':entry['id']}for entry in layouts]
        minimal[62]=dict(id=mart['id'],name=mart['name'],rom=lo,blockdata_filepath=mart['blockdata_filepath'],border_filepath=mart['border_filepath'])
        relevant=[item for item in all_meta['metatiles_h'] if '/primary/building/'in item[1] or '/secondary/shop/'in item[1]]
        meta=dict(layouts_table_label='gMapLayouts',layouts=minimal,
            maps=[dict(folder='OldaleTown_Mart',id='MAP_OLDALE_TOWN_MART',name='OldaleTown_Mart',group=2,num=4,rom=header),
                  dict(folder='OldaleTown',id='MAP_OLDALE_TOWN',name='OldaleTown',group=0,num=10,rom=town_headers[0])],
            tilesets={'gTileset_Building':primary-0x08000000,'gTileset_Shop':secondary-0x08000000},
            map_types={'8':'MAP_TYPE_INDOOR','1':'MAP_TYPE_TOWN'},connection_directions={},metatiles_h=relevant,
            headers_h=[['gTileset_Building','gMetatiles_InsideBuilding'],['gTileset_Shop','gMetatiles_Shop']],metatile_behaviors=all_meta['metatile_behaviors'])
        original=recipe.Recipe(0,hashlib.sha1(rom).hexdigest(),'boutique-real-rom-fixture',inputs=inputs,vtree=meta)
        fixture=recipe.Recipe.from_bytes(original.to_bytes());self.assertEqual(fixture.literals,b'')
        with tempfile.TemporaryDirectory(prefix='boutique-recipe-') as temporary:
            root=Path(temporary);vtree.build_tree(rom,fixture,root)
            port=root/'3ds_port';shutil.copytree(ROOT/'3ds_port/scripts',port/'scripts',ignore=shutil.ignore_patterns('__pycache__'))
            shared=port/'assets/voxel/trainer_colorways.inc';shared.parent.mkdir(parents=True)
            shutil.copy2(ROOT/'3ds_port/assets/voxel/trainer_colorways.inc',shared)
            voxel.run_step_inprocess(port/'scripts/gen_boutique_maps.py',['--tree',str(root),'--builder'],port)
            for folder in ('OldaleTown_Boutique','OldaleTown_MartBoutique'):
                for part in ('map.bin','border.bin'):self.assertEqual((root/f'data/layouts/{folder}/{part}').read_bytes(),(TREE/f'data/layouts/{folder}/{part}').read_bytes())
            self.assertEqual(json.loads((root/'data/maps/OldaleTown_Boutique/map.json').read_text()),json.loads((TREE/'data/maps/OldaleTown_Boutique/map.json').read_text()))
            def warps(path):
                return [dict(item,dest_warp_id=int(item['dest_warp_id']))for item in json.loads(path.read_text())['warp_events']]
            self.assertEqual(warps(root/'data/maps/OldaleTown_Mart/map.json'),warps(TREE/'data/maps/OldaleTown_Mart/map.json'))
            check=port/'scripts/check_boutique_recipe.py'
            check.write_text('''import hashlib,json,sys\nimport voxel_building as vb\nimport dump_region_art as d\nimport voxel_boutique as boutique\nroot=sys.argv[1]\nvb.ROOT=d.ROOT=root\nmodels=boutique.build_models()\nassert [m.layout.layout_index for m in models]==[443,442]\nassert all(not boutique.validate_model(m)for m in models)\nart=models[1].layout.cell_image(0x285)\nroom=models[0]\nimage=vb.render_scene(vb.Camera((5.5,.5,4.5),pitch=38,yaw=16,distance=13,width=160,height=96),[(vb.model_world_tris(room,0,0),room.art)],scale=1)\nassert len(set(image.getdata()))>20\nif len(sys.argv)>2:image.save(sys.argv[2])\ngarments=[hashlib.sha256(boutique.garment_image(style,avatar).tobytes()).hexdigest()for avatar in range(2)for style in range(4)]\nassert garments[0]!=garments[4]\nprint(json.dumps({'art':hashlib.sha256(art.tobytes()).hexdigest(),'render':hashlib.sha256(image.tobytes()).hexdigest(),'triangles':room.triangle_count(),'garments':garments}))\n''')
            outputs=[]
            for source in (TREE,root):
                args=[sys.executable,str(check),str(source.resolve())]
                if source==root and PREVIEW:args.append(str(PREVIEW))
                result=subprocess.run(args,check=True,capture_output=True,text=True);outputs.append(json.loads(result.stdout))
            self.assertEqual(outputs[0],outputs[1])

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--tree',type=Path,default=TREE);parser.add_argument('--rom',type=Path,default=ROM);parser.add_argument('--preview',type=Path)
    args,rest=parser.parse_known_args();TREE=args.tree.resolve();ROM=args.rom;PREVIEW=args.preview
    unittest.main(argv=[sys.argv[0]]+rest)
