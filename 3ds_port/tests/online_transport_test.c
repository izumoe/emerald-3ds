#include "3ds_local.h"
#include "3ds_online.h"
#include "3ds_online_config.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

struct Backend { unsigned init, shutdown, sends; uint8_t enabled,state,kind; uint32_t generation; };
static struct Backend near, net;
static int haveConfig=1, haveBuild=1;
static struct OnlineLinkConfig received;
static const char *endpoint="server=127.0.0.1\nport=24873\nserver_name=localhost\n";
uint32_t LinkTest_Milliseconds(void) {return 1234;}
FILE *CtrFs_OpenAsset(const char *name)
{
    FILE *f; unsigned char b[32];
    assert(!strcmp(name,"engine/build_id.bin"));
    if(!haveBuild) return NULL;
    f=tmpfile();assert(f);memset(b,42,sizeof b);assert(fwrite(b,1,32,f)==32);rewind(f);return f;
}
FILE *CtrFs_OpenData(const char *name,const char *mode)
{
    FILE *f;assert(!strcmp(name,"online.ini")&&!strcmp(mode,"r"));
    if(!haveConfig)return NULL;
    f=tmpfile();assert(f);fputs(endpoint,f);rewind(f);return f;
}
#define BACKEND(prefix,b) \
 void prefix##_Shutdown(void){b.enabled=0;b.shutdown++;b.state=4;b.generation++;} \
 uint8_t prefix##_Enabled(void){return b.enabled;} \
 uint16_t prefix##_MyId(void){return b.state==2?7:0;} \
 uint32_t prefix##_Generation(void){return b.generation;} \
 void prefix##_SetAdvert(uint8_t h,uint8_t n,const uint8_t*d){(void)h;(void)n;(void)d;} \
 int prefix##_GetPeers(struct LocalPeer*p,int m){(void)p;(void)m;return 0;} \
 void prefix##_Send(uint16_t d,const void*p,uint32_t n){(void)d;(void)p;(void)n;b.sends++;} \
 uint8_t prefix##_PollEvent(struct LocalEvent*e){(void)e;return 0;} \
 void prefix##_StartSession(uint8_t k){b.state=1;b.kind=k;} \
 void prefix##_LeaveSession(void){b.state=4;b.generation++;} \
 uint8_t prefix##_GetSession(void){return b.enabled?b.state:0;} \
 uint8_t prefix##_GetSessionKind(void){return b.kind;} \
 uint8_t prefix##_InSession(void){return b.state==1||b.state==2;}
BACKEND(NearbyLink,near)
BACKEND(OnlineLink,net)
void NearbyLink_Init(void){near.init++;near.enabled=1;near.state=4;near.generation=0;}
void OnlineLink_Init(const uint8_t b[32]){assert(b[0]==42);net.init++;net.enabled=1;net.state=4;net.generation=0;}
void NearbyLink_LeaveBeforeSleep(void){NearbyLink_LeaveSession();}
void NearbyLink_AfterWake(void){}
uint32_t NearbyLink_Milliseconds(void){return 1234;}
int OnlineLink_Configure(const struct OnlineLinkConfig*c){received=*c;return !OnlineLink_InSession();}
void OnlineLink_GetRoomCode(char out[9]){memcpy(out,"ABCDEFGH",9);}
uint8_t OnlineLink_LastError(void){return 0;}

static int Parse(const char *s,struct OnlineLinkConfig*c)
{
 FILE*f=tmpfile();int ok;assert(f);fputs(s,f);rewind(f);ok=OnlineLink_ReadConfig(f,"sdmc:/3ds/emerald3ds/",c);fclose(f);return ok;
}
int main(void)
{
 struct OnlineLinkConfig c;uint32_t g;char code[9];
 assert(Parse(endpoint,&c));assert(c.port==24873&&c.capacity==2&&!c.insecureLoopback);
 assert(!strcmp(c.caPath,"sdmc:/3ds/emerald3ds/online-ca.der"));
 assert(!Parse("server=x\nport=0\nserver_name=x\n",&c));
 assert(!Parse("server=x\nport=65536\nserver_name=x\n",&c));
 assert(!Parse("server=x\nport=1\nport=2\nserver_name=x\n",&c));
 assert(!Parse("server=x\nport=1\n",&c));
 assert(!Parse("server=x\nport=1\nserver_name=x\ninsecure_loopback=2\n",&c));
 assert(!Parse("server=x\nport=1\nserver_name=x\nignore_certificate=1\n",&c));
 assert(Parse("server=127.0.0.1\nport=1\ninsecure_loopback=1\n",&c));
 LocalLink_Init();assert(near.init==1&&!net.init&&!LocalLink_IsOnline());
 LocalLink_Send(1,"a",1);assert(near.sends==1&&!net.sends);
 LocalLink_StartSession(2);assert(LocalLink_InSession());assert(!LocalLink_SetOnline(1));
 near.state=2;assert(!LocalLink_SetOnline(1));
 LocalLink_LeaveSession();g=LocalLink_Generation();
 haveConfig=0;assert(!LocalLink_ConfigureOnline(0,"",0));assert(!LocalLink_IsOnline());haveConfig=1;
 haveBuild=0;assert(!LocalLink_ConfigureOnline(0,"",0));assert(!LocalLink_IsOnline());haveBuild=1;
 assert(LocalLink_ConfigureOnline(0,"",0));assert(net.init==1&&near.shutdown==1&&LocalLink_IsOnline());
 assert(LocalLink_Generation()!=g);g=LocalLink_Generation();
 assert(!received.action&&!received.code[0]&&!received.rules);
 LocalLink_Send(1,"b",1);assert(near.sends==1&&net.sends==1);
 assert(LocalLink_SetOnline(1));assert(net.init==1);
 LocalLink_StartSession(2);assert(LocalLink_InSession());assert(!LocalLink_SetOnline(0));
 LocalLink_GetOnlineRoomCode(code);assert(!strcmp(code,"ABCDEFGH"));
 LocalLink_LeaveBeforeSleep();assert(!LocalLink_InSession());assert(LocalLink_Generation()!=g);
 g=LocalLink_Generation();assert(LocalLink_SetOnline(0));assert(near.init==2&&net.shutdown==1);
 assert(LocalLink_Generation()!=g);g=LocalLink_Generation();assert(LocalLink_Generation()==g);
 assert(LocalLink_ConfigureOnline(1,"ABCDEFGH",0));assert(received.action==1&&!strcmp(received.code,"ABCDEFGH"));
 assert(LocalLink_ReservePresence() && LocalLink_PresenceReserved());
 assert(!LocalLink_ConfigureOnline(0,"",0) && !LocalLink_MyId());
 g=net.sends;LocalLink_Send(1,"ignored",7);assert(net.sends==g);
 assert(LocalLink_GetSession()==4 && !LocalLink_GetSessionKind());
 OnlineLink_StartSession(7);assert(LocalLink_InSession());
 LocalLink_StartSession(2);assert(net.kind==7);
 LocalLink_LeaveSession();assert(net.state==1);
 assert(!LocalLink_SetOnline(0));LocalLink_ReleasePresence();assert(LocalLink_PresenceReserved());
 LocalLink_LeaveBeforeSleep();LocalLink_ReleasePresence();assert(!LocalLink_PresenceReserved());
 LocalLink_Shutdown();assert(!LocalLink_Enabled());LocalLink_Init();assert(!LocalLink_IsOnline());
 puts("PASS: nearby/online routing, lazy init, busy switch rejection, generations, sleep, config validation");
 return 0;
}
