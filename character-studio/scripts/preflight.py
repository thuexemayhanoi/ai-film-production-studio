"""Local-only capability probe; never installs or enables anything."""
import json, shutil, subprocess, sys

def run():
    report={'blender_path':shutil.which('blender'),'ffmpeg_path':shutil.which('ffmpeg'),'vtts_path':shutil.which('vtts'),'espeak_path':shutil.which('espeak'),'install_attempted':False}
    if report['blender_path']:
        p=subprocess.run([report['blender_path'],'--version'],text=True,capture_output=True,timeout=15);report['blender_version']=p.stdout.splitlines()[0] if p.returncode==0 and p.stdout else 'PROBE_FAILED'
        # Do not load user startup or import unknown add-ons.
        p=subprocess.run([report['blender_path'],'-b','--factory-startup','--disable-autoexec','--python-expr','import addon_utils,json; print(json.dumps({m.__name__:bool(addon_utils.check(m.__name__)[1]) for m in addon_utils.modules() if "mpfb" in m.__name__.lower() or "rigify" in m.__name__.lower()}))'],text=True,capture_output=True,timeout=30)
        report['addon_probe_stdout']=p.stdout[-4000:];report['addon_probe_rc']=p.returncode
    else: report['blender_version']='NOT_AVAILABLE'
    report['status']='RUNTIME_PROBE_ONLY' if report['blender_path'] else 'BLOCKED_NO_BLENDER'
    print(json.dumps(report,indent=2)); return report
if __name__=='__main__': run()
