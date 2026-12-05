"""Taxonomy + biogeographic realm for every species used in Track B.
Family is assigned from genus (Orthoptera Species File classification; Nemobiinae/Trigonidiinae in Trigonidiidae,
with 'Gryllidae' accepted as the older placement). Realm is assigned at species level from the species' native range.
conf = 'checked' for well-established placements, 'verify' where a specialist should confirm."""
import pandas as pd
FAM = {}
for g in ("Acrometopa Aglaothorax Albarracinia Amblycorypha Anabrus Ancistrura Anelytra Antaxius Baetica Barbitistes Bicolorana "
          "Bradyporus Broughtonia Caedicia Callicrania Calliphona Canariola Conocephalus Ctenodecticus Cyrtaspis Decticus Ducetia "
          "Ephippiger Ephippigerida Eugaster Eupholidoptera Gampsocleis Hexacentrus Incertana Isophya Lea Leptophyes Lluciapomaresius "
          "Mecopoda Metaplastes Metrioptera Microcentrum Modestana Neocallicrania Neoconocephalus Odontura Orchelimum Pachytrachis "
          "Paracyrtophyllus Parasteropleurus Parnassiana Phaneroptera Pholidoptera Phyllomimus Platycleis Platystolus Poecilimon "
          "Polysarcus Psorodonotus Pterolepis Pterophylla Pycnogaster Rhacocleis Roeseliana Ruspolia Saga Scudderia Sepiana Sorapagus "
          "Steropleurus Synephippius Tessellana Tettigonia Thyreonotus Tylopsis Uromenus Yersinella Zeuneriana").split():
    FAM[g] = ("Tettigoniidae", "", "checked")
for g in "Acheta Eugryllodes Eumodicogryllus Gryllodes Gryllodinus Gryllus Hapithus Loxoblemmus Melanogryllus Meloimorpha Miogryllus Neoxabea Oecanthus Svercus Teleogryllus Truljalia Velarifictorus Xenogryllus".split():
    FAM[g] = ("Gryllidae", "", "checked")
for g in "Allonemobius Anaxipha Cyrtoxipha Dianemobius Eunemobius Nemobius Phyllopalpus Polionemobius Pteronemobius Natula".split():
    FAM[g] = ("Trigonidiidae", "Gryllidae", "checked")
FAM["Ornebius"] = ("Mogoplistidae", "Gryllidae", "checked")
for g in ("Gryllotalpa", "Neocurtilla"): FAM[g] = ("Gryllotalpidae", "", "checked")
FAM["Cyphoderris"] = ("Prophalangopsidae", "", "checked")
for g in "Arcyptera Chorthippus Chrysochraon Dociostaurus Euchorthippus Euthystira Gomphocerippus Gomphocerus Myrmeleotettix Omocestus Pseudochorthippus Psophus Stauroderus Stenobothrus Stethophyma Trimerotropis".split():
    FAM[g] = ("Acrididae", "", "checked")
for g in "Helicocercus Liara Zvenella Pseudosubria Vichetia".split():
    FAM[g] = ("", "", "verify")

REALM = {  # species used in Track B -> realm
 "Western Palearctic": "Tettigonia viridissima;Tettigonia cantans;Roeseliana roeselii;Phaneroptera falcata;Conocephalus fuscus;Gryllus campestris;"
    "Oecanthus pellucens;Nemobius sylvestris;Gryllotalpa gryllotalpa;Chorthippus biguttulus;Chorthippus brunneus;Pseudochorthippus parallelus;"
    "Stenobothrus lineatus;Cicada orni;Cicada barbara;Platycleis albopunctata;Leptophyes punctatissima",
 "Nearctic": "Pterophylla camellifolia;Neoconocephalus ensiger;Microcentrum rhombifolium;Oecanthus fultoni;Allonemobius fasciatus;"
    "Magicicada cassini;Magicicada septendecim;Neotibicen pruinosus;Neotibicen tibicen",
 "Australasian": "Yoyetta celis;Psaltoda plaga;Cyclochila australasiae",
 "East Asian": "Meimuna opalifera;Graptopsaltria nigrofuscata;Cryptotympana atrata",
 "Neotropical": "Waxy;Phylloptera quinquemaculata;Anaulacomera spatulata;Anaulacomera wallace;Anaulacomera goat;Steirodon stalii;"
    "Copiphora brevirostris;Hyperphrona irregularis;Balboana tibialis;Agraecia festae",
}
NO_REALM = {"Acheta domesticus": "cosmopolitan (commensal)", "Gryllus bimaculatus": "Afrotropical + Mediterranean + S Asia; spans realms"}

inv = pd.read_csv('../InsectSet459 Test/logs/inventory.csv')
grp = inv.drop_duplicates('species').set_index('species').group.to_dict()
rows = []
realm_of = {s: r for r, ss in REALM.items() for s in ss.split(';')}
for sp in sorted(set(realm_of) | set(NO_REALM) | set(grp)):
    pan = realm_of.get(sp) == "Neotropical"
    genus = sp.split()[0]
    if pan:
        order, fam, fam_alt, conf = "Orthoptera", "Tettigoniidae", "", "checked"
        if sp == "Waxy": genus = ""          # informal lab name, genus unknown
    elif grp.get(sp) == "Cicadidae":
        order, fam, fam_alt, conf = "Hemiptera", "Cicadidae", "", "checked"
    else:
        order = "Orthoptera"; fam, fam_alt, conf = FAM.get(genus, ("", "", "verify"))
    rows.append(dict(species=sp, dataset="Panama (held-out)" if pan else "InsectSet459 (public)", order=order, family=fam,
                     family_alt=fam_alt, genus=genus, taxonomy_conf=conf, realm=realm_of.get(sp, ""),
                     realm_note=NO_REALM.get(sp, "")))
t = pd.DataFrame(rows)
t.to_csv('trackb_v0/taxonomy.csv', index=False)
print(len(t), t.taxonomy_conf.value_counts().to_dict(), (t.realm != '').sum(), 'with realm')
print(t[t.taxonomy_conf == 'verify'][['species', 'order']].to_string())
