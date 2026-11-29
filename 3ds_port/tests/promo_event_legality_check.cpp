#include <cstdio>
#include <cstdint>
#include "core/pokemon/pk3.h"
#include "core/legality/legality.h"
int main(int argc, char** argv) {
  if (argc != 2) return 2; FILE *f = fopen(argv[1], "rb"); if (!f) return 2;
  int index=0, failures=0; uint8_t raw[100];
  while(fread(raw,1,sizeof(raw),f)==sizeof(raw)) {
    pktool::pokemon::pk3::decrypt(raw);
    auto p=pktool::pokemon::pk3::toPokemon(raw,sizeof(raw));
    auto r=pktool::legality::checkGen3(p); bool event=false;
    for(auto &finding:r.findings) if(finding.severity==pktool::legality::Severity::Valid && finding.text.find("Event: ")!=std::string::npos)event=true;
    if(!r.legal() || !event) {failures++; std::printf("FAIL %d species=%u ot=%s lang=%d: ",index,p.species,p.trainer.name.c_str(),p.language);
      for(auto &finding:r.findings) if(finding.severity==pktool::legality::Severity::Invalid) std::printf("[%s]",finding.text.c_str());
      if(!event) std::printf("[no event match]"); std::puts("");}
    else std::printf("PASS %d species=%u OT=%s\n",index,p.species,p.trainer.name.c_str());
    index++;
  } fclose(f); std::printf("RESULT %d checked, %d failed\n",index,failures); return failures || index!=45;
}
