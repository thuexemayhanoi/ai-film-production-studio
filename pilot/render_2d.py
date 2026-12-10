#!/usr/bin/env python3
"""Procedural 2D multiplane animatic, no downloaded artwork or network."""
import json,math,random,subprocess,time,argparse,resource
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
B=Path(__file__).parent
P=argparse.ArgumentParser();P.add_argument('--start',type=float,default=0);P.add_argument('--duration',type=float);P.add_argument('--out',default='picture.mp4');P.add_argument('--manifest',default=str(B/'shots.json'));a=P.parse_args()
M=json.loads(Path(a.manifest).read_text());W,H=M['width'],M['height'];F=M['fps']
D=M['duration_s']
font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf';bold='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf';mono='/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf'
f8=ImageFont.truetype(mono,10);f10=ImageFont.truetype(mono,12);f13=ImageFont.truetype(font,15);f18=ImageFont.truetype(bold,18);f40=ImageFont.truetype(bold,40)
N=(10,19,37); black=(14,25,42); backing=(21,37,61); steel=(81,112,145); cyan=(110,247,243); amber=(255,184,106); green=(150,243,184); white=(232,242,255)
R=random.Random(2186);stars=[(R.randrange(0,W),R.randrange(33,295),R.choice([1,1,1,2]),R.uniform(0,6.3)) for _ in range(112)]
rocks=[(R.randrange(0,W),R.randrange(310,414),R.randint(3,24)) for _ in range(58)]
grad=Image.new('RGB',(W,H));gg=ImageDraw.Draw(grad)
for y in range(H):
 g=y/H;gg.line((0,y,W,y),(8+int(27*g),15+int(21*g),34+int(35*g)))
def rect(d,xy,fill,rad=0,line=None,w=1):
 if rad:d.rounded_rectangle(tuple(map(round,xy)),radius=rad,fill=fill,outline=line,width=w)
 else:d.rectangle(tuple(map(round,xy)),fill=fill,outline=line,width=w)
def ell(d,x,y,r,col,sq=None,w=1):
 if r<1:return
 d.ellipse(tuple(map(round,(x-r,y-r,x+r,y+r))),fill=col,outline=sq,width=w)
def earth(d,x,y,r):
 ell(d,x,y,r,None,(84,144,205),3);ell(d,x,y,r-5,(46,81,140))
 for sh in [[(-.9,-.25),(-.52,-.72),(-.1,-.59),(.15,-.21),(-.12,.2),(-.48,.26),(-.52,.58),(-.72,.18)],[(.21,-.52),(.68,-.63),(.95,-.11),(.81,.35),(.47,.22),(.26,.42),(.16,.04)]]:
  d.polygon([(x+p*r,y+q*r) for p,q in sh],fill=(66,143,140))
 for i,zz in enumerate([-.52,-.21,.11,.52]):
  d.arc((x-r*.84,y+zz*r-r*.21,x+r*.83,y+zz*r+r*.18),190,350,fill=(122,176,209),width=2)
def exterior(d,t,mode):
 for xx,yy,z,p in stars:
  off=t*(2.4 if mode=='space' else .8);v=int(61+59*(.5+.5*math.sin(.7*t+p)))
  d.rectangle(((xx-off)%W,yy,(xx-off)%W+z,yy+z),fill=(v,v+12,v+33))
 earth(d,590+9*math.sin(t*.09),111,55 if mode=='space' else 42)
 if mode=='space':
  d.polygon([(0,375),(79,356),(165,335),(300,327),(401,338),(528,359),(666,386),(W,392),(W,H),(0,H)],fill=(56,75,110))
  d.line([(0,375),(79,356),(165,335),(300,327),(401,338),(528,359),(666,386),(W,392)],fill=(111,150,184),width=2);return
 d.polygon([(0,272),(53,253),(98,242),(137,262),(194,232),(246,254),(312,248),(379,270),(497,253),(559,263),(662,228),(738,253),(W,250),(W,H),(0,H)],fill=(34,49,80))
 d.polygon([(0,299),(104,294),(218,310),(345,293),(456,314),(605,289),(W,304),(W,H),(0,H)],fill=(61,78,103))
 for i in range(15):
  xx=(24+i*14+int(-t*.25))%227;yy=282-i%5*7
  rect(d,(xx,yy,xx+10,300),(32,52,72))
  rect(d,(xx+2,yy+4,xx+4,yy+6),amber if i%3==0 else cyan)
 for xx,yy,z in rocks:
  x=(xx-2*t)%W;d.polygon([(x,yy),(x+z*.4,yy-z*.28),(x+z,yy+1),(x+z*.65,yy+4)],fill=(44,63,89))
 d.line([(490,336),(W,314)],fill=(120,144,169),width=1)
