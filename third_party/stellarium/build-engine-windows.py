from pathlib import Path
import os,subprocess,shutil
lab=Path(__file__).resolve().parent;source=lab/'source';sdk=lab/'emsdk';py=lab/'python39/python.exe'
for relative in ['SConstruct','tools/make-assets.py','src/js/canvas.js']:
 p=source/relative;b=p.with_name(p.name+'.astroberry-original')
 if not b.exists():shutil.copy2(p,b)
 t=b.read_text(encoding='utf-8')
 if relative=='SConstruct':
  t=t.replace('env = Environment(variables=vars)','env = Environment(variables=vars, ENV=dict(os.environ))\nenv.Replace(LINKFLAGS=[])')
  t=t.replace("os.environ['EMSCRIPTEN_ROOT'] = os.path.join(\n        os.environ['EMSCRIPTEN_TOOL_PATH'], '../../../../../')","os.environ['EMSCRIPTEN_ROOT'] = os.path.normpath(os.environ['EMSCRIPTEN_ROOT'])")
  t=t.replace("call('./tools/make-assets.py')","call([sys.executable, './tools/make-assets.py'])")
  t=t.replace("# Clang does not like overrided initializers.","env.Replace(CC=os.path.join(os.environ['EMSCRIPTEN_ROOT'], 'emcc.bat'), CXX=os.path.join(os.environ['EMSCRIPTEN_ROOT'], 'em++.bat'), LINK=os.path.join(os.environ['EMSCRIPTEN_ROOT'], 'emcc.bat'))\n\n# Clang does not like overrided initializers.")
  t=t.replace("env.Append(LIBS=['GL'])", "env.Replace(LINKCOM='${TEMPFILE(\"$LINK -o $TARGET $LINKFLAGS $SOURCES $_LIBDIRFLAGS $_LIBFLAGS\")}', TEMPFILEARGESCFUNC=lambda arg: str(arg).replace(chr(92), '/'), LIBLINKPREFIX='-l', LIBLINKSUFFIX='', LIBPREFIX='lib', LIBSUFFIX='.a', LIBDIRPREFIX='-L', LIBDIRSUFFIX='')\nenv.Append(LIBS=['GL'])")
 elif relative=='tools/make-assets.py':
  t=t.replace('if os.path.dirname(__file__) != "./tools":','if os.path.basename(os.path.dirname(__file__)) != "tools":')
  t=t.replace("group = f.split('/')[0]","f = f.replace('\\\\', '/')\n    group = f.split('/')[0]")
  t=t.replace('size = len(data)\n        compressed = False','if data_type["text"]: data = data.replace(b"\\r\\n", b"\\n")\n        size = len(data)\n        compressed = False')
 else:t=t.replace('  if (!Module.canvas) return;','  if (!Module.canvas || Module.autoRender === false) return;')
 p.write_text(t,encoding='utf-8')
config=sdk/'.emscripten';backup=config.with_name('.emscripten.astroberry-original')
if not backup.exists():shutil.copy2(config,backup)
text=backup.read_text();text=text.replace("PYTHON = emsdk_path + '/python/3.13.3_64bit/python.exe'","PYTHON = "+repr(str(py)))
config.write_text(text)
env={**os.environ,'EM_CONFIG':str(config),'EMSDK':str(sdk),'EMSDK_PYTHON':str(py),'PYTHON':str(py),'EMSCRIPTEN_ROOT':str(sdk/'upstream/emscripten'),'EMSCRIPTEN_TOOL_PATH':str(sdk/'upstream/emscripten/tools/scons/site_scons/site_tools'),'EMCC_CORES':'4'}
env['PATH']=str(sdk/'upstream/emscripten')+os.pathsep+str(sdk/'upstream/bin')+os.pathsep+env['PATH']
with (lab/'build.log').open('w',encoding='utf-8') as log:
 r=subprocess.run([str(py),'-m','SCons','-j4','mode=release','werror=0','build/stellarium-web-engine.js'],cwd=source,env=env,stdout=log,stderr=subprocess.STDOUT)
print('BUILD EXIT',r.returncode)
print((lab/'build.log').read_text(encoding='utf-8',errors='replace')[-5000:])
raise SystemExit(r.returncode)
