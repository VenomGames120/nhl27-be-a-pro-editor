"""Be a Pro career model and transactional save operations."""
import os,struct,json,datetime,shutil,re,hashlib,uuid
from pathlib import Path
import slot as e
from league import League
HOME=Path(__file__).resolve().parent
CID=0x799da33
DB=0x423a2dac
SET=0x5858b61e
def check(ok,msg):
 if not ok:raise ValueError(msg)
def plain(path):
 for p in (path,*path.parents):
  check(not p.is_symlink() and not p.is_junction(),'Choose the actual folder instead of a shortcut or link.')
def snapshot(d):
 plain(d)
 out={}
 for f in d.rglob('*'):
  check(not f.is_symlink() and not f.is_junction(),'Linked save files are unsupported.')
  if f.is_file():out[f.relative_to(d).as_posix()]=hashlib.sha256(f.read_bytes()).hexdigest()
 return out
def decode(path):
 f,o=e.read_slot(path)
 return f,o,e.Career(f[path.name])
def code(v):
 return next((k for k,cut in enumerate((95,90,85,80,70,65,55,45,40,35,30,25)) if 100*v>=cut),12)
def config(n):return json.loads((HOME/(n+'.json')).read_text(encoding='utf8'))
settings={int(k):v for k,v in config('settings').items()}
faces={int(k):v for k,v in config('faces').items()}
def meta(f):return json.loads(f['__SaveLoadMetaData'][16:])
def label(q):return 'Be A Pro '+str(int(q.name[6:])+1)
def scan(root):
 slots=[];skip=[]
 for q in root.glob('BeAPro*'):
  if not re.fullmatch('BeAPro[0-9]+',q.name):continue
  try:
   plain(q)
   files,_,sign=e.read_snapshot(q)
   m=meta(files)
   if m['IsBackup'] is not False:continue
   day=datetime.datetime.strptime(str(m['SeasonYear']),'%Y%m%d')
   slots.append(dict(id=q.name,revision=sign[2].hex()+sign[3].hex(),label=label(q),date=day.strftime('%b %d, %Y'),day=m['SeasonYear'],stamp=(q/'DATA').stat().st_mtime,name=m['PlayerFirstName']+' '+m['PlayerLastName'],team=m['TeamFullName'],pos=m['PositionString']))
  except Exception:skip.append(q.name)
 return dict(path=str(root),slots=sorted(slots,key=lambda a:(a['day'],a['stamp']),reverse=True),skip=skip)
def table(db,n):
 t=db.Table(n);fields={h.Name:h for h in t.Fields}
 return t,fields,lambda i,k:db.Get(t,i,fields[k])
def parse(c):
 return League(bytes(c.get(DB)))
def num(b,j):return struct.unpack_from('<I',b,j)[0]
def title(n):
 words={'CPU':'CPU','AI':'AI','SIM':'Simulation','ASST':'Assistant','XP':'XP','BAP':'Be a Pro',
        'AUTOGOALIECOVERS':'Automatic Goalie Covers','AUTOGOALIESWEEPS':'Automatic Goalie Sweeps',
        'FREQ':'Frequency','LINECHANGES':'Line Changes','MAX':'Maximum'}
 n=n.replace('FACE_OFFS','FACEOFFS').replace('ONE_TIMER','ONE-TIMER')
 return ' '.join(words.get(w,w.title()) for w in n.split('_'))
def backupdir(q):
 p=q.parent.parent/'Editor Backups'/'NHL 27 Be a Pro Editor'/q.parent.name/q.name
 plain(p)
 return p
