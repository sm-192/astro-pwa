"""Build the isolated driver, never install/activate it or replace system files.

Linux/Pi only. Uses the pinned source headers and installed runtime libraries;
an optional development .deb is extracted locally, never installed.
"""
import argparse,hashlib,json,os,pathlib,signal,subprocess,sys,tarfile,time,urllib.request
from prepare_source import SOURCE_COMMIT,ARCHIVE_SHA256,generate

ROOT=pathlib.Path(__file__).resolve().parents[2]

def power_guard(mains=False):
    if mains:return
    try:
        with urllib.request.urlopen('http://127.0.0.1:8767/pwa/bridge/power/battery',timeout=2) as response:data=json.load(response)
        voltage=(data.get('battery') or {}).get('voltage')
        if data.get('simulated') is not False or not data.get('connected') or type(voltage) not in [int,float]:raise ValueError()
    except Exception:raise RuntimeError('Unknown power: use --mains only with an explicitly stable supply') from None
    if voltage<11.0:raise RuntimeError('Low battery: build paused below 11.0 V; runtime shutdown threshold is unchanged')

def run(command,mains=False,**kwargs):
    power_guard(mains)
    process=subprocess.Popen(command,start_new_session=True,**kwargs)
    try:
        while process.poll() is None:
            try:process.wait(timeout=.5)
            except subprocess.TimeoutExpired:power_guard(mains)
        if process.returncode:raise subprocess.CalledProcessError(process.returncode,command)
    except BaseException:
        if process.poll() is None:
            os.killpg(process.pid,signal.SIGTERM)
            try:process.wait(timeout=3)
            except subprocess.TimeoutExpired:os.killpg(process.pid,signal.SIGKILL);process.wait()
        os.sync();raise

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work-dir',type=pathlib.Path,default=ROOT/'run/onstep-priority-build')
    parser.add_argument('--offline',action='store_true')
    parser.add_argument('--cxx',default=os.environ.get('CXX','g++'))
    parser.add_argument('--mains',action='store_true',help='Operator confirms a stable supply; do not use for a weak battery')
    args=parser.parse_args()
    if sys.platform!='linux':raise RuntimeError('Build this driver on Linux with matching installed INDI runtime libraries')
    runtime=subprocess.check_output(['dpkg-query','-W','-f=${Version}','indi-bin'],text=True).strip()
    if runtime!='2.2.1':raise RuntimeError('This source patch requires the pinned INDI 2.2.1 runtime; do not mix ABIs')
    power_guard(args.mains);work=args.work_dir.resolve();work.mkdir(parents=True,exist_ok=True)
    archive=work/'indi-2.2.1.tar.gz'
    if not archive.exists():
        if args.offline:raise RuntimeError('Pinned source archive missing')
        urllib.request.urlretrieve('https://codeload.github.com/indilib/indi/tar.gz/'+SOURCE_COMMIT,archive)
    if hashlib.sha256(archive.read_bytes()).hexdigest()!=ARCHIVE_SHA256:raise RuntimeError('Source archive hash mismatch')
    upstream=work/'upstream'/('indi-'+SOURCE_COMMIT)
    if not upstream.exists():
        with tarfile.open(archive) as source:source.extractall(work/'upstream',filter='data')
    source_dir=upstream/'drivers/telescope';generated=work/'generated'
    counts=generate(source_dir,generated)
    generic=(source_dir/'lx200generic.cpp').read_text(encoding='utf-8-sig')
    constructor=generic[generic.index('LX200Generic::LX200Generic()'):]
    (generated/'astro_lx200generic.cpp').write_text('// Unchanged constructor from the pinned LGPL upstream source.\n#include "lx200generic.h"\n#include "lx200driver.h"\n'+constructor)
    (generated/'config.h').write_text('#define CMAKE_INDI_VERSION_STRING "2.2.1"\n#define DATA_INSTALL_DIR "/usr/share/indi"\n')
    (generated/'indiversion.h').write_text('#define INDI_VERSION_MAJOR 2\n#define INDI_VERSION_MINOR 2\n#define INDI_VERSION_RELEASE 1\n#define INDI_VERSION "2.2.1"\n#define DATA_INSTALL_DIR "/usr/share/indi"\n')
    includes={generated,source_dir}
    includes.update(p.parent for p in (upstream/'libs').rglob('*.h'))
    nova=pathlib.Path('/usr/include/libnova')
    if not nova.exists():
        deps=work/'deps';deps.mkdir(exist_ok=True);sysroot=deps/'sysroot'
        if not (sysroot/'usr/include/libnova').exists():
            if args.offline:raise RuntimeError('Local libnova development headers missing')
            run(['apt-get','download','libnova-dev'],args.mains,cwd=deps)
            archives=list(deps.glob('libnova-dev_*.deb'))
            if len(archives)!=1:raise RuntimeError('Select a single matching libnova-dev archive in the local deps directory')
            run(['dpkg-deb','-x',str(archives[0]),str(sysroot)],args.mains)
        includes.add(sysroot/'usr/include')
    flags=['-std=c++20','-O1','-DNDEBUG','-pthread','-D_XOPEN_SOURCE=600','-D_POSIX_C_SOURCE=200809L']
    flags+=['-I'+str(p) for p in [generated,source_dir]+sorted(includes-{generated,source_dir})]
    sources=[source_dir/'lx200driver.cpp',source_dir/'lx200telescope.cpp',generated/'astro_lx200generic.cpp',generated/'lx200_OnStep.cpp',generated/'astro_onstep_main.cpp']
    objects=[];object_dir=work/'objects';object_dir.mkdir(exist_ok=True)
    for source in sources:
        target=object_dir/(source.stem+'.o')
        print('Compiling',source.name,flush=True)
        run([args.cxx,*flags,'-c',str(source),'-o',str(target)],args.mains);objects.append(target)
    binary_dir=work/'bin';binary_dir.mkdir(exist_ok=True);temporary=binary_dir/'indi_lx200_OnStep.new';binary=binary_dir/'indi_lx200_OnStep'
    run([args.cxx,'-pthread',*[str(p) for p in objects],'-l:libindidriver.so.2','-l:libnova-0.16.so.0','-o',str(temporary)],args.mains)
    os.replace(temporary,binary)
    manifest=dict(upstreamCommit=SOURCE_COMMIT,archiveSha256=ARCHIVE_SHA256,runtimeVersion=runtime,compiler=args.cxx,checkpoints=counts,
                  binarySha256=hashlib.sha256(binary.read_bytes()).hexdigest(),activated=False)
    (work/'build-manifest.json').write_text(json.dumps(manifest,indent=2));os.sync()
    print('Built isolated driver:',binary,'; NOT installed or activated')

if __name__=='__main__':
    try:main()
    except (RuntimeError,subprocess.CalledProcessError) as error:print(str(error),file=sys.stderr);sys.exit(1)
