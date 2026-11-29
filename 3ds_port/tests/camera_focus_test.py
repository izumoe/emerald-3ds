"""Exercise actual focus retarget/reset code with moving actors and rapid cues."""
from pathlib import Path
import subprocess, tempfile
root = Path(__file__).resolve().parents[1]
s = (root/'src/voxel/ctr_voxel.c').read_text(encoding='utf-8-sig')
def function(signature):
    a=s.index(signature); b=s.index('{',a); depth=1; i=b+1
    while depth:
        depth+=(s[i]=='{')-(s[i]=='}'); i+=1
    return s[a:i]
code='''
#include <stdbool.h>
#include <assert.h>
#include <math.h>
#include "voxel_cinematic_lens.h"
typedef struct {float x,y,z,targetX,targetY,targetZ;} Camera;
static struct {bool active,returning;} sScriptCamera={true,false};
static Camera sCamera={0,0,10,0,0,0};
static struct {VoxelLensTween roll,focus,dolly; unsigned focusActor; bool focusActorActive; float referenceDepth,referenceFov,focusFromOffset;} sCinematicLens;
static float depths[]={0,2,-2}; static bool found=true;
static bool VoxelEntities_GetLocalWorldPos(unsigned a,float*x,float*z,float*g)
{if(!found || a>2)return false; *x=-.5f;*z=depths[a]-.7f;*g=-.5f;return true;}
float CtrVoxel_FocusDistance(void);
'''
code+=function('static void FocusStart(')+'\n'+function('void CtrVoxel_ScriptFocus(')+'\n'+function('void CtrVoxel_ScriptFocusReset(')+'\n'+function('float CtrVoxel_FocusDistance(')
code+='''
static void near(float a,float b){assert(fabsf(a-b)<0.001f);}
int main(void){
 near(CtrVoxel_FocusDistance(),10); CtrVoxel_ScriptFocus(1,60);
 for(int i=0;i<30;i++){VoxelLens_Step(&sCinematicLens.focus);} near(CtrVoxel_FocusDistance(),9);
 CtrVoxel_ScriptFocus(2,60); near(CtrVoxel_FocusDistance(),9);
 for(int i=0;i<30;i++){VoxelLens_Step(&sCinematicLens.focus);} near(CtrVoxel_FocusDistance(),10.5f);
 depths[2]=-4; for(int i=30;i<60;i++)VoxelLens_Step(&sCinematicLens.focus); near(CtrVoxel_FocusDistance(),14);
 CtrVoxel_ScriptFocusReset(60); near(CtrVoxel_FocusDistance(),14);
 for(int i=0;i<60;i++){VoxelLens_Step(&sCinematicLens.focus);} near(CtrVoxel_FocusDistance(),10);
 found=false; CtrVoxel_ScriptFocus(1,1);VoxelLens_Step(&sCinematicLens.focus);near(CtrVoxel_FocusDistance(),10);
 return 0;}
'''
with tempfile.TemporaryDirectory() as tmp:
 src=Path(tmp)/'focus.c';exe=Path(tmp)/'focus';src.write_text(code)
 subprocess.run(['cc','-std=c99','-Wall','-Wextra','-I'+str(root/'src/voxel'),str(src),'-lm','-o',str(exe)],check=True)
 subprocess.run([str(exe)],check=True)
print('camera focus: animated retarget, moving actor, reset and missing actor pass')