def rover(d,x,y,k=1):
 z=lambda a,b,c,e:(int(x+k*a),int(y+k*b),int(x+k*c),int(y+k*e))
 for dx in [16,59]:ell(d,x+dx*k,y+27*k,11*k,(11,24,42),(104,132,161),2)
 rect(d,z(0,0,77,25),(53,75,100),6,line=steel,w=2)
 rect(d,z(21,-12,53,11),(52,117,140),5,line=cyan,w=2)
 rect(d,z(61,7,73,12),amber,2)
def capsule(d,x,y,k,t,tilt=0,grounded=False):
 d.ellipse((x-53*k,y+17*k,x+50*k,y+25*k),fill=(32,50,73)) if grounded else None
 pts=[(-65,14),(-38,-23),(32,-23),(56,-11),(63,8),(40,22),(-47,22)]
 def tr(a,b):return (x+k*(a*math.cos(tilt)-b*math.sin(tilt)),y+k*(a*math.sin(tilt)+b*math.cos(tilt)))
 d.polygon([tr(a,b) for a,b in pts],fill=(74,117,147),outline=(152,214,201),width=2)
 d.polygon([tr(a,b) for a,b in [(-30,-17),(24,-18),(44,-9),(35,5),(-31,5)]],fill=(17,49,63),outline=(127,218,173))
 ell(d,*tr(4,-7),7*k,green);ell(d,*tr(1,-8),1.8*k,black);ell(d,*tr(7,-8),1.8*k,black)
 ell(d,*tr(55,8),2.2*k,green if int(t*3)%2 else steel)
 if not grounded:
  d.line([tr(-55,9),tr(-75-8*math.sin(t*14),11)],fill=(107,208,180),width=2)
def tower(d,x,y,k,t,light):
 def p(a,b):return x+a*k,y+b*k
 for a,b in [(-32,30),(-15,14)]:
  d.line([p(a,0),p(b,-205)],fill=(54,91,122),width=max(2,round(3*k)))
 for i in range(7):
  d.line([p(-32+2*i,-i*27),p(27-i*2,-(i+1)*27)],fill=(69,109,138),width=max(1,round(k*2)))
  d.line([p(-32+2*i,-i*27),p(27-i*2,-i*27)],fill=(93,131,152),width=max(2,round(k*2)))
 rect(d,(x-25*k,y-210*k,x+25*k,y-191*k),(62,78,101),2,line=steel,w=2)
 if light:
  for rr,col in [(24,(42,59,75)),(17,(97,83,83)),(11,(211,145,92)),(6,amber)]:
   ell(d,*p(0,-202),rr*k,col)
 else:ell(d,*p(0,-202),7*k,(103,88,83))
 rect(d,(x-19*k,y-15*k,x+21*k,y+2*k),(31,49,72),2,line=steel)
def actor(d,x,y,k,t,walk=False,pack=False,reach=0):
 bob=k*(2+2*math.sin(t*11)) if walk else k*math.sin(t*2.4)
 z=lambda a,b,c,e:(x+k*a,y+b*k-bob,x+k*c,y+e*k-bob)
 d.ellipse((x-29*k,y-4*k,x+28*k,y+5*k),fill=(26,40,67))
 swing=8*math.sin(t*9) if walk else 0;ms=2*math.sin(t*4) if reach else 0
 for side in (-1,1):
  lx=x+k*(side*11+swing*side)
  d.line((x+side*11*k,y-36*k-bob,lx,y-13*k),fill=(86,133,156),width=max(2,int(10*k)))
  rect(d,(lx-7*k,y-12*k,lx+9*k,y+1),black,3,line=steel,w=2)
 for side in (-1,1):
  d.line((x+side*25*k,y-65*k-bob,x+side*(29+12*reach)*k,y-(40+29*reach+ms)*k-bob),fill=(108,159,174),width=max(2,int(8*k)))
  ell(d,x+side*25*k,y-65*k-bob,6*k,amber if side<0 else steel)
 rect(d,z(-19,-73,19,-34),(118,154,169),7,line=white,w=2)
 rect(d,z(-7,-70,7,-46),backing,3,line=steel)
 rect(d,z(-3,-66,3,-50),cyan,2)
 rect(d,z(-9,-82,9,-72),black,2)
 rect(d,z(-25,-112,25,-79),(149,180,190),8,line=white,w=2)
 rect(d,z(-20,-107,20,-86),black,5)
 blink=(int(t*10)%58!=0)
 for side in (-1,1):
  rect(d,z(side*9-4,-100,side*9+4,-94 if blink else -98),cyan,2)
 d.line((x+14*k,y-113*k-bob,x+21*k,y-124*k-bob),fill=steel,width=2)
 ell(d,x+21*k,y-124*k-bob,3*k,cyan)
 if pack:
  rect(d,z(-16,-48,16,-28),(69,76,110),4,line=amber,w=2)
  rect(d,z(-11,-41,11,-38),amber,1)
