import pandas as pd, numpy as np, json
a=pd.read_csv('/mnt/user-data/uploads/Symes/InsectSet459 Test/raw/InsectSet459_Train_Val_Test_Annotation.csv')
rng=np.random.default_rng(20261205)
ID_SP=["Tettigonia viridissima","Tettigonia cantans","Pterophylla camellifolia","Roeseliana roeselii","Phaneroptera falcata",
"Neoconocephalus ensiger","Microcentrum rhombifolium","Conocephalus fuscus","Gryllus campestris","Gryllus bimaculatus",
"Oecanthus pellucens","Oecanthus fultoni","Acheta domesticus","Allonemobius fasciatus","Nemobius sylvestris",
"Gryllotalpa gryllotalpa","Chorthippus biguttulus","Chorthippus brunneus","Pseudochorthippus parallelus","Stenobothrus lineatus",
"Cicada orni","Cicada barbara","Magicicada cassini","Magicicada septendecim","Neotibicen pruinosus","Neotibicen tibicen",
"Yoyetta celis","Psaltoda plaga","Cyclochila australasiae","Meimuna opalifera","Graptopsaltria nigrofuscata","Cryptotympana atrata"]
TEMP_SP=["Tettigonia viridissima","Gryllus campestris","Pseudochorthippus parallelus","Platycleis albopunctata","Oecanthus pellucens","Leptophyes punctatissima"]
a['sp']=a.species_name.str.replace('_',' ')
rows=[]
for s in ID_SP:
    d=a[(a.sp==s)&(a.subset=='Train')]
    d=d[~d.contributor.duplicated()] if d.contributor.nunique()>=3 else d   # different recordists where possible
    pick=d.sample(min(3,len(d)),random_state=1)
    for _,r in pick.iterrows(): rows.append(dict(task='id',sp=s,file=r.file_name,temp=r.temperature,contributor=r.contributor,obs=r.observation))
for s in TEMP_SP:
    d=a[(a.sp==s)&(a.subset=='Train')&a.temperature.notna()].copy()
    d['q']=pd.qcut(d.temperature.rank(method='first'),8,labels=False)
    pick=d.groupby('q').apply(lambda g:g.sample(1,random_state=2)).reset_index(drop=True)
    for _,r in pick.iterrows(): rows.append(dict(task='temp',sp=s,file=r.file_name,temp=r.temperature,contributor=r.contributor,obs=r.observation))
sel=pd.DataFrame(rows).drop_duplicates('file')
sel.to_csv('iss_selection.csv',index=False)
print(sel.task.value_counts()); print(sel.groupby('sp').size().min())
base='C:\\Users\\Sarvesh\\Symes\\InsectSet459 Test\\pool\\'
paths=[base+r.sp+'\\'+r.file for _,r in sel.iterrows()]
json.dump(paths,open('iss_paths.json','w'))
print(len(paths))
