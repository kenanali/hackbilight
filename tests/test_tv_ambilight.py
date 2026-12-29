import sys,threading,socket,struct,time,io
import os; sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','appdaemon','apps'))
import tv_ambilight as t
from PIL import Image
MAC="d0:73:d5:00:00:01"
# geometry
img=Image.new("RGB",(960,540),(0,200,0)); img.paste((220,0,0),(0,60,300,540)); img.paste((0,0,220),(660,60,960,540))
for n in (16,24,32,40):
    c=t.edge_colours(img,n); s="".join("RGB"[max(range(3),key=lambda k:x[k])] for x in c); print(n,s); assert s[0]=="R" and s[-1]=="B" and s[n//2]=="G"
assert t.edge_colours(img,32,reverse=True)==t.edge_colours(img,32)[::-1]
# letterbox: black bars top/bottom should not dim the top
lb=Image.new("RGB",(960,540)); lb.paste((250,120,10),(0,70,960,470))
c=t.edge_colours(lb,32); assert min(x[0] for x in c)>240, c
assert t.is_black(Image.new("RGB",(960,540))) and not t.is_black(lb)
assert t.edge_colours(Image.new("RGB",(960,540)),32)  # all black must not crash
# vertical gradient orientation: bright at bottom => zone 0 bright
g=Image.new("L",(1,540)); g.putdata(range(0,540) if 0 else [i*255//540 for i in range(540)]); g=g.resize((960,540)).convert("RGB")
c=t.edge_colours(g,32); assert c[0][0]>c[6][0] and c[-1][0]>c[-7][0]
# protocol against emulator
state=[(100,200,300,3500)]*32; srv=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); srv.bind(("127.0.0.1",0))
PW=[0]; t.SAVED="/tmp/amb_test.json"
import os
if os.path.exists(t.SAVED): os.remove(t.SAVED)
def emu():
    while True:
        d,a=srv.recvfrom(4096); k=struct.unpack_from("<H",d,32)[0]; assert struct.unpack_from("<H",d,0)[0]==len(d)
        assert d[8:14].hex(":")==MAC
        if k==510:
            dur,ap,idx,cnt=struct.unpack_from("<IBHB",d,36); assert len(d)==36+8+656 and ap==1
            state[:]=[struct.unpack_from("<HHHH",d,44+8*i) for i in range(cnt)]
        if k==20: srv.sendto(t.packet(MAC,22,struct.pack("<H",PW[0])),a)
        if k==511:
            b=struct.pack("<HHB",32,0,32)+b"".join(struct.pack("<HHHH",*z) for z in state)+b"\0"*(8*50)
            srv.sendto(t.packet(MAC,512,b),a)
threading.Thread(target=emu,daemon=True).start()
s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); s.settimeout(1); addr=srv.getsockname()
assert len(t.read_zones(s,addr,MAC))==32
h=[t.to_hsbk(x,.6) for x in t.edge_colours(img,32)]; s.sendto(t.zones_packet(MAC,h,0),addr); time.sleep(.1); assert t.read_zones(s,addr,MAC)==h
# whole app with a fake Home Assistant
class Fake(t.TvAmbilight):
    def __init__(self,st):
        self.st=st; self.q=[]; self.logs=[]; self.args=dict(tv="tv",light="l",switch="sw",brightness="b",lifx_mac=MAC,lifx_ip="127.0.0.1"); self.pic=img; self.calls=[]
    def get_state(self,e,**k): return self.st[e]
    def log(self,m,**k): self.logs.append(m)
    def listen_state(self,*a,**k): pass
    listen_event=listen_state
    def run_in(self,f,d,**k): self.q.append((f,d,k)); return len(self.q)
    def cancel_timer(self,h,**k): self.q.clear()
    def turn_on(self,e): self.calls.append("on"); self.st[e]="on"
    def turn_off(self,e): self.calls.append("off"); self.st[e]="off"
    def grab(self,*a):
        if self.pic is None: raise RuntimeError("nope")
        return self.pic
    def step(self): f,d,k=self.q.pop(0); f(**k); return d
t.PORT=addr[1]
before=[(1000,2000,3000,3500)]*32; state[:]=before
f=Fake(dict(tv="unavailable",l="off",sw="on",b="60")); f.initialize(); assert not f.running
f.st["tv"]="on"; f.on_change("tv","state","unavailable","on"); assert f.running and f.calls==["on"]
f.step(); time.sleep(.1); assert state!=before; hue=[round(z[0]/65535*360) for z in state]; assert hue[0]<5 and abs(hue[16]-120)<5 and abs(hue[-1]-240)<5,hue
p=list(state); f.on_light("l","state","on","off"); f.pic=lb; f.step(); time.sleep(.1); assert state==p  # paused by hand
f.on_light("l","state","off","on"); f.step(); time.sleep(.1); assert state!=p
f.pic=None; f.step(); assert f.running and f.q  # errors keep looping
f.st["tv"]="unavailable"; f.on_change("tv","state","on","unavailable"); time.sleep(.1); assert not f.running and state==before and f.calls[-1]=="off"
assert t.find_uri({"result":{"response":{"tv":{"imageUri":"https://x"}}}})=="https://x"
lv=[t.to_hsbk((c//2,c//2,c),1)[2]/655.35 for c in (0,10,25,47,80,130,200,255)]; print("level %",[round(x) for x in lv]); assert lv==sorted(lv) and lv[0]<12 and lv[-1]>99
assert t.to_hsbk((255,0,0),1)[:3]==(0,65535,65535)
# switch off: strip was ON before -> same colours, stays on
PW[0]=65535; state[:]=before; g=Fake(dict(tv="on",l="on",sw="off",b="100")); g.initialize(); assert not g.running
g.st["sw"]="on"; g.on_change("sw","state","off","on"); g.step(); time.sleep(.1); assert state!=before
g.st["sw"]="off"; g.on_change("sw","state","on","off"); time.sleep(.1); assert state==before and "off" not in g.calls and not os.path.exists(t.SAVED)
# strip was OFF before -> off again, colours restored
PW[0]=0; g=Fake(dict(tv="on",l="off",sw="on",b="100")); g.initialize(); PW[0]=65535; g.step(); time.sleep(.1); assert state!=before
g.st["sw"]="off"; g.on_change("sw","state","on","off"); time.sleep(.1); assert state==before and g.calls==["on","off"]
# crash mid-show: the note survives and the real earlier look comes back
g=Fake(dict(tv="on",l="on",sw="on",b="100")); g.initialize(); g.step(); time.sleep(.1); assert state!=before
g2=Fake(dict(tv="on",l="on",sw="on",b="100")); g2.initialize(); assert g2.saved==before
g2.st["sw"]="off"; g2.on_change("sw","state","on","off"); time.sleep(.1); assert state==before
# switched off by hand, then switch off: stays off, colours normal
g=Fake(dict(tv="on",l="on",sw="on",b="100")); g.initialize(); g.step(); g.st["l"]="off"; g.on_light("l","state","on","off"); g.st["sw"]="off"; g.on_change("sw","state","on","off"); time.sleep(.1); assert state==before and g.calls==["on"]
for c in ((224,229,235),(235,232,222),(228,235,226)): assert t.to_hsbk(c,1)[1]<700,c  # honest white
assert 0.3<t.to_hsbk((66,52,41),1)[1]/65535<0.5  # muted brown stays muted
assert t.to_hsbk((255,0,0),1)[1]==65535
assert t.is_private("192.168.1.20") and t.is_private("10.0.0.5") and not t.is_private("8.8.8.8") and not t.is_private("example.com") and not t.is_private(None)
# calibration settings from apps.yaml
yellow=t.to_hsbk((255,255,0),1)[0]; g=Fake(dict(tv="off",l="on",sw="off",b="100")); g.args.update(white=6500,top_shift=0.1,mix=[0.55,1.0,0.6]); g.initialize()
assert (t.WHITE,t.TOP_SHIFT,t.MIX)==(6500,0.1,(0.55,1.0,0.6)); assert t.to_hsbk((255,255,0),1)[0]>yellow and t.to_hsbk((255,0,0),1)[:3]==(0,65535,65535)
print("ALL PASS"); print("\n".join(f.logs))