def control(d,t,i,u,action):
 for z in range(11):
  d.line((0,378+z*5,260+z*41,255),fill=(40,51,79),width=1)
 rect(d,(54,58,480,287),(19,36,62),8,line=(72,105,128),w=3)
 rect(d,(66,70,469,276),(13,29,49),6,line=steel,w=1)
 for y in range(91,259,28):d.line((78,y,450,y),fill=(22,53,74))
 for x in range(81,452,31):d.line((x,92,x,249),fill=(22,53,74))
 if action=='map':
  p=[(105,206),(181,164),(240,185),(306,133),(386,155),(441,111)]
  d.line(p,fill=cyan,width=2)
  for xx,yy in p:ell(d,xx,yy,4,cyan)
  x=110+(t*17)%318;y=190-47*math.sin(t*.6)
  ell(d,x,y,5,amber)
 else:
  pts=[]
  for x in range(80,448,3):
   q=(x-80)/368;amplitude=7+17*math.sin(q*5)**2;pts.append((x,172+math.sin(x*.14+t*6)*amplitude*math.sin(x*.015+t*.33)))
  d.line(pts,fill=cyan,width=2)
 d.text((83,80),'SURFACE CONTROL  //  MARA VU',font=f10,fill=cyan)
 d.text((83,250),'MONITOR 03   /   LUNAR FIELD',font=f8,fill=(120,172,192))
 x=603+7*math.sin(t*.13); y=311+int(math.sin(t*2))
 d.ellipse((x-59,y-117,x+41,y-21),fill=(32,48,80))
 rect(d,(x-43,y-111,x+24,y+10),(64,100,147),19,line=(127,156,179),w=2)
 rect(d,(x-23,y-146,x+25,y-93),(42,43,65),17,line=steel,w=2)
 rect(d,(x-13,y-137,x+26,y-99),(173,130,109),11)
 ell(d,x+13,y-121,2.5,black)
 d.arc((x-39,y-156,x+38,y-93),174,338,fill=amber,width=5)
 d.line((x-35,y-112,x-39,y-93,x-18,y-90),fill=amber,width=3)
 d.line((x-19,y-70,x-68,y-38,x-112,y-41),fill=(95,143,186),width=14)
 ell(d,x-111,y-40,7,(177,131,103))
 d.polygon([(462,285),(698,281),(W,319),(W,353),(453,352)],fill=(34,50,81),outline=steel)
 for k in range(8):
  xx=483+25*k; c=cyan if k==int(t*2)%8 else steel
  rect(d,(xx,298,xx+14,305),c,2)
