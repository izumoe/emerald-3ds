#define _POSIX_C_SOURCE 200809L
#include <assert.h>
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
static int failSync;
static int TestSync(int fd){if(failSync){errno=EIO;return -1;}return fsync(fd);}
#define fsync TestSync
#include "../src/3ds_cosmetics.c"
#undef fsync

static uint8_t caps,linked,badTrust,authAction;
static uint32_t epoch=1,authCalls,equipCalls,request,revision;
static uint8_t palette,authId[16],authSecret[32];
static struct OnlineCosmeticsState reply;
static int hasReply;
uint8_t OnlineLink_CosmeticsCapabilities(void){return caps;}
uint32_t OnlineLink_Generation(void){return epoch;}
uint8_t OnlineLink_InSession(void){return linked;}
uint8_t OnlineLink_CosmeticsTrustHash(uint8_t out[32]){memcpy(out,sC.caHash,32);if(badTrust)out[0]^=1;return 1;}
uint8_t OnlineLink_CosmeticsAuthenticate(uint8_t action,const uint8_t id[16],const uint8_t secret[32]){
    struct Profile saved;assert(ReadSlot(sC.slot,&saved)==1);assert(!memcmp(id,saved.id,16)&&!memcmp(secret,saved.secret,32));
    authAction=action;memcpy(authId,id,16);memcpy(authSecret,secret,32);authCalls++;return 1;
}
uint8_t OnlineLink_CosmeticsEquip(uint32_t req,uint32_t rev,uint8_t pal){
    struct Profile saved;assert(ReadSlot(sC.slot,&saved)==1);assert(saved.pending==req&&saved.pendingRevision==rev&&saved.pendingPalette==pal);
    equipCalls++;request=req;revision=rev;palette=pal;return 1;
}
uint8_t OnlineLink_CosmeticsPoll(struct OnlineCosmeticsState *out){if(!hasReply)return 0;*out=reply;hasReply=0;return 1;}
static void Reply(uint32_t req,uint32_t rev,uint32_t last,uint8_t pal,uint8_t status){
    reply=(struct OnlineCosmeticsState){status,pal,req,rev,status?0:15,last};hasReply=1;CtrCosmetics_Frame();
}
static void Cold(void){memset(&sC,0,sizeof(sC));caps=linked=hasReply=badTrust=0;epoch++;}
static void Corrupt(const char *path){FILE*f=fopen(path,"wb");assert(f);fputs("torn",f);fclose(f);}
int main(int argc,char **argv){
    assert(argc==2);assert(!setenv("EMERALD_COSMETICS_DIR",argv[1],1));char ca[512],ini[512];
    snprintf(ca,sizeof(ca),"%s/ca.pem",argv[1]);FILE*f=fopen(ca,"wb");assert(f);fputs("test trusted certificate bytes",f);fclose(f);
    snprintf(ini,sizeof(ini),"%s/online.ini",argv[1]);f=fopen(ini,"w");assert(f);fputs("server=127.0.0.1\nport=24873\nserver_name=localhost\nca_file=ca.pem\n",f);fclose(f);
    struct OnlineLinkConfig cfg={0};strcpy(cfg.host,"127.0.0.1");strcpy(cfg.serverName,"localhost");strcpy(cfg.caPath,ca);cfg.port=24873;cfg.cosmetics=1;cfg.capacity=40;
    CtrCosmetics_Frame();assert(CtrCosmetics_Equipped()==0&&!sC.valid);struct stat st;assert(stat(sC.directory,&st)&&errno==ENOENT);
    assert(CtrCosmetics_Prepare(&cfg));assert(sC.valid&&sC.profile.create&&authCalls==0);
    linked=1;caps=2;CtrCosmetics_Frame();assert(authCalls==1&&authAction==0);
    Reply(0,1,0,0,0);assert(CtrCosmetics_Status()==CTR_COSMETICS_READY&&!sC.profile.create);
    uint32_t gen=CtrCosmetics_Generation();CtrCosmetics_Preview(3);assert(CtrCosmetics_DisplayPalette()==3&&CtrCosmetics_Equipped()==0&&CtrCosmetics_Generation()==gen);CtrCosmetics_ClearPreview();assert(!CtrCosmetics_DisplayPalette());
    assert(CtrCosmetics_Equip(2)&&!CtrCosmetics_Equipped()&&!equipCalls);CtrCosmetics_Frame();assert(equipCalls==1&&request==1&&revision==1&&palette==2);
    uint8_t identity[48];memcpy(identity,authId,16);memcpy(identity+16,authSecret,32);
    /* Restart before the acknowledgment: exact request survives disk reload. */
    Cold();CtrCosmetics_Frame();assert(!CtrCosmetics_Equipped()&&sC.profile.pending==1&&CtrCosmetics_Status()==CTR_COSMETICS_OFFLINE);
    assert(CtrCosmetics_Prepare(&cfg));caps=2;linked=1;CtrCosmetics_Frame();assert(authAction==1&&!memcmp(identity,authId,16)&&!memcmp(identity+16,authSecret,32));
    Reply(0,2,1,2,0);assert(CtrCosmetics_Equipped()==2&&equipCalls==2&&request==1&&revision==1&&palette==2);
    Reply(1,2,1,2,0);assert(!sC.profile.pending&&CtrCosmetics_Status()==CTR_COSMETICS_READY);
    /* An older SD backup refreshes its counter from the durable server. */
    Cold();assert(CtrCosmetics_Prepare(&cfg));caps=2;linked=1;CtrCosmetics_Frame();Reply(0,5,100,2,0);
    assert(sC.profile.counter==100&&CtrCosmetics_Equip(1));CtrCosmetics_Frame();assert(request==101&&revision==5);
    Reply(101,6,101,1,0);assert(CtrCosmetics_Equipped()==1);
    assert(CtrCosmetics_Equip(3));CtrCosmetics_Frame();assert(request==102);
    Cold();assert(CtrCosmetics_Prepare(&cfg));caps=2;linked=1;CtrCosmetics_Frame();unsigned sent=equipCalls;
    Reply(0,10,500,1,0);assert(!sC.profile.pending&&sC.profile.counter==500&&equipCalls==sent);
    /* No request leaves after a local flush failure. */
    sent=equipCalls;failSync=1;assert(!CtrCosmetics_Equip(3));CtrCosmetics_Frame();assert(equipCalls==sent&&CtrCosmetics_Status()==CTR_COSMETICS_ERROR);failSync=0;
    /* A torn inactive file recovers the surviving identity, without replacing it. */
    char paths[2][464];memcpy(paths,sC.paths,sizeof(paths));int good=sC.slot;Corrupt(paths[1-good]);
    Cold();assert(CtrCosmetics_Prepare(&cfg));assert(!memcmp(sC.profile.id,identity,16));
    f=fopen(paths[1-good],"rb");assert(f);char torn[5]={0};assert(fread(torn,1,4,f)==4&&!memcmp(torn,"torn",4));fclose(f);
    struct Profile older=sC.profile;assert(older.generation>1);older.generation--;older.counter+=50;older.pending=0;
    uint8_t mixed[RECORD_SIZE];Encode(mixed,&older);f=fopen(paths[1-good],"wb");assert(f&&fwrite(mixed,1,sizeof(mixed),f)==sizeof(mixed));fclose(f);
    Cold();assert(CtrCosmetics_Prepare(&cfg)&&sC.profile.counter==older.counter);Corrupt(paths[1-good]);
    /* Future formats must survive beside an older, valid slot. */
    uint8_t future[RECORD_SIZE];Encode(future,&sC.profile);future[6]='2';mbedtls_sha256(future,HASH_OFFSET,future+HASH_OFFSET,0);
    f=fopen(paths[1-good],"wb");assert(f&&fwrite(future,1,sizeof(future),f)==sizeof(future));fclose(f);
    Cold();assert(!CtrCosmetics_Prepare(&cfg)&&CtrCosmetics_Status()==CTR_COSMETICS_ERROR);
    f=fopen(paths[1-good],"rb");assert(f&&fread(future,1,sizeof(future),f)==sizeof(future)&&future[6]=='2');fclose(f);
    /* Both corrupt files refuse creation and retain their contents. */
    Corrupt(paths[1-good]);Corrupt(paths[good]);Cold();assert(!CtrCosmetics_Prepare(&cfg)&&CtrCosmetics_Status()==CTR_COSMETICS_ERROR);assert(!sC.valid);
    for(int i=0;i<2;i++){f=fopen(paths[i],"rb");assert(f&&fgetc(f)=='t');fclose(f);unlink(paths[i]);}
    /* New trust scope creates a separate identity; plaintext never creates one. */
    cfg.port++;Cold();assert(CtrCosmetics_Prepare(&cfg)&&memcmp(sC.profile.id,identity,16));
    caps=2;linked=1;badTrust=1;sent=authCalls;CtrCosmetics_Frame();assert(authCalls==sent&&CtrCosmetics_Status()==CTR_COSMETICS_ERROR);
    cfg.insecureLoopback=1;Cold();assert(!CtrCosmetics_Prepare(&cfg)&&CtrCosmetics_Status()==CTR_COSMETICS_UNAVAILABLE);
    puts("PASS: durable identity, offline restore, confirmed-only display, exact pending replay, server counter recovery, flush gating, torn-slot recovery, corrupt refusal and trust scoping");
    return 0;
}
