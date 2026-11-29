#define _POSIX_C_SOURCE 200809L
#include "3ds_online.h"
#include "3ds_cosmetics.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(int argc,char **argv)
{
    if(argc!=6&&argc!=7)return 2;
    setvbuf(stdout,NULL,_IOLBF,0);
    if(setenv("EMERALD_COSMETICS_DIR",argv[5],1))return 2;
    struct OnlineLinkConfig config={0};uint8_t build[32];memset(build,1,sizeof(build));
    snprintf(config.host,sizeof(config.host),"%s",argv[1]);config.port=(uint16_t)atoi(argv[2]);
    snprintf(config.serverName,sizeof(config.serverName),"%s",argv[3]);snprintf(config.caPath,sizeof(config.caPath),"%s",argv[4]);
    config.capacity=40;config.cosmetics=1;OnlineLink_Init(build);CtrCosmetics_Frame();puts("READY");
    if(argc==7)config.insecureLoopback=(uint8_t)atoi(argv[6]);
    char line[256];
    while(fgets(line,sizeof(line),stdin)){
        CtrCosmetics_Frame();
        if(!strncmp(line,"create",6)||!strncmp(line,"join ",5)){
            config.action=line[0]=='j';memset(config.code,0,sizeof(config.code));
            if(config.action){if(sscanf(line+5,"%8s",config.code)!=1){puts("BAD");continue;}}
            if(!OnlineLink_Configure(&config)){puts("CONFIG");continue;}
            CtrCosmetics_Prepare(&config);OnlineLink_StartSession(7);puts("OK");
        }else if(!strncmp(line,"state",5)){
            char code[9];OnlineLink_GetRoomCode(code);
            printf("STATE %u %u %u %u %u %u %s\n",CtrCosmetics_Status(),CtrCosmetics_Equipped(),
                (unsigned)CtrCosmetics_Owned(),(unsigned)CtrCosmetics_Generation(),OnlineLink_GetSession(),
                OnlineLink_CosmeticsCapabilities(),code[0]?code:"-");
        }else if(!strncmp(line,"authprobe",9)){
            uint8_t id[16],secret[32];memset(id,0x55,sizeof(id));memset(secret,0x55,sizeof(secret));
            printf("AUTH %u\n",OnlineLink_CosmeticsAuthenticate(0,id,secret));
        }else if(!strncmp(line,"equip ",6))printf("EQUIP %u %u\n",CtrCosmetics_Equip((uint8_t)atoi(line+6)),CtrCosmetics_Equipped());
        else if(!strncmp(line,"preview ",8)){CtrCosmetics_Preview((uint8_t)atoi(line+8));printf("DISPLAY %u\n",CtrCosmetics_DisplayPalette());}
        else if(!strncmp(line,"clear",5)){CtrCosmetics_ClearPreview();printf("DISPLAY %u\n",CtrCosmetics_DisplayPalette());}
        else if(!strncmp(line,"presence ",9)){
            unsigned sequence=(unsigned)strtoul(line+9,NULL,10);uint8_t data[20]={0};
            data[0]=sequence>>24;data[1]=sequence>>16;data[2]=sequence>>8;data[3]=sequence;
            data[5]=1;data[7]=1;data[10]=10;data[14]=10;data[18]=1;printf("PRESENCE %d\n",OnlineLink_SetPresence(data));
        }else if(!strncmp(line,"peers",5)){
            struct OnlinePresencePeer peers[40];int n=OnlineLink_GetPresence(peers,40);printf("PEERS %d",n);
            for(int i=0;i<n;i++)printf(" %u:%u",peers[i].id,peers[i].palette);
            puts("");
        }else if(!strncmp(line,"leave",5)){OnlineLink_LeaveSession();puts("OK");}
        else if(!strncmp(line,"quit",4)){OnlineLink_Shutdown();puts("BYE");return 0;}
        else puts("BAD");
    }
    OnlineLink_Shutdown();return 0;
}
