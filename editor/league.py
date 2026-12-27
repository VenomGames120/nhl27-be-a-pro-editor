"""Read fixed-layout NHL league tables from this career. Refuse unexpected layouts."""
import struct, json, functools
from pathlib import Path
from types import SimpleNamespace

LAYOUT=json.loads(Path(__file__).with_name('layout.json').read_text())

def require(condition):
    if not condition:
        raise ValueError("Unsupported or damaged league database. No changes were made.")

def entry(n):
    n <<= 24
    for _ in range(8):
        n=((n<<1) ^ (0x04c11db7 if n&0x80000000 else 0)) & 0xffffffff
    return n
CRC=tuple(map(entry,range(256)))

@functools.lru_cache(maxsize=96)
def checksum(data):
    n=0xffffffff
    for x in data:
        n=CRC[(n>>24)^x] ^ ((n<<8)&0xffffffff)
    return n

class League:
    def __init__(self,data):
        self.raw=bytearray(data)
        self.tables={}
        self.dirty=set()
        def check(a,b):
            require(0<=a<b<=len(data)-4 and checksum(data[a:b])==struct.unpack_from('<I',data,b)[0])
        require(data[:4]==b'DB\x00\x08' and struct.unpack_from('<I',data,8)[0]==len(data))
        count=struct.unpack_from('<I',data,16)[0]
        require(count==32)
        check(0,20)
        base=28+count*8
        check(24,base-4)
        parts=[struct.unpack_from('<4sI',data,24+8*i) for i in range(count)]
        require(len({a for a,b in parts})==count)
        parts=sorted((base+b,a.decode('ascii')) for a,b in parts)
        require(parts[0][0]==base)
        for (start,key),(end,_) in zip(parts,parts[1:]+[(len(data),'')]):
            check(start,start+32)
            check(start+36,end-4)
            if key not in LAYOUT:continue
            name,size,fields=LAYOUT[key]
            stride=struct.unpack_from('<I',data,start+4)[0]
            records,written=struct.unpack_from('<HH',data,start+16)
            n=data[start+24]
            pos=start+36+16*n
            require(size==stride and written<=records and pos+stride*records<=end-4)
            found=[]
            for i in range(n):
                kind,offset,k,bits=struct.unpack_from('<II4sI',data,start+36+16*i)
                k=k.decode('ascii')
                if k not in fields:continue
                label,low,depth,expected=fields[k]
                require(kind in (0,3) and offset==expected and bits==depth and offset+bits<=stride*8)
                found.append(SimpleNamespace(Name=label,offset=offset,width=bits,low=low,text=kind==0))
            require(len({x.Name for x in found})==len(fields))
            self.tables[name]=SimpleNamespace(Name=name,Fields=found,Records=records,written=written,
                                               start=pos,stride=stride,region=(start+36,end-4))
        require(len(self.tables)==5)
    def Table(self,name):
        return self.tables[name]
    def IsInvalid(self,t,i):
        return i<0 or i>=t.written or bool(self.raw[t.start+(i+1)*t.stride-1]&128)
    def Get(self,t,i,f):
        require(0<=i<t.Records)
        a=t.start+i*t.stride+f.offset//8
        shift=f.offset%8
        raw=self.raw[a:a+(shift+f.width+7)//8]
        if f.text:return raw.split(b'\0')[0].decode('utf8',errors='replace')
        return ((int.from_bytes(raw,'little')>>shift)&((1<<f.width)-1))+f.low
    def Set(self,t,i,f,value):
        require(not self.IsInvalid(t,i) and not f.text and type(value)==int and 0<=value-f.low<(1<<f.width))
        a=t.start+i*t.stride+f.offset//8
        shift=f.offset%8
        b=a+(shift+f.width+7)//8
        before=int.from_bytes(self.raw[a:b],'little')
        after=(before & ~(((1<<f.width)-1)<<shift)) | ((value-f.low)<<shift)
        self.raw[a:b]=after.to_bytes(b-a,'little')
        self.dirty.add(t.region)
    @property
    def Data(self):
        for a,b in self.dirty:struct.pack_into('<I',self.raw,b,checksum(bytes(self.raw[a:b])))
        self.dirty.clear()
        return self.raw
