from pathlib import Path
import subprocess
root=Path(__file__).resolve().parents[2]
s=(root/'3ds_port/src/3ds_game_full.c').read_text()
code=s.split('static u16 PortPromoPendingVar(unsigned index)',1)[1].split('static void PortMysteryGiftTick(void)',1)[0]
code='static u16 PortPromoPendingVar(unsigned index)'+code
prefix=r'''
#include <stdint.h>
#include <assert.h>
#include <string.h>
#include <stdio.h>
typedef uint8_t u8; typedef uint8_t bool8; typedef uint16_t u16; typedef uint32_t u32;
#define FLAG_UNUSED_0x033 0x33
#define VAR_UNUSED_0x4083 0x4083
#define VAR_UNUSED_0x408B 0x408B
#define VAR_UNUSED_0x409D 0x409D
#define VAR_UNUSED_0x4091 0x4091
#define VAR_UNUSED_0x409B 0x409B
#include "constants/items.h"
#include "port_event_promos.h"
#define TRUE 1
#define FALSE 0
#define MALE 0
#define PARTY_SIZE 6
#define USE_RANDOM_IVS 32
#define OT_ID_PRESET 1
#define FLAG_SYS_POKEMON_GET 1000
#define FLAG_SET_SEEN 1
#define FLAG_SET_CAUGHT 2
#define VERSION_RUBY 2
#define LANGUAGE_JAPANESE 1
#define LANGUAGE_ENGLISH 2
#define MON_DATA_HELD_ITEM 7
#define MON_DATA_HP_IV 30
#define MON_DATA_LANGUAGE 8
#define MON_DATA_MET_GAME 9
#define MON_DATA_NATIONAL_RIBBON 10
#define MON_DATA_NICKNAME 11
#define MON_DATA_SPECIES 1
#define MON_DATA_OT_NAME 2
#define MON_DATA_OT_GENDER 3
#define MON_DATA_MET_LOCATION 4
#define MON_DATA_MET_LEVEL 5
#define MON_DATA_MODERN_FATEFUL_ENCOUNTER 6
struct Pokemon { u16 species, moves[4]; u8 level, ot[8], iv[6], nick[10], lang, game, ribbon, gender, fateful; u16 held; u32 otid, pid; };
struct Pokemon gPlayerParty[6]; u8 gPlayerPartyCount;
static u16 vars[65536]; static u8 flags[2048];
static u16 VarGet(u16 n){return vars[n];} static void VarSet(u16 n,u16 v){vars[n]=v;}
static int FlagGet(u16 n){return flags[n];} static void FlagSet(u16 n){flags[n]=1;}
static u32 GetMonData(struct Pokemon *m,int f){(void)f;return m->species;}
static void CreateMon(struct Pokemon *m,u16 species,u8 level,u8 iv,u8 fixed,u32 person,u8 mode,u32 ot){(void)iv;(void)fixed;(void)person;(void)mode;memset(m,0,sizeof(*m));m->species=species;m->level=level;m->otid=ot;m->pid=person;}
static void SetMonData(struct Pokemon *m,int f,const void *p){if(f==MON_DATA_OT_NAME)memcpy(m->ot,p,8);if(f==MON_DATA_HELD_ITEM)memcpy(&m->held,p,2);
 if(f>=MON_DATA_HP_IV && f<MON_DATA_HP_IV+6)m->iv[f-MON_DATA_HP_IV]=*(const u8*)p;
 if(f==MON_DATA_NICKNAME)memcpy(m->nick,p,10);
 if(f==MON_DATA_LANGUAGE)m->lang=*(const u8*)p;
 if(f==MON_DATA_MET_GAME)m->game=*(const u8*)p;
 if(f==MON_DATA_NATIONAL_RIBBON)m->ribbon=*(const u8*)p;
 if(f==MON_DATA_OT_GENDER)m->gender=*(const u8*)p;
 if(f==MON_DATA_MODERN_FATEFUL_ENCOUNTER)m->fateful=*(const u8*)p;}
static void SetMonMoveSlot(struct Pokemon *m,u16 move,u8 slot){m->moves[slot]=move;}
static u16 Random(void){static u16 n=1234;return n++;}
static void CalculateMonStats(struct Pokemon *m){(void)m;}
static u8 CalculatePlayerPartyCount(void){u8 i=0;while(i<6&&gPlayerParty[i].species)i++;return i;}
static u16 SpeciesToNationalPokedexNum(u16 s){return s;}
static void GetSetPokedexFlag(u16 a,int b){(void)a;(void)b;}
'''
suffix=r'''
int main(void){
 unsigned i; vars[VAR_UNUSED_0x4083]=1; vars[VAR_UNUSED_0x408B]=1u<<7;
 for(i=0;i<6;i++)gPlayerParty[i].species=1;
 assert(Port_HasPromoGift()); assert(!Port_DeliverPromoGift());
 assert(vars[VAR_UNUSED_0x4083]==1 && !flags[0x33]);
 gPlayerParty[5].species=0; assert(Port_DeliverPromoGift());
 assert(gPlayerParty[5].species==SPECIES_CELEBI && gPlayerParty[5].moves[0]==MOVE_ANCIENT_POWER);
 assert(gPlayerParty[5].level==70 && gPlayerParty[5].otid==10);
 assert(flags[0x33] && !vars[VAR_UNUSED_0x4083] && Port_HasPromoGift());
 gPlayerParty[5].species=0; assert(Port_DeliverPromoGift());
 assert(gPlayerParty[5].species==SPECIES_METANG && gPlayerParty[5].level==30 && gPlayerParty[5].otid==2005);
 assert(flags[0x4A] && !Port_HasPromoGift());
 vars[VAR_UNUSED_0x408B]=(1u<<5)|(1u<<6); gPlayerParty[5].species=0;
 assert(Port_DeliverPromoGift());
 assert(gPlayerParty[5].species==SPECIES_MEW && gPlayerParty[5].level==10 && gPlayerParty[5].otid==6930 && gPlayerParty[5].moves[0]==MOVE_POUND);
 assert(flags[0x48] && Port_HasPromoGift()); gPlayerParty[5].species=0;
 assert(Port_DeliverPromoGift());
 assert(gPlayerParty[5].species==SPECIES_DEOXYS && gPlayerParty[5].level==70 && gPlayerParty[5].otid==10 && gPlayerParty[5].moves[2]==MOVE_PSYCHO_BOOST);
 assert(flags[0x49] && !Port_HasPromoGift());
 vars[VAR_UNUSED_0x408B]=1u<<8; gPlayerParty[5].species=0;
 assert(Port_DeliverPromoGift());
 assert(gPlayerParty[5].species==SPECIES_MEW && gPlayerParty[5].level==10 && gPlayerParty[5].otid==20078);
 assert(flags[0x4B] && !flags[0x4C] && !Port_HasPromoGift());
 assert(PORT_PROMO_COUNT == 45 && !PORT_PROMO_IS_SELECTION(29));
 for(i=0;i<PORT_PROMO_COUNT;i++) assert(PORT_PROMO_INDEX(PORT_PROMO_SELECTION(i)) == i);
 vars[VAR_UNUSED_0x408B]=1u<<9; vars[VAR_UNUSED_0x409D]=1u<<4; gPlayerParty[5].species=0;
 assert(Port_DeliverPromoGift());
 assert(gPlayerParty[5].species==SPECIES_CHARIZARD && gPlayerParty[5].otid==6227 && gPlayerParty[5].level==70);
 assert(vars[VAR_UNUSED_0x4091] & 1u); assert(!flags[0x4C] && Port_HasPromoGift());
 gPlayerParty[5].species=0; assert(Port_DeliverPromoGift());
 assert(gPlayerParty[5].species==SPECIES_CELEBI && gPlayerParty[5].otid==60720 && gPlayerParty[5].moves[0]==MOVE_LEECH_SEED);
 assert(vars[VAR_UNUSED_0x4091] & (1u<<11)); assert(!Port_HasPromoGift());
 vars[VAR_UNUSED_0x409D]=1u<<12; gPlayerParty[5].species=0; assert(Port_DeliverPromoGift());
 assert(gPlayerParty[5].species==SPECIES_PIKACHU && gPlayerParty[5].otid==50701 && gPlayerParty[5].held==ITEM_LIGHT_BALL && gPlayerParty[5].moves[3]==MOVE_FLY);
 assert(vars[VAR_UNUSED_0x409B] & (1u<<3)); assert(!Port_HasPromoGift());
 /* Every new record round-trips through its own queue and claim bit. */
 memset(vars, 0, sizeof(vars)); memset(flags, 0, sizeof(flags));
 for (i=25; i<PORT_PROMO_COUNT; i++) {
   u16 var=PORT_PROMO_PENDING_VAR(i); vars[var] |= (1u<<(i%16));
   gPlayerParty[5].species=0; assert(Port_HasPromoGift()); assert(Port_DeliverPromoGift());
   assert(gPlayerParty[5].species==sPortPromoGifts[i].species);
   assert(!Port_HasPromoGift() && PortPromoClaimed(i) && !flags[0x4C]);
 }
 for (i=25; i<PORT_PROMO_COUNT; i++) assert(PortPromoClaimed(i));
 /* Export exact fields produced by the runtime path for an external checker. */
 FILE *out=fopen("/tmp/emerald_event_fields.bin", "wb"); assert(out);
 memset(vars,0,sizeof(vars)); memset(flags,0,sizeof(flags));
 for(i=0;i<PORT_PROMO_COUNT;i++) {u16 var=PORT_PROMO_PENDING_VAR(i);vars[var]|=1u<<(i%16);
   gPlayerParty[5].species=0; assert(Port_DeliverPromoGift());
   assert(fwrite(&gPlayerParty[5],sizeof(gPlayerParty[5]),1,out)==1);
 }
 fclose(out);
 puts("PASS promo full party, queued order, claim state and event data");
}
'''
p=Path('/tmp/port_promo_harness.c');p.write_text(prefix+code+suffix)
subprocess.run(['cc','-std=c99','-Wall','-Wextra','-I',str(root/'3ds_port/include'),'-I',str(root/'build/production/include'),str(p),'-o','/tmp/port_promo_harness'],check=True)
subprocess.run(['/tmp/port_promo_harness'],check=True)
