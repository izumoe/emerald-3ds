#include "3ds_presence.h"
#include "3ds_online.h"
#include "3ds_cosmetics.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

static uint32_t clockMs;
static uint8_t session, error;
static int linked, reserved, configMissing, captureOK=1, preloaded, sends;
static struct OnlineLinkConfig configured;
static CtrPresenceState local={0,-128,512,1,2,3,4,0,1,1};
static struct OnlinePresencePeer incoming[40];
static int count;
static uint8_t sent[20];
static int cosmeticsFrames;
int CtrCosmetics_Prepare(const struct OnlineLinkConfig*cfg){assert(cfg->cosmetics==1);return 1;}
void CtrCosmetics_Frame(void){cosmeticsFrames++;}
FILE *CtrPresenceTest_OpenConfig(void) {
    if(configMissing) return NULL;
    FILE*f=tmpfile(); assert(f);
    fputs("server=127.0.0.1\nport=24890\nserver_name=localhost\n",f);rewind(f);return f;
}
bool CtrPresenceTest_Capture(CtrPresenceState*out){*out=local;return captureOK;}
void CtrPresenceTest_Preload(void){++preloaded;}
uint8_t LocalLink_InSession(void){return linked;}
int LocalLink_ReservePresence(void){assert(!reserved);reserved=1;return 1;}
void LocalLink_ReleasePresence(void){assert(session!=1&&session!=2);reserved=0;}
const char *LocalLink_OnlineErrorText(void){return "The online connection ended.";}
int OnlineLink_Configure(const struct OnlineLinkConfig*cfg){configured=*cfg;return 1;}
void OnlineLink_StartSession(uint8_t kind){assert(kind==7&&reserved);session=1;}
void OnlineLink_LeaveSession(void){session=4;}
uint8_t OnlineLink_GetSession(void){return session;}
uint8_t OnlineLink_LastError(void){return error;}
uint32_t OnlineLink_Milliseconds(void){return clockMs;}
void OnlineLink_GetRoomCode(char out[9]){memcpy(out,"ABCD2345",9);}
int OnlineLink_SetPresence(const uint8_t data[20]){assert(reserved);memcpy(sent,data,20);++sends;return 1;}
int OnlineLink_GetPresence(struct OnlinePresencePeer*out,int max){assert(max>=count);memcpy(out,incoming,(size_t)count*sizeof(*out));return count;}
static void W32(uint8_t*p,uint32_t n){p[0]=n>>24;p[1]=n>>16;p[2]=n>>8;p[3]=n;}
static void Peer(int slot,uint16_t id,uint32_t seq,int32_t x,int32_t y,uint8_t map){
    struct OnlinePresencePeer*p=&incoming[slot];memset(p,0,sizeof(*p));p->id=id;p->receivedMs=clockMs;
    W32(p->data,seq);p->data[4]=1;p->data[5]=map;p->data[6]=3;p->data[7]=4;
    W32(p->data+8,(uint32_t)x);W32(p->data+12,(uint32_t)y);p->data[18]=1;
}
int main(void){
    CtrPresencePeer peers[40];char code[9];
    assert(CtrPresence_Status()==CTR_PRESENCE_OFF&&!CtrPresence_Active());
    linked=1;assert(!CtrPresence_Create()&&!reserved);linked=0;
    configMissing=1;assert(!CtrPresence_Create()&&!reserved);configMissing=0;
    captureOK=0;assert(!CtrPresence_Create());captureOK=1;assert(!CtrPresence_Join("bad"));
    assert(CtrPresence_Create()&&reserved&&preloaded==1);
    assert(configured.capacity==40&&!configured.action&&!configured.code[0]&&configured.cosmetics==1);
    assert(CtrPresence_Active()&&!CtrPresence_Create());
    CtrPresence_Frame();assert(!sends&&!CtrPresence_NearbyCount());
    session=2;clockMs=100;count=1;Peer(0,2,1,256,512,2);CtrPresence_Frame();
    assert(sends==1&&sent[3]==1&&sent[8]==255&&sent[11]==128);
    CtrPresence_GetRoomCode(code);assert(!strcmp(code,"ABCD2345"));
    assert(CtrPresence_GetPeers(peers,40)==1&&peers[0].x==1&&peers[0].y==2);
    incoming[0].palette=3;CtrPresence_Frame();assert(CtrPresence_GetPeers(peers,40)==1&&peers[0].palette==3);
    clockMs=150;local.xQ8=0;CtrPresence_Frame();assert(sends==1);
    clockMs=200;Peer(0,2,2,512,512,2);CtrPresence_Frame();assert(sends==2);
    clockMs=250;assert(CtrPresence_GetPeers(peers,40)==1&&peers[0].x>1.49f&&peers[0].x<1.51f);
    clockMs=300;CtrPresence_Frame();assert(sends==2);
    clockMs=1199;CtrPresence_Frame();assert(sends==2);
    clockMs=1200;CtrPresence_Frame();assert(sends==3);
    Peer(0,2,3,25600,512,2);CtrPresence_Frame();assert(CtrPresence_GetPeers(peers,40)==1&&peers[0].x==100);
    Peer(0,2,4,512,512,3);CtrPresence_Frame();assert(!CtrPresence_NearbyCount());
    count=40;for(int i=0;i<40;++i)Peer(i,(uint16_t)(i+2),10,256*i,512,2);
    CtrPresence_Frame();assert(CtrPresence_GetPeers(peers,40)==40);
    for(int i=0;i<40;++i)Peer(i,(uint16_t)(i+102),11,256*i,512,2);
    CtrPresence_Frame();assert(CtrPresence_GetPeers(peers,40)==40&&peers[0].id>=102);
    clockMs+=3001;CtrPresence_Frame();assert(!CtrPresence_NearbyCount());
    for(int i=0;i<40;++i)Peer(i,(uint16_t)(i+102),12,256*i,512,2);
    CtrPresence_Frame();assert(CtrPresence_NearbyCount()==40);
    local.visible=0;clockMs+=100;CtrPresence_Frame();assert(!CtrPresence_NearbyCount()&&!sent[18]);
    local.visible=1;clockMs+=100;CtrPresence_Frame();assert(CtrPresence_NearbyCount()==40);
    CtrPresence_Leave();assert(CtrPresence_Status()==CTR_PRESENCE_LEAVING&&!CtrPresence_NearbyCount());
    assert(reserved);CtrPresence_Frame();assert(!reserved&&!CtrPresence_Active());
    assert(CtrPresence_Join("abcd2345")&&configured.action==1&&!strcmp(configured.code,"ABCD2345"));
    session=3;error=3;CtrPresence_Frame();assert(!reserved&&CtrPresence_Status()==CTR_PRESENCE_ERROR);
    CtrPresence_Leave();assert(CtrPresence_Status()==CTR_PRESENCE_OFF);
    int frames=cosmeticsFrames;CtrPresence_Frame();assert(cosmeticsFrames==frames+1);
    puts("PASS: presence lifecycle, Q8 wire, rate limit, interpolation, teleport, forty-peer replacement, stale/map/cutscene hiding");
}
