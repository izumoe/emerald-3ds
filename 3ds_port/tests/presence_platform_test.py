"""HOME and suspend preserve the original link rules while presence can leave."""
from pathlib import Path
import subprocess
import tempfile
from voxel_runtime_test import function

port=Path(__file__).resolve().parents[1]
source=(port/'src/3ds_platform.c').read_text()
fixture=r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
typedef int APT_HookType;
enum {APTHOOK_ONSLEEP,APTHOOK_ONSUSPEND,APTHOOK_ONRESTORE,APTHOOK_ONWAKEUP,APTHOOK_ONEXIT};
#define CTR_LOG_BOOT 1
static bool linked,presence,home,rejected,sExit;
static int leaves,wakes,signs;
static uint64_t sLastFrame,sLastTick,sExitStart;
static bool LocalLink_InSession(void){return linked;}
static bool LocalLink_PresenceReserved(void){return presence;}
static void LocalLink_LeaveBeforeSleep(void){++leaves;}
static void LocalLink_AfterWake(void){++wakes;}
static void CtrDayNight_Resume(void){}
static void CtrInput_Clear(void){}
static void CtrBottom_OnResume(void){}
static uint64_t CtrPlatform_Milliseconds(void){return 12;}
static bool aptIsHomeAllowed(void){return home;}
static void aptSetHomeAllowed(bool allowed){home=allowed;}
static bool aptCheckHomePressRejected(void){return rejected;}
static void CtrVideo_ShowNoHome(void){++signs;}
static void CtrLog_Write(int category,const char *format,...){(void)category;(void)format;}
'''
fixture+=function(source,'static void Lifecycle(')
fixture+=function(source,'static void UpdateHomeAllowed(void)')
fixture+='typedef uint32_t u32;\n'
fixture+=function((port/'src/main_3ds.c').read_text(),'static u32 LinearHeapForBudget(')
fixture+=r'''
int main(void){
    assert(LinearHeapForBudget(8u<<20,95u<<20)==(8u<<20));
    assert(LinearHeapForBudget(8u<<20,96u<<20)==(9u<<20));
    assert(LinearHeapForBudget(8u<<20,120u<<20)==(9u<<20));
    assert(LinearHeapForBudget(10u<<20,120u<<20)==(10u<<20));
    assert(LinearHeapForBudget(0,120u<<20)==0);
    UpdateHomeAllowed();assert(home);
    linked=true;rejected=true;UpdateHomeAllowed();assert(!home&&signs==1);
    presence=true;UpdateHomeAllowed();assert(home&&signs==1);
    Lifecycle(APTHOOK_ONSUSPEND,0);assert(leaves==1);
    presence=false;Lifecycle(APTHOOK_ONSUSPEND,0);assert(leaves==1);
    Lifecycle(APTHOOK_ONSLEEP,0);assert(leaves==2);
    Lifecycle(APTHOOK_ONRESTORE,0);assert(!wakes&&sLastFrame==12);
    Lifecycle(APTHOOK_ONWAKEUP,0);assert(wakes==1&&!sLastTick&&!sExitStart);
    Lifecycle(APTHOOK_ONEXIT,0);assert(sExit);
}
'''
with tempfile.TemporaryDirectory(prefix='presence-platform-') as directory:
    path=Path(directory);(path/'test.c').write_text(fixture)
    subprocess.run(['cc','-std=c99','-Wall','-Wextra','-Werror',str(path/'test.c'),'-o',str(path/'test')],check=True)
    subprocess.run([str(path/'test')],check=True)
print('PASS: presence HOME/suspend leave; RFU HOME protection and wake lifecycle preserved')
