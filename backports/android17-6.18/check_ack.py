#!/usr/bin/env python3
"""Check an unmodified kernel/common checkout without applying patches to it."""
import argparse,subprocess,hashlib,json,re,tempfile
from pathlib import Path
PIN="2f3e382098ef130bec6414b2defdd53252d32848"
HERE=Path(__file__).resolve().parent
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('common',type=Path)
    parser.add_argument('--config',type=Path,help='final .config, e.g. from a separate device build')
    args=parser.parse_args()
    src=args.common.resolve()
    patches=sorted((HERE/'patches').glob('*.patch'))
    if [p.name[:5] for p in patches] != [f'{i:04d}-' for i in range(1,11)]:parser.error('missing or unexpected patch')
    r=subprocess.run(['git','-C',str(src),'rev-parse','HEAD'],text=True,capture_output=True)
    head=r.stdout.strip()
    print('Git HEAD',head or '(source subset)')
    for path in ['Makefile','arch/arm64/configs/gki_defconfig','BUILD.bazel']:
        if not (src/path).is_file():parser.error('expected kernel/common at '+str(src))
    indexed={}
    for line in (HERE/'evidence/sources.tsv').read_text().splitlines()[1:]:
        base,f,sha,url=line.split('\t')
        if base=='ack':indexed[f]=sha
    for line in (HERE/'evidence/display-sources.tsv').read_text().splitlines()[1:]:
        path,sha,*_=line.split('\t')
        if sha!='-':
            if indexed.get(path,sha)!=sha:parser.error('inconsistent source hash '+path)
            indexed[path]=sha
    failures=[]
    for path,sha in indexed.items():
        f=src/path
        if f.is_symlink() or not f.is_file():
            failures.append(path+' missing')
            continue
        b=f.read_bytes()
        if hashlib.sha1(b'blob %d\0'%len(b)+b).hexdigest()!=sha:
            failures.append(path+' changed')
    print('ACK source comparison',len(indexed),'files,',len(failures),'differences')
    for line in failures:print(line)
    if head!=PIN:
        print('This is not the pinned checkout. An apply check alone does not prove equivalence.')
    if args.config:
        cfg=dict(re.findall(r'^(CONFIG_\w+)=(.+)$',args.config.read_text(),re.M))
        for name in ('ARM64_4K_PAGES ARCH_QCOM QCOM_SCM PINCTRL_MSM PINCTRL_SM6225 '
                     'COMMON_CLK_QCOM SM_GCC_6225 QCOM_SMD_RPM QCOM_RPMPD INTERCONNECT_QCOM_SM6115 '
                     'SCSI_UFSHCD SCSI_UFS_QCOM PHY_QCOM_QMP_UFS BLK_DEV_SD SCSI_UFS_CRYPTO '
                     'QCOM_INLINE_CRYPTO_ENGINE USB_DWC3 USB_DWC3_QCOM PHY_QCOM_USB_SNPS_FEMTO_V2 '
                     'USB_CONFIGFS USB_CONFIGFS_ACM USB_CONFIGFS_F_FS PSTORE_RAM '
                     'TOUCHSCREEN_EDT_FT5X06 ANDROID_BINDER_IPC ANDROID_BINDERFS EROFS_FS F2FS_FS '
                     'DM_VERITY DM_DEFAULT_KEY FS_ENCRYPTION FS_ENCRYPTION_INLINE_CRYPT '
                     'BLK_INLINE_ENCRYPTION').split():
            print(name,cfg.get('CONFIG_'+name,'unset/unknown'))
    # A new temporary directory keeps even git index operations away from the source.
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)
        for patch in patches:
            for p in re.findall(r'^\+\+\+ b/(.+)$',patch.read_text(),re.M):
                if Path(p).is_absolute() or '..' in Path(p).parts:parser.error('bad patch path')
                if (src/p).exists():
                    (root/p).parent.mkdir(parents=True,exist_ok=True)
                    (root/p).write_bytes((src/p).read_bytes())
        subprocess.run(['git','init','-q'],cwd=root,check=True)
        for patch in patches:
            subprocess.run(['git','apply','--whitespace=error-all',str(patch)],cwd=root,check=True)
        print('Patch context OK. No source changes. No kernel build or runtime test.')
    if failures or head!=PIN:raise SystemExit(2)
if __name__=='__main__':main()
