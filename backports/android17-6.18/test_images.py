import gzip,json,struct,subprocess,sys,tempfile,unittest
from pathlib import Path
from inspect_images import align,unpack
def padded(x,p=4096):return x.ljust(align(len(x),p),b'\0')
def cpio(path,data):
    fields=[1,0o100644,0,0,1,0,len(data),0,0,0,0,len(path)+1,0]
    return padded(b'070701'+b''.join(b'%08x'%i for i in fields)+path+b'\0',4)+padded(data,4)
class Test(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d=Path(t.name)
        self.raw=cpio(b'../../etc/fstab.qcom',b'TEST')+cpio(b'lib/modules/modules.load',b'abc.ko')+cpio(b'TRAILER!!!',b'')
    def test_boot(self):
        for version in [3,4]:
            d=self.d/str(version)
            d.mkdir()
            h=bytearray(4096)
            h[:8]=b'ANDROID!'
            struct.pack_into('<4I',h,8,5,len(self.raw),0,1584 if version==4 else 1580)
            struct.pack_into('<I',h,40,version)
            result=unpack(bytes(h)+padded(b'KERN!')+self.raw,d)
            self.assertEqual((d/'kernel.bin').read_bytes(),b'KERN!')
            self.assertEqual(len(result['ramdisk']['files']),2)
            self.assertEqual((d/'generic/000-fstab.qcom').read_bytes(),b'TEST')
            self.assertFalse((self.d/'etc').exists())
    def test_vendor(self):
        v=bytearray(4096)
        v[:8]=b'VNDRBOOT'
        r=gzip.compress(self.raw)
        struct.pack_into('<II',v,8,4,4096)
        struct.pack_into('<I',v,24,len(r)*2)
        struct.pack_into('<II',v,2096,2128,3)
        struct.pack_into('<4I',v,2112,216,2,108,4)
        table=b''.join(struct.pack('<3I32s64s',len(r),off,typ,name,b'') for off,typ,name in [(0,1,b'platform'),(len(r),2,b'recovery')])
        img=bytes(v)+padded(r+r)+padded(b'DTB')+padded(table)+b'boot'
        result=unpack(img,self.d)
        self.assertEqual(result['fragments'][1]['name'],'recovery')
        self.assertEqual((self.d/'fragment-001/001-modules.load').read_bytes(),b'abc.ko')
        self.assertEqual((self.d/'dtb.img').read_bytes(),b'DTB')
        self.assertEqual((self.d/'bootconfig.txt').read_bytes(),b'boot')
        with self.assertRaises(ValueError):unpack(img[:-3],self.d)
    def test_invalid_and_no_overwrite(self):
        src=self.d/'src'
        src.mkdir()
        (src/'boot_a.img').write_bytes(b'bad header')
        out=self.d/'output'
        cmd=[sys.executable,str(Path(__file__).with_name('inspect_images.py')),str(src),str(out)]
        self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,1)
        report=(out/'report.json').read_bytes()
        self.assertIn('error',json.loads(report)['images']['boot_a.img'])
        self.assertNotEqual(subprocess.run(cmd,capture_output=True).returncode,0)
        self.assertEqual(report,(out/'report.json').read_bytes())
if __name__=='__main__':unittest.main()