class Career:
 def __init__(self,q):
  self.q=q;self.guard=snapshot(q)
  self.f,self.o,self.c=decode(q);c=self.c;m=self.m=meta(self.f)
  check(snapshot(q)==self.guard and m['IsBackup'] is False and (q/'NAME').read_bytes()==q.name.encode(),'Save changed or unavailable.')
  p=self.p=c.get(c.PLAYERS_ID);self.b=c.get(c.BAP_ID);self.me=num(self.b,0)
  I=self.I=[];k=73
  check(0<=self.me<num(p,4)<=len(p)//896,'Unsupported player table.')
  for _ in range(num(p,4)):
   I.append(k);k+=896 if p[k+363]==4 else 964
  check(k-65==num(p,0)+4 and self.name(self.me)==m['PlayerFirstName']+' '+m['PlayerLastName'] and (p[I[self.me]+363]==4)==(m['PositionString']=='G'),'Player identity mismatch.')
  self.db=parse(c);self.fields={};self.writers={};self.loaded=set();self.checks=[]
  self.teams={};self.rows={};self.lines={};self.people=[]
  self.league();self.player(self.me);self.game();self.draft();self.life()
 def name(self,r):
  k=self.I[r];return ' '.join(self.p[j:j+25].split(b'\0')[0].decode('latin1') for j in [k-25,k]).strip()
 def field(self,key,group,label,value,domain,write,who='',note=''):
  if isinstance(domain,dict):domain={str(k):v for k,v in domain.items()};value=str(value)
  self.fields[key]=dict(g=group,l=label,v=value,d=domain,w=who,n=note)
  self.writers[key]=write
 def dbset(self,tn,i,a,v):
  t,z,get=table(self.db,tn)
  self.db.Set(t,i,z[a],int(v));self.checks.append((tn,i,a,v))
 def league(self):
  tm,_,gt=table(self.db,'leagueteams');st,fs,gs=table(self.db,'leagueteamstrategies')
  rt,z,gr=table(self.db,'leaguerostertable');self.gr=gr
  for i in range(32):
   if self.db.IsInvalid(tm,i) or self.db.IsInvalid(st,i) or gt(i,'league')!=0 or gs(i,'index')!=i:continue
   team=self.teams[i]=str(gt(i,'abbrname'))
   check(re.fullmatch('[A-Z0-9]{2,5}',team) and list(self.teams.values()).count(team)==1,'Unsupported club abbreviation.')
   for side,count,attrs in [('forward',4,{1:'Carry → dump',3:'Cycle → shoot',4:'Energy preference'}),('defense',3,{1:'Hold → pinch',2:'Cycle → shoot'})]:
    for line in range(1,count+1):
     for col,desc in attrs.items():
      a=f'{side}{line}_bias{col}';v=gs(i,a)
      if 0<=v<=10:self.field(f't{i}.{a}','Tactics',side.title()+' '+str(line)+' / '+desc,v,[0,10],lambda v,i=i,a=a:self.dbset('leagueteamstrategies',i,a,v),team)
   a='trap_forecheck_bias';v=gs(i,a)
   if 0<=v<=6:self.field(f't{i}.{a}','Tactics','Trap → forecheck',v,[0,6],lambda v,i=i,a=a:self.dbset('leagueteamstrategies',i,a,v),team)
  rows={}
  for j in range(rt.Records):
   if self.db.IsInvalid(rt,j):continue
   team=gr(j,'team')
   if team not in self.teams or not gr(j,'rosterstatus'):continue
   r=gr(j,'playerindex')
   if 0<=r<len(self.I) and self.p[self.I[r]+217]==team:rows.setdefault(r,[]).append(j)
  self.world=None
  tid=self.p[self.I[self.me]+217]
  if tid<tm.Records and gt(tid,'teamid') in range(341,351) and gt(tid,'abbrname')==self.m['TeamFullName']:
   key=gt(tid,'teamid')
   self.world=key
  self.rows={r:js[0] for r,js in rows.items() if len(js)==1}
  self.boards={}
  keys=[k for k in z if re.fullmatch('l[1-4](c|lw|rw|ld|rd)|g[12]|pp_[12](lw|rw|c|ld|rd)|pk4_[1-3](lw|c|rw|ld|rd)|s[1-5]',k)]
  self.junior=None
  line_rows={abbr:{} for abbr in self.teams.values()}
  for r,j in self.rows.items():line_rows[self.teams[gr(j,'team')]][r]=j
  if tid<tm.Records and gt(tid,'league') in (11,12,13,24):
   # Tournament rosters may share players and team IDs with other competitions.
   # Use only this roster's exact team index, including players registered elsewhere.
   active=[j for j in range(rt.Records) if not self.db.IsInvalid(rt,j) and gr(j,'team')==tid and gr(j,'rosterstatus')==1]
   members={gr(j,'playerindex'):j for j in active}
   names={gt(tid,key) for key in ('teamname','nickname','abbrname','cityname')}
   if self.me in members and len(members)==len(active) and self.m['TeamFullName'] in names and all(0<=r<len(self.I) and self.name(r) for r in members):
    self.junior=self.m['TeamFullName']+' / Juniors'
    line_rows[self.junior]=members
  def unit(a):
   if a.startswith(('pp_','pk4_')):return a.split('_')[0]
   return a[0] if a[0] in 'gs' else 'D' if a.endswith('d') else 'F'
  for team,members in line_rows.items():
   ls=self.lines.setdefault(team,{})
   ti=gr(next(iter(members.values())),'team') if members else None
   cards={r:dict(name=self.name(r),number=gr(j,'jersey'),ovr=self.p[self.I[r]+386],rank=gr(j,'captain')) for r,j in members.items()}
   self.boards[team]=dict(cards=cards,slots={},club=gt(ti,'teamname') if ti!=None else team)
   roster={r:self.name(r)+(' (You)' if r==self.me else '') for r in members if self.p[self.I[r]+363]!=4}
   for rank,role in [(1,'Captain'),(2,'Alternate')]:
    holders=[r for r in roster if cards[r]['rank']==rank]
    if len(holders)>(1 if rank==1 else 3):continue
    for r in holders:
     dom={a:n+({1:' / C',2:' / A'}.get(cards[a]['rank'],'')) for a,n in roster.items() if a==r or cards[a]['rank'] in (0,3-rank)}
     self.field(f'letter{ti}.{r}','Lines',role+' / '+roster[r],r,dom,lambda x,r=r,rank=rank,m=members:self.letter(r,int(x),rank,m),team,'Transfer letter')
   for r,j in members.items():
    for a in keys:
     if gr(j,a)==1:ls.setdefault(a,[]).append(r)
   def desc(r,b):
    return self.name(r)+(' (You)' if r==self.me else '')+' / '+b.upper()
   for a,rr in ls.items():
    if len(rr)!=1:continue
    domain={b:desc(zr[0],b) for b,zr in ls.items() if len(zr)==1 and unit(a)==unit(b) and (a==b or (not gr(members[rr[0]],b) and not gr(members[zr[0]],a)))}
    prefix='lJ'+str(tid) if team==self.junior else 'l'+team
    self.boards[team]['slots'][a]=[rr[0],prefix+'.'+a]
    if len(domain)>1:self.field(prefix+'.'+a,'Lines',a.upper()+' / '+self.name(rr[0])+(' (You)' if rr[0]==self.me else ''),a,domain,lambda v,a=a,ls=ls,m=members:self.swap(a,v,ls,m),team,'Swap assignments')
  for r,k in enumerate(self.I):
   if not self.name(r) or not 1<=self.p[k+386]<=99:continue
   self.people.append([r,self.name(r),self.teams.get(self.p[k+217],'Reserve / other'),self.p[k+386]])
 def letter(self,r,x,rank,members):
  j,h=members[r],members[x]
  prior=self.gr(h,'captain')
  check(self.gr(j,'captain')==rank and prior in (0,3-rank) and self.gr(j,'team')==self.gr(h,'team') and not any(t=='leaguerostertable' and a=='captain' and i in (j,h) for t,i,a,v in self.checks),'Use each player only once when transferring letters.')
  self.dbset('leaguerostertable',j,'captain',prior)
  self.dbset('leaguerostertable',h,'captain',rank)
 def swap(self,a,v,ls,members):
  for x,y in [(a,v),(v,a)]:
   j=members[ls[x][0]]
   check(self.gr(j,x)==1 and self.gr(j,y)==0,'Overlapping line swap. Use separate pairs.')
   self.dbset('leaguerostertable',j,x,0);self.dbset('leaguerostertable',j,y,1)
 def life(self):
  p=self.p;k=self.I[self.me]
  sig=bytes.fromhex('640000000000100d')
  j=p.find(sig,num(p,0)+8)+8
  if j>7 and j+2800<=len(p) and p.find(sig,j)<0 and num(p,j+24)==0xffffffff and num(p,j+2796)==300:
   self.rel_start=j
   day=(datetime.datetime.strptime(str(self.m['SeasonYear']),'%Y%m%d').date()-datetime.date(1900,1,1)).days
   # Each list runs from the least significant field fragment to the most significant.
   def read(parts):
    val=0
    for i,b,n in reversed(parts):val=(val<<n)|((num(p,j+4*i)>>b)&((1<<n)-1))
    return val
   def put(parts,x):
    for i,b,n in parts:
     a=j+4*i;mask=((1<<n)-1)<<b
     struct.pack_into('<I',p,a,(num(p,a)&~mask)|((x<<b)&mask));x>>=n
   for name,current,event,stamp in [
    ('Teammate',[(1,19,13),(0,0,2)],[(3,23,9),(2,0,6)],[(5,24,8),(3,0,8)]),
    ('Management',[(0,2,15)],[(2,6,15)],[(4,8,8),(4,0,8)]),
    ('Brand',[(0,17,15)],[(2,21,11),(1,0,4)],[(4,24,8),(4,16,8)])]:
    value=read(current)
    if value<=20000 and read(event)<=20000 and 0<read(stamp)<=day<65536:
     def edit(x,a=current,b=event,c=stamp):
      put(a,x);put(b,x);put(c,day)
     self.field('rel'+name,'Relationships',('Teammates' if name=='Teammate' else name),value,[0,20000],edit,'My Pro','10,000 neutral / 20,000 Trusted')
  years=p[k+267];salary=struct.unpack_from('<H',p,k+95)[0]*5000
  self.contract='No supported NHL contract in this save.'
  if p[k+366] in self.teams and 1<=years<=8 and 500000<=salary<=20000000:
   self.contract=f'{self.teams[p[k+366]]} / {years} year'+('s' if years!=1 else '')+' remaining'
   self.field('salary','Contract','Annual salary ($)',salary,[500000,20000000,5000],lambda x:struct.pack_into('<H',p,k+95,x//5000),'My Pro','$5,000 increments')
   self.field('term','Contract','Seasons remaining',years,[1,8],lambda x:p.__setitem__(k+267,x),'My Pro','Includes this season')
  self.injured=[]
  for r,u in enumerate(self.I):
   t=self.teams.get(p[u+217]);left=p[u+289]
   if not t or not left or not self.name(r):continue
   start,end=struct.unpack_from('<HH',p,u+145)
   ok=r!=self.me and 0<start<end and left<=end-start==p[u+293] and 1<=p[u+295]<=4 and p[u+296] and not any(p[u+x] for x in (288,290,291))
   label=t+' / '+self.name(r)
   self.injured.append([label,left,bool(ok)])
   if ok:
    def heal(x,u=u):
     if x:
      struct.pack_into('<HH',p,u+145,0,0)
      for i in (289,292,293,295,296):p[u+i]=0
    self.field('heal'+str(r),'Injuries',label,0,{0:'Keep',1:'Clear injury'},heal,t,str(left)+' days left')
 def game(self):
  s=self.c.get(SET);last=-1
  for off in range(0,len(s)-7,8):
   i,v=struct.unpack_from('<Ii',s,off)
   if i==4294967295:break
   check(i>last,'Unsupported slider layout.');last=i
   if i not in settings:continue
   n,dom=settings[i]
   group='Game setup' if i<20 or i in [106,107,108,218,247,266,426,197,199,200,273,450,451] or n.startswith('SIM_') else 'Sliders'
   if isinstance(dom,dict):
    if str(v) not in dom or len(dom)<2:continue
   elif not dom[0]<=v<=dom[1] or dom[2]<1:continue
   self.field('s'+str(i),group,title(n),v,dom,lambda x,j=off+4:struct.pack_into('<i',s,j,x))
  for j,(key,v) in enumerate(e.kv_read(self.c)):
   if key in [235,242,99] and 0<=v<2**31:
    self.field('kv'+str(j),'Career',{235:'X-Factor points',242:'Energy',99:'Social followers'}[key],v,[0,12 if key==242 else 99999999],lambda x,j=j:e.kv_write(self.c,j,x))
  v=e.bap_trait_points(self.c)
  if v is not None:self.field('traits','Career','Trait points',v,[0,999],lambda x:struct.pack_into('<i',self.b,e.TRAIT_POINTS_OFF,x))
  if self.m['PositionString']=='G' and any(h['id']==CID for h in self.c.chunks):
   b=self.c.get(CID)
   if len(b)==192975 and b.startswith(b'CompleteFeedbackBlob'):
    for j,n in enumerate(['Saves','Positioning','Team play']):
     a=95508+3132*j;v=struct.unpack_from('<f',b,a+28)[0]
     if 0<=v<=1 and num(b,a+20)<=12:
      self.field('grade'+str(j),'Career',n+' grade (%)',round(v*100,1),[0,100,.1],lambda x,a=a:(struct.pack_into('<i',b,a+20,code(x/100)),struct.pack_into('<f',b,a+28,x/100)))
 def player(self,r):
  if r in self.loaded:return
  p=self.p;k=self.I[r];me=r==self.me;g=p[k+363]==4;pre=f'p{r}.'
  self.loaded.add(r)
  def add(a,group,l,v,d,w,n=''):self.field(pre+str(a),group,l,v,d,w,self.name(r),n)
  def byte(j,l,d,group='Bio',shift=0):
   v=p[k+j]+shift
   if isinstance(d,dict):d={**d};d.setdefault(v,'Current / '+str(v))
   elif not d[0]<=v<=d[1]:return
   add(j,group,l,v,d,lambda v:p.__setitem__(k+j,v-shift))
  byte(297,'Nationality',{0:'Canada',14:'United States',66:'Denmark',67:'Finland',69:'Sweden',76:'Russia',82:'Czechia',85:'Germany',95:'Slovakia',97:'Switzerland'})
  byte(285,'Handedness',{0:'Left',1:'Right'})
  byte(287,'Height',[60,84],'Bio',54);byte(377,'Weight',[140,300],'Bio',120)
  byte(244,'Birth year',[1940,datetime.datetime.strptime(str(self.m['SeasonYear']),'%Y%m%d').year-16],'Bio',1900)
  byte(242,'Birth month',[1,12],'Bio',1);byte(241,'Birth day',[1,31],'Bio',1)
  if not me:
   for j,label0 in [(-25,'First name'),(0,'Last name')]:
    val=p[k+j:k+j+25].split(b'\0')[0].decode('latin1')
    if val:add(j,'Bio',label0,val,'text',lambda x,j=j:p.__setitem__(slice(k+j,k+j+25),x.encode('latin1').ljust(25,b'\0')))
  if not g:
   pos={0:'Center',1:'Left wing',2:'Right wing',3:'Left defence',4:'Right defence'}
   group={i:n for i,n in pos.items() if (i<3)==(p[k+364]<3)}
   def position(x):
    p[k+364]=x;p[k+363]=min(3,x)
    if me:
     tag='__SaveLoadMetaData';old=self.f[tag];v=['C','LW','RW','LD','RD'][x]
     raw,n=re.subn(rb'("PositionString"\s*:\s*")[A-Z]+(")',lambda m:m[1]+v.encode()+m[2],old[16:])
     check(n==1 and len(raw)==len(old)-16,'Choose another position with the same metadata width.')
     self.f[tag]=old[:16]+raw
   if me:group={i:n for i,n in group.items() if len(['C','LW','RW','LD','RD'][i])==len(self.m['PositionString'])}
   if len(group)>1:add(364,'Bio','Primary position',p[k+364],group,position,'Keep the secondary position different')
   if me and r not in self.rows and p[k+364]<3:
    byte(414,'Playing style',{6:'Playmaker',7:'Sniper',8:'Power forward',9:'Two-way forward'})
   for j,label0 in [(707,'Stick'),(719,'Gloves'),(731,'Helmet'),(795,'Skates'),(715,'Face protection'),(711,'Ear guards'),(759,'Mouthguard'),(775,'Neck guard'),(807,'Skate guards'),(823,'Sock tuck'),(835,'Sock tape'),(855,'Blade tape'),(883,'Shaft tape')]:
    v=num(p,k+j);dom={}
    for a in self.rows:
     u=self.I[a]
     if p[u+363]!=4:
      option=num(p,u+j)
      if option<10000:dom.setdefault(option,str(option)+' / '+self.name(a))
    if j in (711,759):dom={0:'Off',1:'On'}
    dom.setdefault(v,'Current / '+str(v))
    if len(dom)>1:add(j,'Gear',label0,v,dom,lambda x,j=j:struct.pack_into('<I',p,k+j,x))

   byte(365,'Secondary position',{**pos,255:'None'})
  if r in self.rows and not g:
   j=self.rows[r];style=p[k+414]
   if style==self.gr(j,'playerstyle'):
    styles={v:'Like '+self.name(i) for i,h in self.rows.items() if p[self.I[i]+363]!=4 and (p[self.I[i]+364]<3)==(p[k+364]<3) and (v:=p[self.I[i]+414])==self.gr(h,'playerstyle')}
    for a,n in {6:'Playmaker',7:'Sniper',8:'Power forward',9:'Two-way forward'}.items():
     if a in styles:styles[a]=n
    add('style','Bio','Playing style',style,styles,lambda x,j=j:(p.__setitem__(k+414,x),self.dbset('leaguerostertable',j,'playerstyle',x)))
   if not me:
    models={bytes(p[self.I[i]+401:self.I[i]+405]).hex():'Like '+self.name(i) for i in self.rows if p[self.I[i]+363]!=4 and (p[self.I[i]+364]<3)==(p[k+364]<3)}
    here=bytes(p[k+401:k+405]).hex();models[here]='Current growth profile'
    add('growth','Bio','Potential profile',here,models,lambda x:p.__setitem__(slice(k+401,k+405),bytes.fromhex(x)),'Copies growth settings only')
  if not me and r in self.rows and p[k+366]==p[k+217]:
   pay=struct.unpack_from('<H',p,k+95)[0]*5000
   years=p[k+267]
   if 1<=years<=8 and 500000<=pay<=20000000:
    add('salary','Roster contract','Annual salary ($)',pay,[500000,20000000,5000],lambda x:struct.pack_into('<H',p,k+95,x//5000),'$5,000 increments')
    add('term','Roster contract','Seasons remaining',years,[1,8],lambda x:p.__setitem__(k+267,x),'Includes this season')
  if r in self.rows:
   row=self.rows[r];jer=self.gr(row,'jersey')
   def jersey(x,row=row):
    check(all(j==row or self.gr(j,'team')!=self.gr(row,'team') or self.gr(j,'jersey')!=x for j in self.rows.values()),'That number is already in use on this team.')
    p[k+308]=p[k+309]=x;self.dbset('leaguerostertable',row,'jersey',x)
   if 1<=jer<=99:add('jersey','Bio','Jersey number',jer,[1,99],jersey,'Check retired numbers in NHL')
  for a,l in [(280,'Brow colour'),(281,'Eyebrow shape'),(282,'Eye colour'),(284,'Hair colour'),(359,'Playoff growth rate'),(360,'Maximum beard'),(361,'Starting beard'),(362,'Beard style'),(370,'Skin tone')]:
   byte(a,l,{i:'Style '+str(i) for i in sorted({p[u+a] for u in self.I if p[u+a]<64})},'Look')
  hair=struct.unpack_from('<H',p,k+141)[0]
  hids=sorted({struct.unpack_from('<H',p,u+141)[0] for u in self.I})
  add('hair','Look','Hair model',hair,{i:'Style '+str(i) for i in hids if i<500 or i==hair},lambda x:struct.pack_into('<H',p,k+141,x))
  if me and p[k+286] in (0,1):
   # The player card stores a separate art index and a portrait flag.
   audio={'0':'Default commentary'}
   for donor,offset in enumerate(self.I):
    idx=struct.unpack_from('<H',p,offset+93)[0]
    if donor!=r and 0<idx<65535 and self.name(donor):audio.setdefault(str(idx),self.name(donor))
   now=struct.unpack_from('<H',p,k+93)[0]
   audio.setdefault(str(now),'Current commentary')
   add('audio','Commentary','Commentary audio ID (experimental)',now,audio,lambda x:struct.pack_into('<H',p,k+93,x),'In-game audio only')
   photos={'0':'Default player card'}
   for donor,offset in enumerate(self.I):
    art=struct.unpack_from('<H',p,offset+91)[0]
    if donor!=r and p[offset+286]==1 and 0<art<65535 and self.name(donor):
     photos.setdefault(str(art),self.name(donor))
   current=struct.unpack_from('<H',p,k+91)[0] if p[k+286] else 0
   if current!=65535 and p[k+286]==1:
    photos.setdefault(str(current),'Current photo')
    def portrait(x):
     struct.pack_into('<H',p,k+91,x);p[k+286]=1
    add('portrait','Portrait','Player card photo',current,photos,portrait,'Uses an existing in-game photo')
  head,tex=struct.unpack_from('<II',p,k+55)
  faceMap={**faces}
  if me:
   first=self.original(r)
   if first is not None:faceMap.setdefault(int(first),'Original created head')
  faceMap.setdefault(head,'Current head '+str(head))
  if head==tex:
   add('face','Face','Licensed head',head,faceMap,lambda x:struct.pack_into('<II',p,k+55,x,x))
  if g:
   for j,l in [(575,'Stick'),(579,'Blocker'),(651,'Mask'),(663,'Pads'),(767,'Catcher')]:
    v=num(p,k+j);ids={v:'Current / '+str(v)}
    for gear_index,u in enumerate(self.I):
     if p[u+363]==4 and p[u+217] in self.teams and num(p,u+j)<10000:ids.setdefault(num(p,u+j),str(num(p,u+j))+' / '+self.name(gear_index))
    add(j,'Gear',l,v,ids,lambda x,j=j:struct.pack_into('<I',p,k+j,x))
  offset=k+(547 if g else 679)
  xf=struct.unpack_from('<6i',p,offset)
  for j,v in enumerate(xf):
   dom={-1:'Empty',**{i:n for i,n in e.XF_NAMES.items() if (i>=26)==g}} if j<3 else {0:'None',**e.XF_TIER_NAMES}
   dom.setdefault(v,'Current / '+str(v))
   add('x'+str(j),'Abilities',('X-Factor ' if j<3 else 'Tier ')+str(j%3+1),v,dom,lambda x,j=j:struct.pack_into('<i',p,offset+4*j,x))
  for idx,(l,a,si,bi) in enumerate(e.FIELDS if g else e.SK_FIELDS):
   if g:
    s,b1,b2,_,_=e.GROUPS[a];s+=si;bs=(b1+bi,b2+bi)
   else:s,bs=e.SkaterPro._spot(None,a,si,bi)
   def rating(x,s=s,idx=idx):
    old=p[k+s];p[k+s]=x
    if not g and idx==0:p[k+e.SK_SHOWN-8]=x
    if me and g:
     self.b[e.XP_OFF+128+idx]=x
     if idx:
      loc=e.XP_OFF+4*(idx-1);oldxp=num(self.b,loc)
      check(oldxp<1000000,'Unrecognized progress.')
      struct.pack_into('<I',self.b,loc,max(0,oldxp+(x-old)*1000))
   if 1<=p[k+s]<=99:add('r'+str(idx),'Ratings',l,p[k+s],[1,99],rating)
   if bs and 1<=p[k+bs[0]]<=99:add('b'+str(idx),'Base ratings',l,p[k+bs[0]],[1,99],lambda x,bs=bs:[p.__setitem__(k+j,x) for j in bs])
  if me:
   xp=[num(self.b,e.XP_OFF+4*i) for i in range(19 if g else 25)]
   if max(xp)<1000000:add('boost','Ratings','Player progression',0,{0:'Keep current',1:'Update for 99 ratings'},lambda x:None)
 def trade_market(self):
  """List stable, dressed NHL records and the numbers reserved on each roster."""
  members={};numbers={t:[] for t in self.teams};clubs={}
  t,_,gt=table(self.db,'leagueteams')
  rt,_,gr=table(self.db,'leaguerostertable')
  for team in self.teams:clubs[team]=gt(team,'teamname')
  for j in range(rt.written):
   if self.db.IsInvalid(rt,j):continue
   team=gr(j,'team')
   if team in numbers:numbers[team].append(gr(j,'jersey'))
  for r,j in self.rows.items():
   k=self.I[r];team=gr(j,'team');number=gr(j,'jersey')
   line=[x for x in self.boards[self.teams[team]]['slots'] if re.fullmatch(r'l[1-4](?:lw|c|rw|ld|rd)|g[12]',x) and gr(j,x)]
   if len(line)!=1:continue
   line=line[0]
   group='G' if line.startswith('g') else 'D' if line.endswith('d') else 'F'
   role=self.p[k+364];goalie=self.p[k+363]==4
   if not goalie and role>4:continue
   pos='G' if goalie else ['C','LW','RW','LD','RD'][role]
   cap=gr(j,'captain');style=gr(j,'playerstyle')
   salary=struct.unpack_from('<H',self.p,k+95)[0]*5000
   term=self.p[k+267]
   reason=''
   if gr(j,'rosterstatus')!=1 or self.p[k+366]!=team or self.p[k+309]!=number or not 1<=number<=99 or numbers[team].count(number)!=1:reason='Check roster or jersey'
   elif self.p[k+289] or (r==self.me and self.m.get('IsPlayerInjured')):reason='Injured'
   elif cap:reason='Reassign the captaincy first'
   elif group!=('G' if goalie else 'D' if role>=3 else 'F'):reason='Out of position'
   elif not (500000<=salary<=20000000 and 1<=term<=8):reason='Contract unavailable'
   elif r==self.me and (self.m['TeamFullName']!=clubs[team] or [v for key,v in e.kv_read(self.c) if key==247]!=[team]):reason='Unverified career team'
   members[r]=dict(name=self.name(r),team=team,number=number,pos=pos,group=group,line=line,ovr=self.p[k+386],salary=salary,years=term,reason=reason,style=style)
  affiliates={t:{self.p[u+217] for u in self.I if 32<=self.p[u+217]<64 and self.p[u+366]==t} for t in self.teams}
  parents={t:next(iter(options)) for t,options in affiliates.items() if len(options)==1}
  if self.me in members:
   my=members[self.me];org=my['team']
   if len(self.b)!=6824 or self.b[4959]!=org or parents.get(org)!=self.b[4958]:my['reason']='Check NHL affiliation'
  return dict(members=members,numbers=numbers,clubs=clubs,affiliates=parents)

 def exchange(self,pair):
  check(type(pair)==list and len(pair)==2 and all(type(i)==int for i in pair),'Select two players.')
  market=self.trade_market();members=market['members']
  check(all(i in members and not members[i]['reason'] for i in pair),'One of these players is unavailable. Refresh the trade screen.')
  a,b=pair;left,right=members[a],members[b]
  check(left['team']!=right['team'],'Choose two different clubs.')
  check(left['group']==right['group'],'Match two forwards, two defensemen or two goalies.')
  if self.me in pair:
   check(left['line']==right['line'],'Match your exact lineup spot to preserve your career role.')
  self.trade_before={r:(self.rows[r],members[r]) for r in pair}
  for r,other in ((a,b),(b,a)):
   src=members[r];target=members[other];club=target['team']
   check(src['number']==target['number'] or src['number'] not in market['numbers'][club],'Jersey number already in use. Edit it before trading.')
   k=self.I[r];j=self.rows[other]
   self.p[k+217]=self.p[k+366]=club
   for field,v in [('playerindex',r),('jersey',src['number']),('playerstyle',src['style'])]:
    if self.gr(j,field)!=v:self.dbset('leaguerostertable',j,field,v)
   if r==self.me:
    check(club in market['affiliates'],'Cannot verify the destination affiliate.')
    states,_,get=table(self.db,'leaguestates')
    for tier,offset,value in [(0,4959,club),(1,4958,market['affiliates'][club])]:
     match=[j for j in range(states.written) if not self.db.IsInvalid(states,j) and get(j,'key')==35+tier and get(j,'tier')==tier and get(j,'type')==5]
     check(len(match)==1 and get(match[0],'value')==self.b[offset],'Career schedule and affiliation disagree.')
     self.dbset('leaguestates',match[0],'value',value)
     owners=[j for j in range(states.written) if not self.db.IsInvalid(states,j) and get(j,'key')==21+tier and get(j,'tier')==tier and get(j,'type')==3]
     def club_flag(index):
      check(0<=index-32*tier<32,'Unknown league team index.')
      bit=1<<(index-32*tier)
      return bit if bit<2147483648 else bit-4294967296
     check(len(owners)==1 and get(owners[0],'value')==club_flag(self.b[offset]),'Unknown controlled team. Trade cancelled.')
     self.dbset('leaguestates',owners[0],'value',club_flag(value))
    self.b[4958]=market['affiliates'][club]
    self.b[4959]=club
    if struct.unpack_from('<H',self.b,5310)[0]==src['team']:struct.pack_into('<H',self.b,5310,club)
    for ix,(key,v) in enumerate(e.kv_read(self.c)):
     if key==247:e.kv_write(self.c,ix,club)
    tag='__SaveLoadMetaData';old=self.f[tag]
    check(num(old,0)==len(old)-16,'Unexpected career metadata.')
    name=json.dumps(market['clubs'][club],ensure_ascii=False).encode('utf8')
    raw,count=re.subn(rb'("TeamFullName"\s*:\s*)"[^"]*"',lambda m:m[1]+name,old[16:])
    check(count==1,'Cannot identify your team in the save.')
    self.f[tag]=struct.pack('<I',len(raw))+old[4:16]+raw
  self.trade_expected={a:right['team'],b:left['team']}

 def apply(self,changes):
  if isinstance(changes,dict) and 'trade' in changes:
   check(len(changes)==1,'Save the trade separately from other edits.')
   self.exchange(changes['trade'])
   self.c.get(DB)[:]=bytes(self.db.Data)
   self.f[self.q.name]=self.c.build()
   return
  check(isinstance(changes,dict) and all(k in self.fields for k in changes),'Reload this slot before editing.')
  check(sum(a.startswith('draft') for a in changes)<=1,'Choose one draft swap at a time.')
  check(changes,'No edits selected.');touched=set();prefix='p%d.'%self.me
  for key,x in changes.items():
   field=self.fields[key];d=field['d']
   if d=='text':
    check(isinstance(x,str) and x.isprintable() and x.strip()==x and 1<=len(x.encode('latin1'))<=24,'Use a name of 1–24 Latin characters.')
   elif isinstance(d,dict):
    check(str(x) in d,'Unsupported selection.')
    if not key.startswith('l') and not key.endswith('.growth'):x=int(x)
   else:
    check(type(x) in [int,float] and d[0]<=x<=d[1] and (len(d)>2 and d[2]==.1 or int(x)==x and (x-d[0])%(d[2] if len(d)>2 else 1)==0),'Outside allowed range for '+field['l'])
    if int(x)==x:x=int(x)
   if key.startswith('p'):touched.add(int(key[1:].split('.')[0]))
   self.writers[key](x)
  for r in touched:
   k=self.I[r];p=self.p;g=p[k+363]==4
   keys=[key.split('.')[1] for key in changes if key.startswith('p%d.'%r)]
   if any(a in keys for a in ['364','365']):check(p[k+364]!=p[k+365],'Choose different primary and secondary positions.')
   if any(a in keys for a in ['241','242','244']):
    try:datetime.date(p[k+244]+1900,p[k+242]+1,p[k+241]+1)
    except ValueError:raise ValueError('Choose a valid birth date.')
   if any(a.startswith('x') for a in keys):
    x=struct.unpack_from('<6i',p,k+(547 if g else 679));ids=[i for i in x[:3] if i>=0]
    check(len(ids)==len(set(ids)) and all((a==-1)==(b==0) for a,b in zip(x[:3],x[3:])),'Choose a different ability in each slot and match empty slots to None.')
   if 'boost' in keys:
    check(all(str(changes.get(a,v['v']))=='99' for a,v in self.fields.items() if a.startswith(prefix) and v['g'] in ('Ratings','Base ratings') and not a.endswith('boost')),'Max progression needs all ratings at 99.')
    for i in range(19 if g else 25):
     j=e.XP_OFF+4*i;struct.pack_into('<I',self.b,j,max(99000,num(self.b,j)))
    self.b[e.SK_CARD_OFF:e.SK_CARD_OFF+(20 if g else 26)]=bytes([99])*(20 if g else 26)
    for a,v in self.fields.items():
     if a.startswith(prefix) and v['g']=='Base ratings':self.writers[a](99)
  if self.checks:self.c.get(DB)[:]=bytes(self.db.Data)
  self.f[self.q.name]=self.c.build()
 def verify(self,path):
  f,o,c=decode(path)
  check(f==self.f and o==self.o and all(c.get(h['id'])==self.c.get(h['id']) for h in c.chunks),'Round trip mismatch.')
  db=parse(c)
  for tn,i,a,v in self.checks:check(table(db,tn)[2](i,a)==v,'League row mismatch.')
  if hasattr(self,'trade_expected'):
   for r,club in self.trade_expected.items():
    row=next(j for i,j in self.rows.items() if i in self.trade_expected and i!=r)
    gt=table(db,'leagueteams')[2];gr=table(db,'leaguerostertable')[2]
    oldrow,rec=self.trade_before[r]
    check(gr(row,'jersey')==rec['number'] and gr(row,'playerstyle')==rec['style'] and gr(row,'rosterstatus')==1,'Lineup assignment did not survive the trade.')
    roster=c.get(c.PLAYERS_ID);k=self.I[r]
    check(gr(row,'team')==club and gr(row,'playerindex')==r and roster[k+217]==roster[k+366]==club,'Trade verification failed.')
    check(roster[k+309]==rec['number'] and roster[k+267]==rec['years'] and struct.unpack_from('<H',roster,k+95)[0]*5000==rec['salary'],'Trade changed a jersey or contract.')
    if r==self.me:
     check(meta(f)['TeamFullName']==gt(club,'teamname') and dict(e.kv_read(c))[247]==club and c.get(c.BAP_ID)[4959]==club,'Career team mismatch.')
  # Reopen the stored slot, validating identity, layout and every league checksum.
  check(num(c.get(c.BAP_ID),0)==self.me and meta(f)['IsBackup'] is False and
        (path/'NAME').read_bytes()==path.name.encode(),'Slot identity changed.')
 def commit(self,changes=None,restore=None):
  q=self.q;check(snapshot(q)==self.guard,'NHL updated the save. Scan again.')
  folder=backupdir(q)/datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
  orig=folder/'original'/q.name;stage=folder/'stage'/q.name
  check(q.stat().st_dev==backupdir(q).parent.parent.parent.stat().st_dev if backupdir(q).parent.parent.parent.exists() else True,'Backup drive mismatch.')
  if restore is not None:
   check(isinstance(restore,str) and restore,'Choose a backup.')
   check(restore in self.history(),'Unknown backup.')
   src=backupdir(q)/restore/'original'/q.name
   plain(src)
   check(snapshot(src)==json.loads((src.parent.parent/'manifest.json').read_text())['before'],'Backup changed.')
   other=Career(src)
   check(self.same(other),'That backup belongs to another player.')
  else:
   other=Career(q)
   for r in self.loaded:other.player(r)
   check(other.guard==self.guard and other.fields==self.fields,'Reload the save first.')
   other.apply(changes)
  plain(folder)
  check(shutil.disk_usage(q).free>sum(f.stat().st_size for f in q.rglob('*') if f.is_file())*3+1048576,'Free up space for the backup and verified copy before saving.')
  shutil.copytree(q,orig);check(snapshot(orig)==self.guard,'Backup verification failed.')
  shutil.copytree(src if restore else orig,stage,ignore=None if restore else shutil.ignore_patterns('DATA','INDEX'))
  if not restore:e.write_slot(stage,other.f,other.o)
  other.verify(stage);after=snapshot(stage)
  if restore:check(after==other.guard,'Backup copy mismatch.')
  (folder/'manifest.json').write_text(json.dumps(dict(before=self.guard,after=after,edits=changes,restore=restore,day=self.m['SeasonYear'],name=self.name(self.me)),indent=2))
  check(snapshot(q)==self.guard,'NHL changed this slot. No edits installed.')
  old=folder/'pending'
  q.rename(old)
  try:
   check(snapshot(old)==self.guard,'Save changed during commit.')
   stage.rename(q);other.verify(q);check(snapshot(q)==after,'Installation mismatch.')
  except Exception:
   if q.exists() and not stage.exists():q.rename(stage)
   if not q.exists():old.rename(q)
   else:raise ValueError(f'NHL created a new slot during the edit. Both copies were kept. Check {folder} before retrying.')
   raise
  try:
   if snapshot(old)==snapshot(orig):shutil.rmtree(old)
  except OSError:pass  # verified commit already succeeded
  return str(orig)
 def history(self):
  return sorted([p.name for p in backupdir(self.q).glob('*') if re.fullmatch(r'[0-9]{8}-[0-9]{6}-[0-9]{6}',p.name) and not p.is_symlink() and not p.is_junction() and (p/'manifest.json').is_file() and (p/'original'/self.q.name).is_dir()],reverse=True)
 def summaries(self):
  result={}
  for key in self.history():
   path=backupdir(self.q)/key/'manifest.json'
   try:
    plain(path)
    item=json.loads(path.read_text(encoding='utf8'))
    day=datetime.datetime.strptime(str(item['day']),'%Y%m%d').strftime('%b %d, %Y')
    label='Manual checkpoint' if item.get('checkpoint') else 'Before restore' if item.get('restore') else 'Before editing'
    result[key]=dict(day=day,name=str(item['name']),label=label)
   except (ValueError,OSError,TypeError,KeyError):continue
  return result
 def same(self,other):
  return self.me==other.me and self.name(self.me)==other.name(other.me) and (self.m['PositionString']=='G')==(other.m['PositionString']=='G')
 def original(self,r):
  if hasattr(self,'_original'):return self._original
  k=self.I[r]; self._original=str(num(self.p,k+55))
  for h in reversed(self.history()):
   src=backupdir(self.q)/h/'original'/self.q.name
   try:
    if snapshot(src)!=json.loads((src.parent.parent/'manifest.json').read_text())['before']:continue
    f,o,c=decode(src);p=c.get(c.PLAYERS_ID)
    if num(c.get(c.BAP_ID),0)!=r or r>=num(p,4):continue
    u=73
    for _ in range(r):u+=896 if p[u+363]==4 else 964
    if p[u-25:u+25]==self.p[k-25:k+25] and (p[u+363]==4)==(self.p[k+363]==4) and num(p,u+55)==num(p,u+59):
     self._original=str(num(p,u+55));break
   except Exception:continue
  return self._original
 def draft(self):
  self.picks=[]
  # Only expose an intact upcoming board in an unsigned prospect career.
  k=self.I[self.me];yr=int(self.m['SeasonYear'])//10000
  if self.p[k+273:k+276]!=bytes([0,255,255]) or self.p[k+366]!=255 or self.p[k+217] in self.teams or int(self.m['SeasonYear'])%10000>630:return
  t,fs,g=table(self.db,'leaguedraftpick')
  slots={}
  for j in range(t.Records):
   if self.db.IsInvalid(t,j) or g(j,'year')!=yr-1900:continue
   n=g(j,'pickoverall');owner=g(j,'owner')
   if g(j,'playerindex')!=-1 or not 0<=n<224 or n in slots or g(j,'round')!=n//32+1 or owner not in self.teams:return
   slots[n]=(j,owner)
  if len(slots)!=224:return
  self.picks=[self.teams[slots[i][1]] for i in range(224)]
  def exchange(v):
   a,b=map(int,v.split('/'))
   if a==b:return
   for n,m in [(a,b),(b,a)]:
    self.dbset('leaguedraftpick',slots[n][0],'owner',slots[m][1])
  # A single balanced swap. Never pre-fill the player index or move a prospect.
  for rd in range(7):
   ids=range(rd*32,rd*32+32)
   for n in ids:
    options={n:'Keep '+self.picks[n]}
    for m in ids:
     if self.picks[m]!=self.picks[n]:options[m]=f'{self.picks[m]} (swap with #{m+1})'
    self.field('draft'+str(n),'Draft',f'#{n+1} / {self.picks[n]}',n,options,lambda m,n=n:exchange(f'{n}/{m}'),str(yr)+' draft')
 def checkpoint(self):
  check(snapshot(self.q)==self.guard,'NHL changed the slot. Reload first.')
  d=backupdir(self.q)/datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
  dest=d/'original'/self.q.name
  shutil.copytree(self.q,dest)
  check(snapshot(dest)==self.guard==snapshot(self.q),'Save changed while copying.')
  self.verify(dest)
  (d/'manifest.json').write_text(json.dumps(dict(before=self.guard,day=self.m['SeasonYear'],name=self.name(self.me),checkpoint=True)))
  return self.history()
 def report(self):
  g=self.m['PositionString']=='G'
  xp=struct.unpack_from('<19I' if g else '<25I',self.b,e.XP_OFF)
  card=self.b[e.SK_CARD_OFF:e.SK_CARD_OFF+(20 if g else 26)]
  return dict(xp=sum(i>=99000 for i in xp),count=len(xp),card=card.count(99),size=len(card))
 def preset(self,mode,arg=None):
  dest=backupdir(self.q).parent/'Player presets'/('goalies' if self.m['PositionString']=='G' else 'skaters')
  plain(dest)
  allowed={i.split('.')[1]:f for i,f in self.fields.items() if i.startswith('p%d.'%self.me) and f['g'] in ['Ratings','Base ratings','Abilities','Gear','Look'] and not i.endswith('.boost')}
  if mode=='store':
   check(snapshot(self.q)==self.guard,'Please rescan first.')
   dest.mkdir(parents=True,exist_ok=True)
   a=self.name(self.me)+' / '+str(self.m['SeasonYear'])
   with (dest/(datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.json')).open('x',encoding='utf8') as out:json.dump(dict(name=a,data={i:f['v'] for i,f in allowed.items()}),out)
  ids={}
  for h in dest.glob('*.json'):
   if h.is_symlink() or not re.fullmatch('[0-9-]+',h.stem) or h.stat().st_size>65536:continue
   try:
    item=json.loads(h.read_text(encoding='utf8'))
    if isinstance(item,dict) and isinstance(item.get('name'),str) and isinstance(item.get('data'),dict):ids[h.stem]=item
   except (ValueError,OSError):continue
  if mode=='read':
   check(arg in ids,'Unknown preset.')
   data=ids[arg]['data']
   delta={}
   for i,f in allowed.items():
    if i not in data or f['v']==data[i]:continue
    v=data[i];d=f['d']
    if (isinstance(d,dict) and str(v) in d) or (isinstance(d,list) and type(v)==int and d[0]<=v<=d[1]):delta[f'p{self.me}.{i}']=v
   return delta
  return [[i,ids[i]['name']] for i in sorted(ids,reverse=True)]
