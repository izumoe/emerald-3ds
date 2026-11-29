"""Validate authored maps and the actual asynchronous field-special lifecycle."""
from __future__ import annotations
import argparse
import copy
import importlib.util
import json
from pathlib import Path
import struct
import subprocess
import tempfile

from voxel_runtime_test import function

ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('boutique_generator',ROOT/'3ds_port/scripts/gen_boutique_maps.py')
generator=importlib.util.module_from_spec(spec);spec.loader.exec_module(generator)


def map_checks(tree):
    layouts=json.loads((tree/'data/layouts/layouts.json').read_text())
    layouts['layouts']=[e for e in layouts['layouts'] if e['id'] not in generator.GENERATED_LAYOUTS]
    groups=json.loads((tree/'data/maps/map_groups.json').read_text())
    if generator.GROUP in groups['group_order']:groups['group_order'].remove(generator.GROUP);groups.pop(generator.GROUP)
    marts={p.parent.name:json.loads(p.read_text()) for p in (tree/'data/maps').glob('*/map.json')
           if json.loads(p.read_text()).get('layout') in ('LAYOUT_MART',generator.MART_LAYOUT)}
    marts['OldaleTown_Mart']['layout']='LAYOUT_MART';marts['OldaleTown_Mart']['warp_events']=marts['OldaleTown_Mart']['warp_events'][:2]
    assert len(marts)==13  # Twelve active Marts plus Lilycove's unused Mart.
    with tempfile.TemporaryDirectory(prefix='boutique-maps-') as temporary:
        work=Path(temporary)
        generator.json_write(work/'data/layouts/layouts.json',layouts);generator.json_write(work/'data/maps/map_groups.json',groups)
        for name,record in marts.items():generator.json_write(work/f'data/maps/{name}/map.json',record)
        for part in ('map.bin','border.bin'):generator.write(work/f'data/layouts/Mart/{part}',(tree/f'data/layouts/Mart/{part}').read_bytes())
        generator.generate(work)
        updated=json.loads((work/'data/layouts/layouts.json').read_text())['layouts']
        assert updated[:441]==layouts['layouts'] and [e['id'] for e in updated[441:]]==[generator.MART_LAYOUT,generator.BOUTIQUE_LAYOUT]
        after_groups=json.loads((work/'data/maps/map_groups.json').read_text())
        assert after_groups['group_order'][:34]==groups['group_order'] and after_groups['group_order'][34]==generator.GROUP
        for key in groups:assert after_groups[key]==groups[key] if key!='group_order' else True
        for name,old in marts.items():
            new=json.loads((work/f'data/maps/{name}/map.json').read_text())
            if name!='OldaleTown_Mart':assert new==old
            else:assert new['warp_events'][:2]==old['warp_events'] and new['warp_events'][2]==dict(x=5,y=1,elevation=0,dest_map='MAP_OLDALE_TOWN_BOUTIQUE',dest_warp_id='0')
        base=struct.unpack('<88H',(work/'data/layouts/Mart/map.bin').read_bytes())
        clone=struct.unpack('<88H',(work/'data/layouts/OldaleTown_MartBoutique/map.bin').read_bytes())
        assert [i for i,(a,b) in enumerate(zip(base,clone)) if a!=b]==[5,16]
        assert (clone[5],clone[16])==(0x067d,0x0685)
        attributes=struct.unpack('<'+'H'*((tree/'data/tilesets/secondary/shop/metatile_attributes.bin').stat().st_size//2),(tree/'data/tilesets/secondary/shop/metatile_attributes.bin').read_bytes())
        assert attributes[0x85]&255==0x69
        assert 'METATILE_Shop_Door_Elevator' in (tree/'src/field_door.c').read_text()
        room=json.loads((work/'data/maps/OldaleTown_Boutique/map.json').read_text())
        assert room['warp_events']==[dict(x=5,y=9,elevation=0,dest_map='MAP_OLDALE_TOWN_MART',dest_warp_id='2')]
        assert room['object_events'][0]['x']==3 and room['object_events'][0]['y']==3
        assert [(event['x'],event['y']) for event in room['bg_events']]==[(8,3),(9,3),(8,5),(9,5)]
        for style,event in enumerate(room['bg_events']):
            assert event['player_facing_dir']=='BG_EVENT_PLAYER_FACING_NORTH' and event['elevation']==0
            label=event['script']+'::'
            script=generator.SCRIPT[generator.SCRIPT.index(label):]
            script=script[:script.index('\n\n')]
            assert f'setvar VAR_0x8004, {style}' in script
            assert 'Try on the '+generator.RACK_STYLES[style][2]+' style.' in generator.SCRIPT
        blocks=generator.boutique_blocks();seen={(5,9)};pending=[(5,9)]
        while pending:
            x,y=pending.pop()
            for xx,yy in ((x-1,y),(x+1,y),(x,y-1),(x,y+1)):
                if 0<=xx<11 and 0<=yy<10 and not ((blocks[yy*11+xx]>>10)&3) and (xx,yy) not in seen:seen.add((xx,yy));pending.append((xx,yy))
        assert (3,4) in seen and all((5,y) in seen for y in range(2,10))
        furniture={(1,3),(2,3),(9,2),(7,7),(8,7)}|{(x,y)for x in(8,9)for y in(3,5)}
        assert all((blocks[y*11+x]>>10)&3 for x,y in furniture)
        assert all((x,y) in seen for x,y in ((8,4),(9,4),(8,6),(9,6)))
        # Authored walls and racks must not inherit automatic Mart shelf text.
        # Counter behavior remains for the short counter/bench; it has no text.
        for y in range(10):
            for x in range(11):
                behavior=attributes[(blocks[y*11+x]&1023)-512]&255
                if (x,y)==(5,9):assert behavior==0x65
                else:assert behavior in (0,0x80),(x,y,behavior)
                if x in (0,10) or y<2 or (y==9 and x!=5) or (x,y)in{(8,3),(9,3),(8,5),(9,5)}:
                    assert behavior==0,(x,y,behavior)
        snapshots={p.relative_to(work):(p.read_bytes(),p.stat().st_mtime_ns) for p in work.rglob('*') if p.is_file()}
        generator.generate(work)
        assert all((work/p).read_bytes()==data and (work/p).stat().st_mtime_ns==mtime for p,(data,mtime) in snapshots.items())


def lifecycle_checks(tree):
    bridge=(ROOT/'3ds_port/src/3ds_boutique.c').read_text()
    bridge='\n'.join(line for line in bridge.splitlines() if not line.startswith('#include'))
    allocation=function((tree/'src/task.c').read_text(),'u8 CreateTask(')
    migration=function((tree/'src/overworld.c').read_text(),'static void LoadSaveblockMapHeader(')
    source=r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <string.h>
typedef uint8_t u8;typedef uint16_t u16;typedef int16_t s16;typedef bool bool8;
#define TRUE true
#define FALSE false
#define NUM_TASKS 16
#define TASK_NONE 255
typedef void(*TaskFunc)(u8);
struct Task{TaskFunc func;bool isActive;u8 prev,next,priority;s16 data[16];}gTasks[16];
static bool scriptEnabled=true,fieldLocked=true,modal,openSucceeds=true;static unsigned resumes,opens;
u16 gSpecialVar_0x8004;static u16 openedStyle=65535;
static void InsertTask(u8 id){(void)id;}
static void Dummy(u8 id){(void)id;}
static bool8 FuncIsActiveTask(TaskFunc fn){for(u8 i=0;i<16;i++)if(gTasks[i].isActive&&gTasks[i].func==fn)return true;return false;}
static u8 FindTaskIdByFunc(TaskFunc fn){for(u8 i=0;i<16;i++)if(gTasks[i].isActive&&gTasks[i].func==fn)return i;return TASK_NONE;}
static void DestroyTask(u8 id){assert(gTasks[id].isActive);gTasks[id].isActive=false;}
static void ScriptContext_Enable(void){assert(!scriptEnabled&&fieldLocked);scriptEnabled=true;resumes++;}
int CtrBottom_OpenWardrobe(void){assert(!scriptEnabled&&fieldLocked);opens++;openedStyle=65535;modal=openSucceeds;return modal;}
int CtrBottom_OpenWardrobeStyle(u16 style){assert(style<4);int result=CtrBottom_OpenWardrobe();openedStyle=style;return result;}
int CtrBottom_WardrobeIsOpen(void){return modal;}
'''+allocation+'\n'+bridge+r'''
struct MapLayout{u16 id;};struct MapHeader{u16 mapLayoutId;const struct MapLayout*mapLayout;}gMapHeader,header;
static struct {struct{u8 mapGroup,mapNum;}location;u16 mapLayoutId;}save,*gSaveBlock1Ptr=&save;
#define PORT_BRIDGE 1
#define MAP_OLDALE_TOWN_MART ((2<<8)|4)
#define MAP_GROUP(map) ((map)>>8)
#define MAP_NUM(map) ((map)&255)
#define LAYOUT_MART 63
static const struct MapHeader*Overworld_GetMapHeaderByGroupAndId(u8 a,u8 b){(void)a;(void)b;return &header;}
static const struct MapLayout*GetMapLayout(void){static struct MapLayout out;out.id=save.mapLayoutId;return &out;}
'''+migration+r'''
int main(void){
 for(u8 i=0;i<16;i++){gTasks[i].isActive=true;gTasks[i].func=Dummy;gTasks[i].data[0]=1234;}
 assert(CreateTask(Dummy,8)==0);assert(!Port_OpenBoutiqueWardrobe()&&!Port_PreviewBoutiqueStyle());assert(gTasks[0].func==Dummy&&gTasks[0].data[0]==1234&&scriptEnabled&&!resumes);
 memset(gTasks,0,sizeof(gTasks));
 for(unsigned repeat=0;repeat<10;repeat++){
  openSucceeds=(repeat%2)==0;unsigned oldOpens=opens,oldResumes=resumes;
  assert(Port_OpenBoutiqueWardrobe());u8 id=FindTaskIdByFunc(Task_BoutiqueWardrobe);assert(id<16&&!Port_OpenBoutiqueWardrobe());
  gTasks[id].func(id);assert(opens==oldOpens&&resumes==oldResumes&&scriptEnabled);
  scriptEnabled=false;gTasks[id].func(id);
  assert(openedStyle==65535);
  if(openSucceeds){for(unsigned frame=0;frame<30;frame++)gTasks[id].func(id);assert(!scriptEnabled&&modal&&resumes==oldResumes);modal=false;gTasks[id].func(id);}
  assert(scriptEnabled&&fieldLocked&&resumes==oldResumes+1&&!FuncIsActiveTask(Task_BoutiqueWardrobe));
 }
 for(u16 style=0;style<4;style++){
  openSucceeds=(style%2)==0;gSpecialVar_0x8004=style;unsigned before=resumes;
  assert(Port_PreviewBoutiqueStyle());u8 id=FindTaskIdByFunc(Task_BoutiqueWardrobe);
  gSpecialVar_0x8004=65535;assert(!Port_PreviewBoutiqueStyle());gTasks[id].func(id);
  assert(scriptEnabled);scriptEnabled=false;gTasks[id].func(id);assert(openedStyle==style);
  if(openSucceeds){assert(modal&&!scriptEnabled);modal=false;gTasks[id].func(id);}
  assert(scriptEnabled&&resumes==before+1&&!FuncIsActiveTask(Task_BoutiqueWardrobe));
 }
 for(unsigned i=0;i<3;i++){gSpecialVar_0x8004=(u16[]){4,256,65535}[i];assert(!Port_PreviewBoutiqueStyle()&&!FuncIsActiveTask(Task_BoutiqueWardrobe));}
 header.mapLayoutId=442;save.location.mapGroup=2;save.location.mapNum=4;save.mapLayoutId=63;LoadSaveblockMapHeader();assert(save.mapLayoutId==442&&gMapHeader.mapLayout->id==442);
 save.location.mapNum=3;save.mapLayoutId=63;LoadSaveblockMapHeader();assert(save.mapLayoutId==63);
 save.location.mapNum=4;save.mapLayoutId=400;LoadSaveblockMapHeader();assert(save.mapLayoutId==400);
}
'''
    with tempfile.TemporaryDirectory(prefix='boutique-special-') as temporary:
        root=Path(temporary);(root/'test.c').write_text(source)
        subprocess.run(['cc','-std=c99','-Wall','-Wextra','-Werror',str(root/'test.c'),'-o',str(root/'test')],check=True)
        subprocess.run([str(root/'test')],check=True)


def main():
    default=ROOT if (ROOT/'data/layouts/layouts.json').is_file() else ROOT/'build/production'
    parser=argparse.ArgumentParser();parser.add_argument('--tree',type=Path,default=default);args=parser.parse_args()
    map_checks(args.tree);lifecycle_checks(args.tree)
    print('PASS: append-only map/layout IDs, unchanged other Marts, animated-door warp/return, walkable route, idempotent generation, saved-layout migration, modal open/cancel/failure and real full-task-pool return0')

if __name__=='__main__':main()