def frame(t):
 i=min(int(t/20),len(M['shots'])-1); s=M['shots'][i];u=t-s['start_s']; mode=s['location'];m=s['action'];cam=s['camera']
 im=grad.copy();d=ImageDraw.Draw(im)
 if mode=='control':control(d,t,i,u,m)
 else:
  exterior(d,t,mode)
  if mode=='space':
   tr=.14*math.sin(t*.54)+(u/20*.65 if m=='turn' else 0)
   k=1.7 if cam=='close' else 1.16
   capsule(d,360+u*(4 if m=='turn' else .8),215+14*math.sin(t*.4),k,t,tr)
   d.arc((95,145,495,293),11,103,fill=(79,124,146),width=1)
   d.text((68,103),'CAPSULE IRI  /  DRIFT',font=f10,fill=green)
  else:
   lit=m in ['land','denouement','listen'] or (m=='signal' and (4<=u<5.6 or 9.5<=u<11 or 12.5<=u<16))
   twx=615-23*math.sin(t*.11) if mode=='surface' else 497
   twk=1.21 if mode=='tower' and cam=='close' else (.90 if mode=='tower' else .70)
   tower(d,twx,330,twk,t,lit)
   if m in ['arrival','walk','carry','scan'] and i<18:rover(d,83+u*(4 if m=='arrival' else .3),310,.81)
   if m in ['land','denouement'] or (i==22):
    y=324-max(0,180-u*11) if m=='land' else 318
    x=446+max(0,165-u*9) if m=='land' else 510
    capsule(d,x,y,.89,t,.08*max(0,1-u/19),grounded=y>=318)
   ax=(169+u*13 if s['camera']=='tracking' else (348+u*5 if m in ['walk','denouement'] else 275+u*1.6))
   if mode=='tower':ax=326+u*1.9
   z=356 if mode=='tower' else 351
   k=(1.51 if cam=='close' else 1.13) if mode=='tower' else .88
   if m=='arrival':ax=205+u*6
   actor(d,ax,z,k,t,m in ['walk','carry','scan','arrival'],m in ['carry','connect','check'],1 if m in ['knock','connect','signal','scan','inspect'] else 0)
   if m in ['scan','signal','connect','knock']:
    xx=ax+44*k;yy=z-62*k
    for rr in range(3):
     r=10+rr*12+(u*15)%12;d.arc((xx-r,yy-r,xx+r,yy+r),-75,66,fill=cyan if rr<2 else steel,width=1)
   if m in ['signal','land'] and lit:
    for rr in range(3):
     r=9+rr*8+(u*17)%9;d.arc((twx-r,330-202*twk-r,twx+r,330-202*twk+r),202,342,fill=amber,width=1)
   if m=='land' and u>13:
    for rr in range(10):ell(d,445+math.sin(rr*33)*rr*2+u*4,338+math.cos(rr)*5,1+rr%4,(111,132,151))
 # Letterbox HUD with independent lower-third, not burned dialogue.
 d.rectangle((0,0,W,29),fill=(8,16,29));d.rectangle((0,H-33,W,H),fill=(8,16,29))
 d.text((19,10),'LUNAR TRANSMISSIONS',font=f10,fill=(133,164,189))
 d.text((W-111,10),f'{i+1:02}/24  ◇  2186',font=f8,fill=(133,164,189))
 d.line((18,H-33,18+(W-36)*t/D,H-33),fill=(95,170,183),width=2)
 d.text((19,H-25),s['caption'],font=f13,fill=white)
 if t<7 or t>=473:
  over=Image.new('RGB',(W,H),(7,16,31));v=.59 if t<7 else min(.95,.12+.13*(t-473))
  im=Image.blend(im,over,v);d=ImageDraw.Draw(im)
  for txt,ft,y,col in [('A  L U N A R  S H O R T',f10,141,cyan),('THE LISTENING WINDOW',f40,168,white),('T H E  L A S T  S I G N A L',f10,229,(164,191,213))]:
   w=d.textlength(txt,font=ft);d.text(((W-w)/2,y),txt,fill=col,font=ft)
 if s['transition']=='fade' and u>19: im=Image.blend(im,Image.new('RGB',(W,H),(7,16,30)),min(.98,u-19))
 return im
start=round(a.start*F); frames=round((min(a.duration,D-a.start) if a.duration else D-a.start)*F)
out=Path(a.out);temp=out.with_suffix('.tmp.mp4');assert frames>0
cmd=['ffmpeg','-v','error','-nostdin','-y','-f','rawvideo','-pixel_format','rgb24','-video_size',f'{W}x{H}','-framerate',str(F),'-i','pipe:0','-c:v','libx264','-preset','fast','-crf','22','-threads','2','-pix_fmt','yuv420p','-movflags','+faststart',str(temp)]
beg=time.monotonic()
with subprocess.Popen(cmd,stdin=subprocess.PIPE) as p:
 for j in range(frames):
  p.stdin.write(frame((start+j)/F).tobytes())
  if j and j%(F*60)==0:print('written',j,'/',frames,flush=True)
 p.stdin.close(); rc=p.wait(); assert rc==0
temp.replace(out)
print(json.dumps({'frames':frames,'seconds':frames/F,'render_s':round(time.monotonic()-beg,2),'max_rss_mib_python':round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,1),'max_rss_mib_ffmpeg':round(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss/1024,1),'api_vnd':0}),flush=True)
