/* Main-thread account sidecar. No game-save data or renderer-owned state. */
#ifndef __3DS__
#define _POSIX_C_SOURCE 200809L
#endif
#include "3ds_cosmetics.h"
#include "3ds_online.h"
#include "3ds_online_config.h"
#include "3ds_data.h"
#include <mbedtls/sha256.h>
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
#ifdef __3DS__
#include <3ds.h>
#include "3ds_platform.h"
#endif
#ifndef O_NOFOLLOW
#define O_NOFOLLOW 0
#endif

#define RECORD_SIZE 148
#define HASH_OFFSET 116
struct Profile {
    uint32_t generation, revision, owned, counter, pending, pendingRevision;
    uint8_t id[16], secret[32], create, equipped, pendingPalette;
};
static struct {
    struct Profile profile;
    uint8_t scope[32], caHash[32], status, valid, prepared, booted, authSent, authReady, equipSent;
    uint8_t preview, previewing, storageError;
    uint32_t generation, linkGeneration;
    char directory[384], paths[2][464];
    int slot;
    const char *message;
} sC;

static uint32_t R32(const uint8_t *p) { return (uint32_t)p[0]<<24|(uint32_t)p[1]<<16|(uint32_t)p[2]<<8|p[3]; }
static void W32(uint8_t *p,uint32_t n) { p[0]=n>>24;p[1]=n>>16;p[2]=n>>8;p[3]=n; }
static void Status(uint8_t status,const char *message)
{
    if (sC.status!=status || sC.message!=message) sC.generation++;
    sC.status=status;sC.message=message;
}
static const char *Base(void)
{
#ifdef __3DS__
    return CTR_DATA_DIR;
#else
    const char *base=getenv("EMERALD_COSMETICS_DIR");return base&&*base?base:NULL;
#endif
}
static int HashScope(const struct OnlineLinkConfig *cfg,uint8_t out[32],uint8_t caHash[32])
{
    uint8_t data[512],port[2];size_t n,total=0;int ok=0;
    FILE *file;mbedtls_sha256_context hash;
    if (!cfg || cfg->insecureLoopback || !cfg->port || !memchr(cfg->host,0,sizeof(cfg->host))
        || !memchr(cfg->serverName,0,sizeof(cfg->serverName)) || !memchr(cfg->caPath,0,sizeof(cfg->caPath))) return 0;
    file=fopen(cfg->caPath,"rb");if(!file)return 0;
    mbedtls_sha256_init(&hash);int good=!mbedtls_sha256_starts(&hash,0);
    while(good&&(n=fread(data,1,sizeof(data),file))!=0){total+=n;if(total>16384||mbedtls_sha256_update(&hash,data,n))good=0;}
    good=good&&!ferror(file)&&total>0&&!mbedtls_sha256_finish(&hash,caHash);fclose(file);mbedtls_sha256_free(&hash);
    if(!good)return 0;
    port[0]=cfg->port>>8;port[1]=cfg->port;
    mbedtls_sha256_init(&hash);
    if (!mbedtls_sha256_starts(&hash,0)
        && !mbedtls_sha256_update(&hash,(const uint8_t*)cfg->host,strlen(cfg->host)+1)
        && !mbedtls_sha256_update(&hash,port,2)
        && !mbedtls_sha256_update(&hash,(const uint8_t*)cfg->serverName,strlen(cfg->serverName)+1)
        && !mbedtls_sha256_update(&hash,caHash,32) && !mbedtls_sha256_finish(&hash,out))ok=1;
    mbedtls_sha256_free(&hash);return ok;
}
static int Paths(void)
{
    const char *base=Base();char hex[65];
    if(!base||snprintf(sC.directory,sizeof(sC.directory),"%s%sprofiles",base,base[strlen(base)-1]=='/'?"":"/")>=(int)sizeof(sC.directory))return 0;
    for(int i=0;i<32;i++)snprintf(hex+2*i,3,"%02x",sC.scope[i]);
    for(int i=0;i<2;i++)if(snprintf(sC.paths[i],sizeof(sC.paths[i]),"%s/%s.%d",sC.directory,hex,i)>=(int)sizeof(sC.paths[i]))return 0;
    return 1;
}
static int Directory(int create)
{
    struct stat st;
#ifdef __3DS__
    int result=stat(sC.directory,&st);
#else
    int result=lstat(sC.directory,&st);
#endif
    if(result) {
        if(errno!=ENOENT||!create)return errno==ENOENT?0:-1;
        if(mkdir(sC.directory,0700))return -1;
        if(stat(sC.directory,&st))return -1;
    }
    if(!S_ISDIR(st.st_mode))return -1;
#ifndef __3DS__
    if((st.st_mode&077)!=0||st.st_uid!=geteuid())return -1;
#endif
    return 1;
}
static void Encode(uint8_t out[RECORD_SIZE],const struct Profile *p)
{
    memset(out,0,RECORD_SIZE);memcpy(out,"EMCOSM1",7);memcpy(out+8,sC.scope,32);W32(out+40,p->generation);
    memcpy(out+44,p->id,16);memcpy(out+60,p->secret,32);out[92]=p->create;out[93]=p->equipped;out[94]=p->pendingPalette;
    W32(out+96,p->revision);W32(out+100,p->owned);W32(out+104,p->counter);W32(out+108,p->pending);W32(out+112,p->pendingRevision);
    mbedtls_sha256(out,HASH_OFFSET,out+HASH_OFFSET,0);
}
static int Decode(struct Profile *p,const uint8_t data[RECORD_SIZE])
{
    uint8_t hash[32],anyId=0,anySecret=0;
    if(mbedtls_sha256(data,HASH_OFFSET,hash,0)||memcmp(hash,data+HASH_OFFSET,32)
        ||memcmp(data,"EMCOSM1\0",8)||memcmp(data+8,sC.scope,32)||data[95])return 0;
    memset(p,0,sizeof(*p));p->generation=R32(data+40);memcpy(p->id,data+44,16);memcpy(p->secret,data+60,32);
    p->create=data[92];p->equipped=data[93];p->pendingPalette=data[94];p->revision=R32(data+96);p->owned=R32(data+100);
    p->counter=R32(data+104);p->pending=R32(data+108);p->pendingRevision=R32(data+112);
    for(int i=0;i<16;i++)anyId|=p->id[i];
    for(int i=0;i<32;i++)anySecret|=p->secret[i];
    return p->generation&&anyId&&anySecret&&p->create<=1&&p->equipped<4&&p->pendingPalette<4
        &&!(p->owned&~15u)&&(p->owned&(1u<<p->equipped))&&(!p->pending||p->pending<=p->counter);
}
static int ReadSlot(int slot,struct Profile *out)
{
    uint8_t data[RECORD_SIZE];struct stat st;size_t have=0;int fd=open(sC.paths[slot],O_RDONLY|O_NOFOLLOW);
    if(fd<0)return errno==ENOENT?0:-3;
    if(fstat(fd,&st)||!S_ISREG(st.st_mode)){close(fd);return -3;}
#ifndef __3DS__
    if((st.st_mode&077)||st.st_uid!=geteuid()){close(fd);return -3;}
#endif
    int ok=st.st_size==RECORD_SIZE;
    if(!ok){uint8_t prefix[8];ssize_t n=read(fd,prefix,8);close(fd);return n==8&&!memcmp(prefix,"EMCOSM",6)&&memcmp(prefix,"EMCOSM1\0",8)?-2:-1;}
    while(ok&&have<sizeof(data)){ssize_t n=read(fd,data+have,sizeof(data)-have);if(n<0&&errno==EINTR)continue;if(n<0){close(fd);return -3;}if(!n){ok=0;break;}have+=(size_t)n;}
    close(fd);
    if(have>=8&&!memcmp(data,"EMCOSM",6)&&memcmp(data,"EMCOSM1\0",8))return -2;
    return ok&&Decode(out,data)?1:-1;
}
static int Load(void)
{
    struct Profile p[2];int a=Directory(0);if(a<=0)return a;
    a=ReadSlot(0,&p[0]);int b=ReadSlot(1,&p[1]);
    if(a<=-2||b<=-2)return -1;
    /* A torn inactive write was never sent before fsync. Recover the other
     * valid slot; AUTH reconciles any server-ahead durable request counter. */
    if(a<=0&&b<=0)return a<0||b<0?-1:0;
    if(a<0)a=0;
    if(b<0)b=0;
    if(!a&&!b)return 0;
    int slot=!a?1:!b?0:p[1].generation>p[0].generation?1:0;
    if(a&&b&&(memcmp(p[0].id,p[1].id,16)||memcmp(p[0].secret,p[1].secret,32)
        ||(p[0].generation==p[1].generation&&memcmp(&p[0],&p[1],sizeof(p[0])))))return -1;
    sC.profile=p[slot];
    if(a&&b&&sC.profile.counter<p[1-slot].counter)sC.profile.counter=p[1-slot].counter;
    sC.slot=slot;sC.valid=1;return 1;
}
static int Save(struct Profile *next)
{
    uint8_t data[RECORD_SIZE];int slot=sC.valid?1-sC.slot:0,fd,ok=1;size_t done=0;
    if(sC.profile.generation==UINT32_MAX||Directory(1)!=1)return 0;
    next->generation=sC.profile.generation+1;Encode(data,next);
    fd=open(sC.paths[slot],O_WRONLY|O_CREAT|O_TRUNC|O_NOFOLLOW,0600);if(fd<0)return 0;
    while(done<sizeof(data)){ssize_t n=write(fd,data+done,sizeof(data)-done);if(n<0&&errno==EINTR)continue;if(n<=0){ok=0;break;}done+=(size_t)n;}
    if(ok&&fsync(fd))ok=0;
    if(close(fd))ok=0;
#ifndef __3DS__
    /* Linux needs directory fsync for newly created entries. SD uses its
     * devoptab file flush; alternating slots avoid FAT rename replacement. */
    if(ok){fd=open(sC.directory,O_RDONLY|O_NOFOLLOW);if(fd<0)ok=0;else{if(fsync(fd))ok=0;close(fd);}}
#endif
    if(!ok)return 0;
    struct Profile check;if(ReadSlot(slot,&check)!=1||memcmp(&check,next,sizeof(check)))return 0;
    sC.profile=*next;sC.slot=slot;sC.valid=1;return 1;
}
static int Random(uint8_t *out,size_t size)
{
#ifdef __3DS__
    if(R_FAILED(psInit()))return 0;
    Result result=PS_GenerateRandomBytes(out,size);psExit();return R_SUCCEEDED(result);
#else
    int fd=open("/dev/urandom",O_RDONLY);size_t have=0;if(fd<0)return 0;
    while(have<size){ssize_t n=read(fd,out+have,size-have);if(n<0&&errno==EINTR)continue;if(n<=0){close(fd);return 0;}have+=(size_t)n;}close(fd);return 1;
#endif
}
static int Prepare(const struct OnlineLinkConfig *cfg,int create)
{
    sC.booted=1;sC.prepared=0;sC.valid=0;sC.storageError=0;sC.authSent=sC.authReady=sC.equipSent=0;
    sC.previewing=0;memset(&sC.profile,0,sizeof(sC.profile));sC.profile.owned=1;sC.slot=0;sC.generation++;
    if(!cfg||cfg->insecureLoopback){Status(CTR_COSMETICS_UNAVAILABLE,"Styles require a verified TLS relay.");return 0;}
    if(!HashScope(cfg,sC.scope,sC.caHash)||!Paths()){Status(CTR_COSMETICS_ERROR,"Cannot read the profile trust configuration.");return 0;}
    int loaded=Load();
    if(loaded<0){sC.storageError=1;Status(CTR_COSMETICS_ERROR,"Profile files need recovery; keep their backup.");return 0;}
    if(!loaded&&create){struct Profile next=sC.profile;uint8_t seed[48];
        if(!Random(seed,sizeof(seed))){Status(CTR_COSMETICS_ERROR,"Cannot create secure profile credentials.");return 0;}
        memcpy(next.id,seed,16);memcpy(next.secret,seed+16,32);memset(seed,0,sizeof(seed));next.create=1;
        if(!Save(&next)){sC.storageError=1;Status(CTR_COSMETICS_ERROR,"Cannot save profile credentials.");return 0;}
    }
    sC.prepared=sC.valid;
    Status(create&&sC.valid?CTR_COSMETICS_CONNECTING:CTR_COSMETICS_OFFLINE,NULL);return 1;
}
int CtrCosmetics_Prepare(const struct OnlineLinkConfig *cfg){return Prepare(cfg,1);}
static void Bootstrap(void)
{
    struct OnlineLinkConfig cfg;FILE *file=NULL;const char *base=Base();
    if(!base)return;
#ifdef __3DS__
    if(!strcmp(CtrData_BackendName(),"none"))return;
    file=CtrFs_OpenData("online.ini","r");
#else
    char path[512];
    if(snprintf(path,sizeof(path),"%s%sonline.ini",base,base[strlen(base)-1]=='/'?"":"/")<(int)sizeof(path))file=fopen(path,"r");
#endif
    sC.booted=1;if(!file)return;
    char dataDir[384];
    int size=snprintf(dataDir,sizeof(dataDir),"%s%s",base,base[strlen(base)-1]=='/'?"":"/");
    int ok=size<(int)sizeof(dataDir)&&OnlineLink_ReadConfig(file,dataDir,&cfg);fclose(file);if(ok)Prepare(&cfg,0);
}
void CtrCosmetics_Frame(void)
{
    if(!sC.booted)Bootstrap();
    uint8_t caps=OnlineLink_CosmeticsCapabilities();uint32_t generation=OnlineLink_Generation();
    if(generation!=sC.linkGeneration){sC.linkGeneration=generation;sC.authSent=sC.authReady=sC.equipSent=0;}
    if(!sC.prepared||sC.storageError)return;
    if(!caps){sC.authSent=sC.authReady=sC.equipSent=0;Status(OnlineLink_InSession()?CTR_COSMETICS_CONNECTING:CTR_COSMETICS_OFFLINE,NULL);return;}
    if(caps==1){Status(CTR_COSMETICS_UNAVAILABLE,"This relay does not provide trainer styles.");return;}
    if(!sC.authSent){uint8_t hash[32];
        if(!OnlineLink_CosmeticsTrustHash(hash)||memcmp(hash,sC.caHash,32)){Status(CTR_COSMETICS_ERROR,"Relay trust changed; reconnect before using styles.");return;}
        if(OnlineLink_CosmeticsAuthenticate(sC.profile.create?0:1,sC.profile.id,sC.profile.secret)){sC.authSent=1;Status(CTR_COSMETICS_CONNECTING,NULL);}
    }
    struct OnlineCosmeticsState state;
    while(OnlineLink_CosmeticsPoll(&state)){
        if((!state.request&&(!sC.authSent||sC.authReady))
            ||(state.request&&(!sC.authReady||!sC.equipSent||state.request!=sC.profile.pending))){
            Status(CTR_COSMETICS_ERROR,"Unexpected profile reply; reconnect.");sC.authReady=0;return;
        }
        if(state.status){
            if(state.request){struct Profile next=sC.profile;next.pending=0;
                if(!Save(&next)){sC.storageError=1;Status(CTR_COSMETICS_ERROR,"Cannot save the profile response.");return;}}
            sC.authReady=0;Status(state.status==6?CTR_COSMETICS_UNAVAILABLE:CTR_COSMETICS_ERROR,
                state.status==4?"This style is not owned.":state.status==5?"Profile changed; reconnect to refresh it.":"Profile unavailable; reconnect to retry.");return;
        }
        if(!state.revision||state.revision<sC.profile.revision||state.lastRequest<state.request){Status(CTR_COSMETICS_ERROR,"Profile revision went backwards.");sC.authReady=0;return;}
        struct Profile next=sC.profile;next.create=0;next.revision=state.revision;next.owned=state.owned;next.equipped=state.equipped;
        if(next.counter<state.lastRequest)next.counter=state.lastRequest;
        if(next.pending&&next.pending<state.lastRequest)next.pending=0;
        if(state.request)next.pending=0;
        if(!Save(&next)){sC.storageError=1;Status(CTR_COSMETICS_ERROR,"Cannot save the confirmed style.");return;}
        sC.authReady=1;sC.equipSent=0;sC.generation++;Status(next.pending?CTR_COSMETICS_SAVING:CTR_COSMETICS_READY,NULL);
    }
    if(sC.authReady&&sC.profile.pending&&!sC.equipSent)
        if(OnlineLink_CosmeticsEquip(sC.profile.pending,sC.profile.pendingRevision,sC.profile.pendingPalette)){sC.equipSent=1;Status(CTR_COSMETICS_SAVING,NULL);}
}
uint8_t CtrCosmetics_Equip(uint8_t palette)
{
    if(sC.status!=CTR_COSMETICS_READY||!sC.authReady||palette>=4||!(sC.profile.owned&(1u<<palette))||palette==sC.profile.equipped||sC.profile.counter==UINT32_MAX)return 0;
    struct Profile next=sC.profile;next.counter++;next.pending=next.counter;next.pendingRevision=next.revision;next.pendingPalette=palette;
    if(!Save(&next)){sC.storageError=1;Status(CTR_COSMETICS_ERROR,"Cannot save the style request.");return 0;}
    sC.equipSent=0;Status(CTR_COSMETICS_SAVING,NULL);return 1;
}
uint8_t CtrCosmetics_Status(void){return sC.status;}
const char *CtrCosmetics_StatusText(void){
    static const char *names[]={"OFFLINE","CONNECTING","READY","SAVING","UNAVAILABLE","PROFILE ERROR"};
    return sC.message?sC.message:names[sC.status<=CTR_COSMETICS_ERROR?sC.status:CTR_COSMETICS_ERROR];
}
uint8_t CtrCosmetics_Equipped(void){return sC.profile.equipped;}
uint32_t CtrCosmetics_Owned(void){return sC.profile.owned?sC.profile.owned:1;}
uint32_t CtrCosmetics_Generation(void){return sC.generation;}
void CtrCosmetics_Preview(uint8_t palette){if(palette<4){sC.preview=palette;sC.previewing=1;}}
void CtrCosmetics_ClearPreview(void){sC.previewing=0;}
uint8_t CtrCosmetics_DisplayPalette(void){return sC.previewing?sC.preview:CtrCosmetics_Equipped();}
const char *CtrCosmetics_Name(uint8_t palette){static const char *names[]={"ORIGINAL","OCEAN","SUNSET","PLUM"};return names[palette<4?palette:0];}
